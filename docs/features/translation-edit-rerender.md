<!-- last_verified: 2026-11-26 -->
# Feature: Translation Edit and Re-render

## Purpose
Fix a translated segment and re-render only that language, leaving every other
language's audio and variant untouched.

## Used By
- UI: `/job?id=` language tabs (segment editor beside the read-only source text, Save, Re-render)
- API: `PUT /jobs/{video_id}/languages/{lang}/translation`, `POST /jobs/{video_id}/languages/{lang}/rerender` (202)
- CLI: `scripts/dub.py rerender --video-id ... --lang es`

## Core Functions
- `services/api/app/service/jobs.py` — `JobService.edit_translation`, `JobService.rerender`
- `services/api/app/service/pipeline.py` — `DubbingPipeline.run(video_id, languages=[lang])`
- `apps/web/src/components/jobs/language-panel.tsx` — `LanguagePanel`, `TranslationEditor` (remounted by the translation's checksum so drafts start from B2)

## Inputs
- `TranslationEdit`: `segments: [{index, text}]` (1..2000 characters each)

## Outputs
- `dubbing/jobs/<video-id>/<lang>/translation.json` rewritten with `edited: true`
- Manifest: translate record updated to the new checksum; that language's `voice` and `lipsync` set `stale`
- Re-render deletes the stale variant and runs voice and lip sync for that language with the job's saved lip-sync model.

## Flow
- The editor opens pre-filled with the saved segments
- Save writes the edited document and marks the language stale (a `succeeded` job becomes `partial`)
- Re-render re-runs the consent gate, deletes the stale variant, queues the job for that one language; shared stages and the edited translation are skipped by the resume rule

## Edge Cases
- Unknown segment index → `400 bad_segment`
- Language not in the job → `404 no_language`
- No translation yet → `409 no_translation`
- Job queued or running → `409 job_running`
- Speaker revoked since the first run → `409 consent_revoked`

## Verification
- Test files: `services/api/tests/test_translation_edit.py`
- Required cases: only the edited language goes stale; after re-render the other language's records keep the same `sha256` and `finished_at`
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_translation_edit.py -q`
- Default pre-PR verify command: `pnpm verify`

## Related Docs
- [manifest.md](manifest.md)
- [docs/app-workflows.md](../app-workflows.md)
