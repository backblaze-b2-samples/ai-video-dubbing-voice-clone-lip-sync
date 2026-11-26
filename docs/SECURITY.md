<!-- last_verified: 2026-11-26 -->
# Security

Security principles and implementation for the ai-video-dubbing-voice-clone-lip-sync sample.

## Trust Boundaries

- **Frontend -> API**: CORS-restricted to configured origins, scoped to `GET/POST/PUT/DELETE/OPTIONS`. `allow_credentials` is `False` (no cookie/session auth).
- **API -> B2**: `B2_APPLICATION_KEY_ID` + `B2_APPLICATION_KEY`, SigV4, user agent `b2ai-video-dubbing-language-variants`, endpoint derived from `B2_REGION`.
- **Browser -> B2**: presigned PUTs for sources and reference samples (15 min, size and content type signed in, so B2 rejects a mismatched body) and presigned GETs for previews, downloads and review links. **No public bucket**: nothing in the app needs `B2_PUBLIC_URL_BASE`.
- **API -> model sources**: models download only from huggingface.co (and GitHub for code) at pinned revisions; `HF_ENDPOINT` pointing at a mirror is refused (`repo/model_cache.py::check_hf_endpoint`). `face_landmarker.task` is verified by SHA-256 and S3FD weights by their hash prefix.

## Authentication & Multi-Tenancy

- **No auth by design.** Every route (jobs, speakers, uploads, explorer) is unauthenticated and bucket-wide. On a GPU host the API binds to `127.0.0.1` and is reached through an SSH tunnel ([infra/gpu-vm/README.md](../infra/gpu-vm/README.md)); never expose it on a public interface.
- Adding auth to a clone does not close this automatically: require auth on every route **and** scope listings, jobs and speakers to the caller, or one user can read, run and delete another's jobs.

## Voice Consent Gate

- A voice is cloned only from a reference sample stored with a consent record (`dubbing/consent/<speaker-id>/consent.json`): exact statement, signer, date, and the reference's SHA-256. The API rejects an empty statement or signer, and `confirm_consent` must be `true`.
- `ConsentService.verify` runs before a job is queued and again at the start of the voice stage, before any voice model loads. Missing, revoked or mismatched records answer `409 consent_required | consent_revoked | consent_mismatch`; the job records `status=refused`.
- The voice stage takes its tone color only from the consent record's reference key; no code path extracts a voice from the source video (asserted in `tests/test_pipeline.py`).
- Revocation sets `revoked_at` and deletes the reference sample. Consent records are never edited.

## AI Labelling

Every variant carries the AI-dubbed label in B2 object metadata (`ai-dubbed`, `ai-label`, `consent-sha256`), in MP4 container tags (`comment=AI-dubbed`, `ai_dubbed=true`, `ai_label=AI-dubbed`) and in the manifest; every audio output carries `ai-generated: true`. Review links name the label in the downloaded filename.

## Review Links

- Presigned GETs with `Content-Disposition: inline`, one per variant, created on request and never cached by the UI.
- Lifetime clamped to 60 s .. 604800 s (7 days, the SigV4 maximum); default 3600 s (`REVIEW_LINK_TTL_SECONDS`). Anyone holding a link can watch that one variant until it expires.

## Upload Validation

Sources and reference samples go directly from the browser to B2; the API validates twice:

- At presign: the API mints the key (`dubbing/sources/<video-id>/source.<ext>`, `dubbing/consent/<speaker-id>/reference.<ext>`); the client never chooses it. Ids must match `^[a-z0-9][a-z0-9-]{0,62}$`. Type allow-lists (mp4/mov/webm; wav/mp3/m4a), size ceilings (1 GiB source, 50 MiB reference), empty files rejected.
- After the PUT (`POST /jobs`, `POST /speakers`): HEAD for size and type, then a `Range` GET of the leading bytes for a magic-byte check.

## Bucket Explorer Guard

`DELETE /files/{key}` and `DELETE /files-by-key` answer `409` for any key under `dubbing/`, so the explorer cannot leave a manifest pointing at a missing output or a job without its consent record. Jobs are deleted from the Jobs page (consent records untouched); speakers are revoked from the Speakers page.

## Rate Limiting

- Per-IP fixed-window limiter (`app/runtime/ratelimit.py`), `RATE_LIMIT_PER_MINUTE` (reads) and `RATE_LIMIT_WRITE_PER_MINUTE` (POST, PUT and DELETE requests, downloads, previews and detail). In-process per replica.
- Only one job runs at a time (one worker thread), which bounds GPU use regardless of request rate.

## File Key Validation

- Empty keys and path traversal patterns (`../`, `%2e%2e`, backslashes, null bytes) rejected
- Optional prefix confinement: `ALLOWED_KEY_PREFIX` (e.g. `dubbing/`) restricts key-addressed explorer reads when the bucket is shared with other workloads

## Response Hardening

- `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer` on every API response
- `/docs`, `/redoc`, `/openapi.json` can be disabled with `ENABLE_DOCS=false`

## CI Permissions

- `.github/workflows/ci.yml` sets `permissions: contents: read`; widen per job, never at the top level. CI installs no model weights and needs no secrets.

## Secrets Management

- All secrets come from environment variables (pydantic-settings); `.env.example` documents them without values
- `HF_TOKEN` is optional (no model is gated) and is never logged

## Dependency and Secret Detection

- [`.github/dependabot.yml`](../.github/dependabot.yml) opens weekly update PRs for the pnpm workspace and `services/api`.
- [`.pre-commit-config.yaml`](../.pre-commit-config.yaml) runs a pinned `detect-secrets` hook on staged changes.
- `requirements-model.txt` and `requirements-model-git.txt` pin every model-stack package (and git commit) exactly; `tests/test_dependency_lock.py` enforces it.

## Agent Security Rules

- Never commit `.env`, credentials, or API keys
- Never print them either: the canonical rule lives in
  [AGENTS.md §12 — Secret Handling](../AGENTS.md#12-secret-handling); `pnpm check:agent-docs`
  verifies the anchor still resolves
- The user request and trusted repository instructions are authoritative; see
  [AGENTS.md — Instruction Authority](../AGENTS.md#instruction-authority)
- Never weaken validation, the consent gate or the explorer guard without explicit instruction
