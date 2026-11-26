<!-- last_verified: 2026-11-26 -->
# Feature: Consented Speakers

## Purpose
No voice is cloned without a written consent record and a reference sample
recorded for that purpose; the record is checked before any voice model loads.

## Used By
- UI: `/speakers` (list, add, revoke); the New job speaker selector lists active records only
- API: `GET /speakers`, `POST /speakers/reference-upload`, `POST /speakers` (201), `GET /speakers/{speaker_id}`, `POST /speakers/{speaker_id}/revoke`
- CLI: `scripts/dub.py speaker-add --i-confirm-consent ...`

## Core Functions
- `services/api/app/service/consent.py` — `ConsentService.presign_reference/create/get/list_speakers/revoke/verify`
- `services/api/app/service/stages.py::StageContext.consent_ref/tone` — the second gate, at the start of the voice stage
- `apps/web/src/components/speakers/new-speaker-form.tsx`, `speakers-list.tsx`

## Canonical Files
- Gate: `services/api/app/service/consent.py::ConsentService.verify`

## Inputs
- `CreateSpeakerRequest`: `speaker_id`, `display_name`, `reference_key` (minted by the reference upload), `consent_statement` (exact text agreed to), `signed_by`, `signed_at` (YYYY-MM-DD), `confirm_consent: true` ("I am the speaker, or I hold the speaker's written consent for voice cloning")

## Outputs
- `dubbing/consent/<speaker-id>/reference.<wav|mp3|m4a>` (browser upload, 50 MiB max)
- `dubbing/consent/<speaker-id>/consent.json` (`ConsentRecord` with `scope`, `reference_sha256`, `created_at`, `revoked_at`)

## Flow
- Upload the reference sample with a presigned PUT, then `POST /speakers`
- The API verifies the stored sample (type, size, magic bytes), hashes it, and writes the record
- `verify()` runs when a job is created or re-run, and again at the start of the voice stage: record exists, not revoked, reference SHA-256 still matches
- The voice stage takes its tone color only from `consent.reference_key`; no code path extracts a voice from the source video (asserted in `tests/test_pipeline.py`)

## Edge Cases
- Empty statement or signer → `400 consent_incomplete`; checkbox false → `422`
- Speaker id already used → `409 speaker_exists` (ids are never reused)
- Revoke → `revoked_at` set, reference sample deleted, future jobs refused (`consent_revoked`); existing variants keep the consent hash they were made under
- Reference replaced in B2 behind the app → `consent_mismatch`
- Editing a record is not offered: its statement, signer and checksum are what variant provenance points at

## UX States (if applicable)
- Empty: "No speakers yet"
- Loading: skeleton
- Error: `ErrorState` with retry

## Verification
- Test files: `services/api/tests/test_consent.py`, `apps/web/src/lib/dubbing-schema.test.ts`
- Required cases: missing, revoked, mismatch; refusal before any adapter load; empty statement/signer; checkbox required
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_consent.py -q`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: every refusal path answers 409 with zero model loads

## Related Docs
- [docs/SECURITY.md](../SECURITY.md)
- [docs/app-workflows.md](../app-workflows.md)
