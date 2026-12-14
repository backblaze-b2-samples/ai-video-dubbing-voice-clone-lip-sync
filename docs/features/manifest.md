<!-- last_verified: 2026-11-26 -->
# Feature: Job Manifest

## Purpose
One JSON record per video that lists every stage output with its checksum,
model, revision and license, the consent record the voice was cloned under,
and every variant, so a job is traceable and resumable from B2 alone.

## Used By
- UI: `/job?id=` (stage timeline, "Show manifest JSON"), Jobs library (via `GET /jobs`)
- API: `GET /jobs`, `GET /jobs/{video_id}` (`JobView.manifest`)
- Job: the pipeline reads it to decide what to skip and writes it after every stage

## Core Functions
- `services/api/app/types/dubbing.py` — `DubbingManifest`, `StageRecord`, `VariantRecord`, `ConsentRef`, `SourceInfo`
- `services/api/app/repo/manifest_store.py` — `ManifestStore.read/write/update/list/delete` (per-video `RLock`)
- `services/api/app/service/pipeline.py` — `DubbingPipeline.is_done()` (the resume rule), `initial_stages()`

## Canonical Files
- `services/api/app/repo/manifest_store.py`

## Inputs
- Written by `JobService` (create, edit, re-render) and `DubbingPipeline` (every stage)

## Outputs
- `dubbing/manifests/<video-id>.json`: `schema_version`, `video_id`, `source`, `speaker_id`, `consent`, `source_lang`, `target_languages`, `translator`, `lip_sync`, `lip_sync_model`, `status` (`queued|running|succeeded|failed|refused|partial`), `stages[]`, `variants[]`, `warnings[]`, `created_at`, `updated_at`, `ai_dubbed: true`

## Flow
- Created with one `pending` record per stage (`extract`, `transcribe`, then `translate`, `voice`, `lipsync` per language)
- Each stage sets `running`, then `done` with `output_key`, `sha256`, `size_bytes`, `model`, `model_revision` (pinned SHA from `app/config/models.py`), `model_license`, timings; or `failed` with `error`
- Resume: a stage is skipped only when its record is `done` and `head_object` on `output_key` returns the same `sha256` metadata

## Edge Cases
- Output deleted or replaced in B2 → checksum differs → the stage runs again
- Old manifests without `lip_sync_model` read as `musetalk-1.5`. Resume and re-render use the saved choice.
- Translation edited → that language's `voice` and `lipsync` become `stale`
- Two API processes on one bucket → not supported: the single process is the single writer (see [RELIABILITY.md](../RELIABILITY.md))

## Verification
- Test files: `services/api/tests/test_pipeline.py` (`test_full_run_writes_every_stage_and_variant`, `test_resume_*`)
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_pipeline.py -q`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: every record's `sha256` equals the SHA-256 of the stored object

## Related Docs
- [dubbing-jobs.md](dubbing-jobs.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
