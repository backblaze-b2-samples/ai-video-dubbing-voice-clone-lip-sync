<!-- last_verified: 2026-12-14 -->
# Feature: Dubbing Jobs

## Purpose
Turn one source video into AI-dubbed language variants with open models on one
GPU: transcribe, translate, speak each translation in a consented speaker's
cloned voice, lip-sync it, and keep every intermediate in B2 under one job.

## Used By
- UI: `/jobs/new` (create), `/` (Jobs library), `/job?id=<video-id>` (detail, run/resume, delete)
- API: `POST /sources/upload`, `POST /jobs`, `GET /jobs`, `GET /jobs/{video_id}`, `POST /jobs/{video_id}/run`, `DELETE /jobs/{video_id}`, `GET /models`
- Job: one in-process worker thread (`service/job_queue.py`), one GPU job at a time
- CLI: `services/api/scripts/dub.py` (`upload`, `run`, `resume`, `status`) for a GPU host without the UI

## Core Functions
- `services/api/app/service/jobs.py` — `JobService.create/run/view/list_jobs/delete`
- `services/api/app/service/pipeline.py` — `DubbingPipeline.run()`: stage plan, resume rule, model-family release, status
- `services/api/app/service/stages.py` — `run_extract`, `run_transcribe`, `run_translate`, `run_voice`, `run_lipsync`, `ai_tags()`
- `services/api/app/service/job_queue.py` — FIFO, one worker, live status (`LiveStatus`: current stage, job `progress`, and for long stages `stage_progress` + `stage_detail`, e.g. voice `segment 3/12`, lip sync `frame 120/250`, so the bar moves inside a stage)
- `services/api/app/service/adapters.py` — `ModelAdapters`, `default_adapters()` (lazy; no ML import at construction)
- `services/api/app/repo/asr_whisper.py`, `translate_madlad.py`, `translate_m2m100.py`, `voice_openvoice.py`, `lipsync_tbdub.py`, `lipsync_musetalk.py`, `face_mask_mediapipe.py` (model adapters)
- `services/api/app/repo/media_ffmpeg.py` — probe, extract, `time_fit()`, `assemble_track()`, `mux()`, `encode_frames()`, `read_container_tags()`
- `services/api/app/repo/device.py` — `resolve_device()`: CUDA, then MPS, then CPU (`DUBBING_DEVICE` overrides)
- `apps/web/src/components/jobs/new-job-form.tsx`, `jobs-library.tsx`, `job-detail.tsx`, `stage-timeline.tsx`

## Canonical Files
- Stage pattern: `services/api/app/service/stages.py::run_translate`
- Adapter pattern: `services/api/app/repo/translate_madlad.py`

## Inputs
- `CreateJobRequest`: `video_id` (slug), `source_key` (minted by `POST /sources/upload`), `speaker_id`, `target_languages` (1..6 of `en es fr zh ja ko`), `source_lang` (optional, else Whisper detects it), `translator` (`madlad400-3b-mt` | `m2m100-1.2b`), `lip_sync` (on/off), `lip_sync_model` (`tbdub-v1.1-student` or `musetalk-1.5`)

## Outputs
- `dubbing/jobs/<video-id>/source-audio.wav`, `speech-text.json`, `<lang>/translation.json`, `<lang>/audio.wav`
- `dubbing/variants/<video-id>/<lang>.mp4` with object metadata `ai-dubbed`, `ai-label`, `sha256`, `video-id`, `language`, `speaker-id`, `consent-sha256`, `lip-synced`, and MP4 tags `comment=AI-dubbed`, `ai_dubbed=true`, `ai_label=AI-dubbed`, `source_video_id`, `language`
- `dubbing/manifests/<video-id>.json` (see [manifest.md](manifest.md))

## Flow
- New forms and CLI runs default to TBDub V1.1 Student. The form uses `GET /models` to disable unavailable choices and falls back to MuseTalk when TBDub is unavailable. Older requests that omit `lip_sync_model` keep MuseTalk behavior.
- The browser gets a presigned PUT and uploads the source straight to B2
- `POST /jobs` verifies the object (HEAD + magic bytes), runs the consent gate, writes the manifest and queues the job (202)
- The worker runs stage-major: extract, transcribe, every translate, every voice, every lip sync. Each model family is loaded once and released (`del`, `gc.collect()`, `torch.cuda.empty_cache()`) before the next, so peak memory is the largest single stage
- Translate: MADLAD-400 is sentence-level, so each Whisper segment is split into sentences, translated one sentence per input and rejoined (`translate_madlad.py::split_sentences`); a segment holding a sentence end plus the next fragment otherwise loses its first sentence
- Voice: MeloTTS speaks each segment in the target language, OpenVoice V2 converts it to the speaker's tone color, `time_fit()` stretches it into its slot (`atempo` 0.8 to 1.25, then pad or trim), `assemble_track()` lays the segments on silence of the source duration
- TBDub V1.1 Student takes a constant-25-fps source and the dubbed WAV. The worker checks track duration and renders each language in a dedicated Python 3.10 child process. FFmpeg copies the rendered video stream, replaces its audio with the dubbed WAV, and adds the AI-dubbed tags.
- MuseTalk 1.5 uses a MediaPipe lower-face mask and encodes the rendered frames with the dubbed track. Its 256x256 mouth crop can appear softer than the rest of the frame. The form displays this warning only for MuseTalk.
- With lip sync off, FFmpeg muxes dubbed audio onto the source video. Legacy MuseTalk jobs on unsupported devices also use this path and record a warning.
- The manifest is written after every stage

## Edge Cases
- No consent record, revoked consent, or a reference whose SHA-256 changed → `409 consent_required|consent_revoked|consent_mismatch` before any model loads; the job records `status=refused`
- Source not uploaded → `404 upload_missing`; wrong type → `415`; existing video id → `409 job_exists`
- The job page names the first failed stage and its error in an alert at the top, with Run / Resume as the recovery; while a stage runs, the row the worker reports as current reads Running with a spinner
- A saved TBDub choice without its runtime or weights fails the stage with setup guidance. Install the missing dependency and resume the job to use its saved model.
- A per-language stage fails → that language is skipped, others continue; status `partial` if any variant exists, else `failed`
- Shared stage (extract, transcribe) fails → `failed` with the error on the stage record
- Run while queued/running → `409 job_running`
- `HF_ENDPOINT` set to a mirror → the stage fails with a clear error before downloading
- Process killed mid-run → `POST /jobs/{id}/run` resumes from the last finished stage

## UX States (if applicable)
- Empty: Jobs library prompts "New job"; New job shows an "Add a speaker" button and keeps "Upload and dub" disabled (with the reason) until a consented speaker exists
- Loading: skeleton rows; job detail polls every 2 s while active and shows the current stage
- Error: `ErrorState` with retry; refused/failed jobs show the reason in an alert

## Verification
- Test files: `services/api/tests/test_pipeline.py`, `test_dubbing_routes.py`, `test_consent.py`, `test_dubbing_media.py`, `test_lipsync_selection.py`, `test_tbdub_adapter.py`, and the web dubbing schema and selector tests
- Required cases: full run, AI labels on every variant, consent gate before any load, resume skip, lip-sync fallback, model release between families
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_pipeline.py -q`
- Default pre-PR verify command: `pnpm verify`
- Full local verify command: `pnpm verify:full`; GPU: `pnpm test:live:gpu` (see [verification.md](../verification.md))
- Pass criteria: all unit tests green without torch; on the GPU host the live test passes and `pnpm gpu:preflight` stays under 24 GiB per stage

## Related Docs
- [README.md](../../README.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [docs/app-workflows.md](../app-workflows.md)
- [infra/gpu-vm/README.md](../../infra/gpu-vm/README.md)
