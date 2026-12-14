<!-- last_verified: 2026-11-26 -->
# Architecture

## Components

<!-- gen:begin arch-components -->
Dub a source video into several languages with open models on one GPU (Whisper, MADLAD-400, OpenVoice V2 with MeloTTS, TBDub V1.1 Student), cloning a voice only from a consented reference sample, and keep every stage output and language variant in Backblaze B2 under one job with a manifest.

- **apps/web/** — Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query
  - Dubbing Jobs (`/jobs/new`) — transcribe, translate, voice and lip-sync a source video per language
  - Consented Speakers (`/speakers`) — reference sample plus written consent record, checked before any voice is cloned
  - Translation Edit and Re-render (`/job`) — fix a translated segment and re-render only that language
  - Variants and Review Links (`/variants`) — browse AI-dubbed variants and issue presigned review links
  - Bucket Explorer (`/files`) — browse, preview and download every object in the bucket
  - Settings (`/settings`) — theme, default languages, translation model and review link lifetime
- **services/api/** (FastAPI, Python 3.12+, boto3, Pydantic v2, PyTorch, Transformers, OpenVoice, MeloTTS, TBDub, MuseTalk, ffmpeg)
  - REST API for every operation the frontend consumes, exported to `docs/api/openapi.json`
  - Backblaze B2 (S3-compatible API) access isolated in the `repo/` layer
  - Job Manifest — per-video record of every stage output, checksum, model revision, license and consent
  - Metadata Extraction — image dimensions, EXIF, PDF info, checksums in the explorer
  - Structured JSON logging with request tracing, plus `/health` and Prometheus `/metrics`
- **packages/shared/** — TypeScript types generated from the API contract by `pnpm gen:api`, consumed by `apps/web/` as a workspace dependency (pnpm workspaces)
<!-- gen:end arch-components -->

## Backend Layering

The API follows a strict layered architecture:

```
types/     Pydantic models (manifest, consent record, requests, views), no logic
  |
config/    Settings and the pinned model registry (config/models.py)
  |
repo/      Every external system: boto3 (B2), ffmpeg, and the lazy model
           adapters (Whisper, MADLAD/M2M100, MeloTTS+OpenVoice, TBDub, MuseTalk, MediaPipe)
  |
service/   Consent gate, jobs, pipeline + stages, job queue, review links
  |
runtime/   FastAPI routes: map requests to services, errors to HTTP
```

### Layering Rules

1. Dependencies flow downward only: `types` -> `config` -> `repo` -> `service` -> `runtime`
2. No backward imports (e.g., service must not import from runtime)
3. `boto3` only in `repo/`; model libraries (torch, transformers, MeloTTS, OpenVoice, MuseTalk, MediaPipe, OpenCV, numpy) only in `repo/` and only inside functions (`tests/test_structure.py::test_model_libraries_are_lazy_and_only_in_repo`), so the API, CI and every unit test run without them
4. All boundary data uses Pydantic models (no raw dicts across layers)
5. Authored Python files under `services/api/app/` stay under 300 lines

### Directory Structure

<!-- gen:begin arch-directory -->
```
services/api/
  main.py                  App entrypoint, middleware, router registration
  app/
    types/                 Pydantic models, and the response-model base
    config/                Settings loaded from environment
    repo/                  B2 S3 client (data access layer)
    service/               Business logic
    runtime/               FastAPI route handlers
  scripts/                 Operational scripts (OpenAPI export, bucket CORS)
  tests/                   pytest tests (structural + integration)
```
<!-- gen:end arch-directory -->

## Boundary Invariants

- **No external SDK leakage**: `boto3` and every model library are confined to `app/repo/`. Services receive model adapters through `service/adapters.py::ModelAdapters`, which is how unit tests inject fakes.
- **One model family loaded at a time**: the pipeline runs stage-major and releases each family (`del`, `gc.collect()`, `torch.cuda.empty_cache()`) before the next, so peak GPU memory is the largest single stage.
- **One GPU job at a time**: `service/job_queue.py` is an in-process FIFO with one worker thread. Live status is in memory; the manifest in B2 is the durable record.
- **Single manifest writer**: the API process is the only writer of `dubbing/manifests/<video-id>.json`; read-modify-write runs under a per-video lock (`repo/manifest_store.py`). See [docs/RELIABILITY.md](docs/RELIABILITY.md).
- **Consent before cloning**: `service/consent.py::ConsentService.verify` runs before a job is queued and at the start of the voice stage; the voice stage reads its reference only from the consent record.
- **Pinned models only**: every load goes through `repo/model_cache.py` with a revision from `config/models.py`; `HF_ENDPOINT` mirrors are refused.
- **No cross-layer mutable state**: caches and counters are module-local and lock-guarded (listing cache, connectivity cache, download counter, rate limit, metrics, job queue).
- **Validated inputs**: every id matches `^[a-z0-9][a-z0-9-]{0,62}$`; languages are from the registry; the API mints every object key.

## Deployment

- **Local dev**: `pnpm dev` runs web (`localhost:3000`) and API (`localhost:8000`). The default venv has no model libraries: the UI, uploads, consent records and the bucket explorer work, and a job stops at its first model stage with an install hint.
- **GPU host**: the API, with `requirements-model.txt` installed in a Python 3.11 venv, runs on a CUDA VM (reference hardware: a single NVIDIA A40 48 GB). The web app runs locally and reaches it through an SSH tunnel. Runbook: [infra/gpu-vm/README.md](infra/gpu-vm/README.md).
- No serverless target: the API loads PyTorch models in-process. `deployment_targets` in `docs/exec-plans/sample.json` is empty.

External provisioning and deployment remain explicit user-approved actions.

## Data Stores

<!-- gen:begin arch-data-stores -->
- **Backblaze B2 (S3-compatible API)** — the only data store; there is no application database
  - Every object this app writes lives under the `dubbing/` key prefix of one bucket
  - Listing, per-key metadata and presigned URLs all come from the S3 surface below
  - The primary entity is `DubbingManifest`; one dubbing job is one object
<!-- gen:end arch-data-stores -->

## External Services

<!-- gen:begin arch-external-services -->
- **Backblaze B2 (S3-compatible API)** — reached only through `services/api/app/repo/`, using:
  - `presigned PUT` — the browser uploads the source video and the reference sample straight to B2
  - `head_object` — verify uploads, confirm a finished stage's checksum before skipping it on resume, and the /health probe
  - `put_object` — store every stage output, consent record, variant and manifest with a sha256
  - `get_object` — read the inputs of the next stage and the manifest
  - `list_objects_v2` — list jobs, speakers and variants, and back the full-bucket explorer
  - `delete_object` — delete a job, revoke a reference sample, replace a stale variant
  - `presigned GET` — per-variant review links and explorer downloads without a public bucket
<!-- gen:end arch-external-services -->

## Trust Boundaries

See [docs/SECURITY.md](docs/SECURITY.md) for full security documentation.

- **Frontend -> API**: CORS-restricted to configured origins; `CORSMiddleware` is outermost so even 500s carry CORS headers ([docs/RELIABILITY.md](docs/RELIABILITY.md#error-handling)). A per-IP rate limiter sits inside it. The API has no authentication: on a GPU host it binds to `127.0.0.1` behind an SSH tunnel.
- **API -> B2**: application key, SigV4, user agent `b2ai-video-dubbing-language-variants`, endpoint derived from `B2_REGION`.
- **Browser -> B2**: presigned PUTs (15 min, size and content type signed in) for sources and reference samples; presigned GETs for previews and review links (60 s to 7 days). The bucket stays private.
- **API -> Hugging Face / GitHub**: pinned revisions only, at setup time. MeloTTS and TBDub run with the Hub offline.

## Data Flows

- **Add a speaker**: Browser -> `POST /speakers/reference-upload` (presigned PUT) -> PUT to `dubbing/consent/<id>/reference.*` -> `POST /speakers` (API verifies and hashes the sample, writes `consent.json`)
- **Create a job**: Browser -> `POST /sources/upload` -> PUT to `dubbing/sources/<id>/source.*` -> `POST /jobs` (verify source, consent gate, write manifest, enqueue) -> worker
- **Run**: worker -> extract (`source-audio.wav`) -> transcribe (`speech-text.json`) -> translate per language (`<lang>/translation.json`) -> consent gate -> voice per language (`<lang>/audio.wav`) -> lip sync per language (`dubbing/variants/<id>/<lang>.mp4`), manifest written after each stage
- **Fix one language**: `PUT .../translation` (marks voice + lip sync stale) -> `POST .../rerender` (deletes the stale variant, re-runs that language only)
- **Review**: `POST /jobs/{id}/review-links` -> presigned GETs per variant
- **Explorer**: `GET /files` lists the whole bucket; deleting under `dubbing/` answers 409

The manifest stores the selected lip-sync model. With TBDub, the worker
normalizes the source to 25 fps once per run and starts a Python 3.10 child
process for each target language after voice synthesis releases its models.
Each child exits before the next language starts. MuseTalk uses the API's
in-process model stack and frame encoder. Both publish to the same variant
keys and attach the same AI-dubbed labels.

## Observability

- Structured JSON logging on all requests with `request_id`; each stage logs failures with the video id
- Per-stage `seconds` and errors in the manifest; live stage and progress in `GET /jobs/{id}` (`JobView.live`)
- `/metrics` endpoint (Prometheus format: request count, latency)
- `/health` endpoint (B2 connectivity check)
- `scripts/gpu_preflight.py` reports peak VRAM per stage on the GPU host

## API Contract

<!-- gen:begin arch-api-contract -->
- Checked-in OpenAPI artifact: `docs/api/openapi.json`
- Export / check: `pnpm contract:export` / `pnpm contract:check`
- Generate the client seam from it: `pnpm gen:api` (drift gate: `pnpm gen:check`)
- FastAPI freshness test: `services/api/tests/test_openapi_contract.py`
- Frontend route drift test: `apps/web/src/lib/api-contract.test.ts`

The FastAPI routers and Pydantic models are the single source of truth. The
frontend's `API_CLIENT_ROUTES` registry, the `qk` query-key factory and the
shared TypeScript types are **generated** from the exported artifact by
`pnpm gen:api`, so the client cannot drift from the backend — there is no
hand-written copy left to disagree. The two contract tests are kept as a
belt-and-braces check that the generated files and the committed artifact are
still in step.

| Route | Returns | Generated client route |
| --- | --- | --- |
| `DELETE /files-by-key` | `DeleteFileResponse` | `fileByKeyDelete` |
| `DELETE /files/{key}` | `DeleteFileResponse` | `legacyFileDelete` |
| `DELETE /jobs/{video_id}` | `DeleteJobResponse` | `jobDelete` |
| `GET /files` | `FileMetadata[]` | `files` |
| `GET /files-by-key/detail` | `FileMetadataDetail` | `fileByKeyDetail` |
| `GET /files-by-key/download` | `FileUrlResponse` | `fileByKeyDownload` |
| `GET /files-by-key/metadata` | `FileMetadata` | `fileByKeyMetadata` |
| `GET /files-by-key/preview` | `FileUrlResponse` | `fileByKeyPreview` |
| `GET /files/{key}` | `FileMetadata` | `legacyFileMetadata` |
| `GET /files/{key}/download` | `FileUrlResponse` | `legacyFileDownload` |
| `GET /files/{key}/preview` | `FileUrlResponse` | `legacyFilePreview` |
| `GET /files/stats` | `UploadStats` | `fileStats` |
| `GET /files/stats/activity` | `DailyUploadCount[]` | `uploadActivity` |
| `GET /health` | `HealthStatus` | `health` |
| `GET /jobs` | `JobSummary[]` | `jobs` |
| `GET /jobs/{video_id}` | `JobView` | `job` |
| `GET /metrics` | — | _server-only_ |
| `GET /models` | `ModelCatalog` | `models` |
| `GET /speakers` | `SpeakerSummary[]` | `speakers` |
| `GET /speakers/{speaker_id}` | `ConsentRecord` | `speaker` |
| `POST /jobs` | — | `jobCreate` |
| `POST /jobs/{video_id}/languages/{lang}/rerender` | — | `jobRerender` |
| `POST /jobs/{video_id}/review-links` | `ReviewLink[]` | `jobReviewLinks` |
| `POST /jobs/{video_id}/run` | — | `jobRun` |
| `POST /sources/upload` | `PresignUploadResponse` | `sourceUpload` |
| `POST /speakers` | — | `speakerCreate` |
| `POST /speakers/{speaker_id}/revoke` | `ConsentRecord` | `speakerRevoke` |
| `POST /speakers/reference-upload` | `PresignUploadResponse` | `speakerReferenceUpload` |
| `PUT /jobs/{video_id}/languages/{lang}/translation` | `JobView` | `jobTranslationEdit` |
<!-- gen:end arch-api-contract -->

## Canonical Files

<!-- gen:begin arch-canonical-files -->
Hand-written — this is the file to edit:

- Layered API handler: `services/api/app/runtime/`
- Service orchestration: `services/api/app/service/`
- B2 data access (repo layer): `services/api/app/repo/b2_client.py`
- Pydantic models: `services/api/app/types/` (`base.py` carries the response-model config)
- Config (pydantic-settings): `services/api/app/config/settings.py`
- Structural tests: `services/api/tests/test_structure.py`
- OpenAPI exporter: `services/api/scripts/export_openapi.py`
- Frontend API client — error policy, transport, fallback: `apps/web/src/lib/api-client.ts`
- Frontend data layer — caching, invalidation, polling: `apps/web/src/lib/queries.ts`
- Shared type barrel: `packages/shared/src/types.ts`
- Generator policy: `scripts/gen/api-gen.config.json`
- Sample manifest behind the generated docs: `docs/exec-plans/sample.json`

Generated — **never hand-edit**; change the source and re-run the command:

- `docs/api/openapi.json` — `pnpm contract:export` (source: the routers and models)
- `packages/shared/src/generated/api-types.ts` — `pnpm gen:api`
- `apps/web/src/lib/generated/api-routes.ts` — `pnpm gen:api`
- `apps/web/src/lib/generated/query-keys.ts` — `pnpm gen:api`
- The marker-delimited regions of this file, `AGENTS.md`, `README.md` and the 0 `infra/` runbooks — `pnpm gen:docs`
<!-- gen:end arch-canonical-files -->

## Core Features

<!-- gen:begin arch-core-features -->
- [Dubbing Jobs](docs/features/dubbing-jobs.md) — transcribe, translate, voice and lip-sync a source video per language
- [Consented Speakers](docs/features/speakers-consent.md) — reference sample plus written consent record, checked before any voice is cloned
- [Job Manifest](docs/features/manifest.md) — per-video record of every stage output, checksum, model revision, license and consent
- [Translation Edit and Re-render](docs/features/translation-edit-rerender.md) — fix a translated segment and re-render only that language
- [Variants and Review Links](docs/features/variants-review.md) — browse AI-dubbed variants and issue presigned review links
- [Bucket Explorer](docs/features/file-browser.md) — browse, preview and download every object in the bucket
- [Metadata Extraction](docs/features/metadata-extraction.md) — image dimensions, EXIF, PDF info, checksums in the explorer
- [Settings](docs/features/settings.md) — theme, default languages, translation model and review link lifetime
<!-- gen:end arch-core-features -->

## References

<!-- gen:begin arch-references -->
- [docs/SECURITY.md](docs/SECURITY.md) — security principles and implementation
- [docs/RELIABILITY.md](docs/RELIABILITY.md) — reliability expectations
- [AGENTS.md](AGENTS.md) — architectural invariants and agent instructions
<!-- gen:end arch-references -->
