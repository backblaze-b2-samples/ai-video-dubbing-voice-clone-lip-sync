<!-- last_verified: 2026-12-14 -->
<!-- gen:begin readme-header -->
# AI Video Dubbing Voice Clone Lip Sync

Every language variant, every intermediate and the consent behind the voice, kept together in B2. Dub a source video into several languages with open models on one GPU (Whisper, MADLAD-400, OpenVoice V2 with MeloTTS, TBDub V1.1 Student), cloning a voice only from a consented reference sample, and keep every stage output and language variant in Backblaze B2 under one job with a manifest.

Built for developers and AI coding agents: the scaffolding, the storage
wiring and the agent-facing docs are already done, so you start on your
app's own features instead of rebuilding the same shell. Storage is
**[Backblaze B2](https://www.backblaze.com/sign-up/ai-cloud-storage?utm_source=github&utm_medium=referral&utm_campaign=ai_artifacts&utm_content=b2ai-video-dubbing-language-variants)**, integrated through the S3-compatible API.

**What you get out of the box:**
- Full-stack dashboard UI (Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query)
- Dubbing Jobs — transcribe, translate, voice and lip-sync a source video per language
- Consented Speakers — reference sample plus written consent record, checked before any voice is cloned
- Job Manifest — per-video record of every stage output, checksum, model revision, license and consent
- Translation Edit and Re-render — fix a translated segment and re-render only that language
- Variants and Review Links — browse AI-dubbed variants and issue presigned review links
- Bucket Explorer — browse, preview and download every object in the bucket
- Metadata Extraction — image dimensions, EXIF, PDF info, checksums in the explorer
- Settings — theme, default languages, translation model and review link lifetime
- Backend with a strict layered architecture and structural tests (FastAPI, Python 3.12+, boto3, Pydantic v2, PyTorch, Transformers, OpenVoice, MeloTTS, TBDub, MuseTalk, ffmpeg)
- Agent-optimized docs — your AI coding agent can read the repo and start contributing immediately
<!-- gen:end readme-header -->

## Results

One 10-second clip, dubbed by this app on a single NVIDIA A40 48 GB with TBDub V1.1 Student lip sync. The speaker is an AI-generated fictional person, not a real one; every variant carries the AI-dubbed label. Click a frame to play the video.

<table>
  <tr>
    <th>Original (Spanish)</th>
    <th>Dubbed to French</th>
    <th>Dubbed to English</th>
  </tr>
  <tr>
    <td><a href="docs/media/original-es.mp4"><img src="docs/media/original-es.jpg" alt="Original Spanish clip of an AI-generated fictional speaker" width="240"></a></td>
    <td><a href="docs/media/dubbed-fr.mp4"><img src="docs/media/dubbed-fr.jpg" alt="The same clip dubbed to French with the cloned voice and lip sync" width="240"></a></td>
    <td><a href="docs/media/dubbed-en.mp4"><img src="docs/media/dubbed-en.jpg" alt="The same clip dubbed to English with the cloned voice and lip sync" width="240"></a></td>
  </tr>
</table>

<!-- gen:begin readme-screenshots -->
## What it looks like

**Jobs**: every dubbing job with its speaker, target languages, stage progress and status.

![Jobs library listing two dubbing jobs with their languages and status](docs/images/jobs-library.png)

**New job**: upload the source straight to B2, pick a consented speaker, the target languages, the translation model and the lip-sync model.

![New dubbing job form with source upload, speaker, languages, translation model and lip-sync model](docs/images/new-job.png)

**Job detail**: per-language players, an editable translation per segment, and every stage with its model, pinned revision, license, checksum and timing.

![Dubbing job detail with per-language transcript and translation editor and the stage table](docs/images/job-detail.png)

**Variants**: every AI-dubbed, lip-synced variant grouped by video, with presigned review links.

![Variants page grouping AI-dubbed language variants by video](docs/images/variants.png)
<!-- gen:end readme-screenshots -->

## Why this sample

AI video dubbing with voice cloning and lip sync turns one video into several
languages and produces far more than the final renders: a timed transcript, a translation per language, synthetic speech per
language, and a lip-synced video per language. When one translated line is
wrong you want to fix that line and re-render that one language, not redo
everything. This open source sample keeps every one of those artifacts in Backblaze B2
under one job prefix, with a manifest that records each output's checksum, the
model and pinned revision that produced it, its license, and the consent record
the voice was cloned under.

It is for localization and media engineers who dub their own video libraries
with open models on a single GPU and must keep every intermediate traceable.

**Where B2 fits.** Backblaze B2, S3-compatible object storage, holds the source, every stage output and each language
variant under `dubbing/`, so a single language can be fixed and re-rendered
later, an interrupted job resumes from what is already stored, and reviewers
get presigned links instead of a public bucket. It implements the
[batch voice generation and dubbing architecture](https://github.com/backblaze-b2-samples/b2-voice-ai-reference-architectures/tree/main/architectures/batch-voice-generation-and-dubbing)
with open models; for hosted voice and video providers, see
[Genblaze](https://github.com/backblaze-labs/genblaze).

## How it works

1. **Consented speaker.** Upload a 20 to 60 s reference sample and the written
   consent it was recorded under. No voice is cloned without that record.
2. **Upload a source** (one speaker facing the camera) and pick target languages.
3. **Transcribe** with Whisper large-v3-turbo (segment timestamps, language auto-detect).
4. **Translate** the transcript text of each segment with MADLAD-400 3B (or the
   lighter M2M100 1.2B).
5. **Voice cloning**: MeloTTS text-to-speech speaks each segment, OpenVoice V2 converts it to the
   consented speaker's tone color, and each segment is time-fitted to its slot.
6. **Lip sync** the dubbed audio with TBDub V1.1 Student on a Linux host
   with CUDA 12.8. Select MuseTalk 1.5 for Apple MPS or for CUDA hosts without
   the TBDub runtime. Every render carries the AI-dubbed label in B2 object
   metadata, MP4 tags and the job manifest.
7. **Review**: inline players and presigned review links per variant.

Stages load one model family at a time and release it before the next, so peak
GPU memory is the largest single stage. The manifest is written after every
stage; Run / Resume skips any stage whose stored output still matches its
recorded SHA-256.

**MuseTalk quality.** MuseTalk 1.5 regenerates a 256x256 mouth region, so
the mouth looks visibly softer than the rest of the frame. Turn lip sync off
on the New job form to keep the original video with the dubbed audio.

## Quick Start

To dub the sample clips in [`examples/`](examples/) step by step, follow the
[walkthrough](docs/walkthrough.md) after this setup.

You need Node.js >= 20, pnpm >= 10, Python >= 3.12 and a free
**[Backblaze B2 account](https://www.backblaze.com/sign-up/ai-cloud-storage?utm_source=github&utm_medium=referral&utm_campaign=ai_artifacts&utm_content=b2ai-video-dubbing-language-variants)**.
ffmpeg comes bundled (`imageio-ffmpeg`).

The app runs in one of two modes. Run one at a time, never both:

- **Without models** (`pnpm dev`): the UI and an API with no model installed.
  Speakers, uploads, the bucket explorer and job creation all work, but a job
  stops at its first model stage. Use it to explore the app and its B2 layout.
- **With models** (`pnpm dev:models`): the same UI with an API that runs the
  whole dubbing pipeline (transcription, translation, voice cloning and lip
  sync). It needs the model stack, installed once with
  `pnpm models:setup:local`, or a GPU host
  ([infra/gpu-vm/README.md](infra/gpu-vm/README.md)).

### 1. Run setup

```bash
pnpm run setup
```

This copies `.env.example` to `.env` only when `.env` does not already exist,
installs workspace dependencies, creates `services/api/.venv` (Python 3.12+) and
installs `services/api/requirements.lock`. It is safe to rerun.

> Use the `pnpm run` form: `setup` (like `doctor`) is a built-in pnpm command
> before pnpm 11, so bare `pnpm setup` would run pnpm's own command instead.

### 2. Add your B2 credentials

Open `.env` and head to the [Backblaze B2 dashboard](https://secure.backblaze.com/b2_buckets.htm?utm_source=github&utm_medium=referral&utm_campaign=ai_artifacts&utm_content=b2ai-video-dubbing-language-variants):

<!-- gen:begin readme-credentials -->
1. **Create a bucket** and an **application key** with `Read and Write`
   permission, then paste each value into `.env`:
   - `B2_APPLICATION_KEY_ID` — B2 application key ID (**keyID** in the B2 console)
   - `B2_APPLICATION_KEY` — B2 application key (**applicationKey**), shown once at creation
   - `B2_BUCKET_NAME` — bucket unique name (**Bucket Unique Name** in the B2 console)
   - `B2_REGION` — the region inside the bucket's **Endpoint** (`s3.<region>.backblazeb2.com`); the S3 endpoint is derived from it

   B2 shows an application key once, at creation. The optional variables are
   documented in `.env.example` and in the delivery runbooks.
<!-- gen:end readme-credentials -->

[docs/setup-b2.md](docs/setup-b2.md) creates the bucket, a key with only the
capabilities the app needs, and the CORS rule that lets the browser upload
straight to the bucket from `http://localhost:3000`.

### 3. Run the app without models

```bash
pnpm dev
```

Frontend at `localhost:3000`, API at `localhost:8000` (Swagger UI at `/docs`).
`pnpm dev` runs `pnpm run doctor` first and explains any setup problem. A job
created in this mode stops at its first model stage with a message naming the
install step. That is expected.

### 4. Run the app with models

To dub on your own machine, stop `pnpm dev` first (Ctrl+C in its terminal).
The local model stack runs on Apple silicon (MPS) with MuseTalk 1.5.
You need
[uv](https://docs.astral.sh/uv/getting-started/installation/).

Install the model stack once. It creates a Python 3.11 virtualenv outside the
repository (`~/.venvs/dubbing-models`, or the path in `MODELS_VENV`), builds the
lip sync dependencies from source (several minutes) and downloads the pinned
weights. Add `--skip-lipsync` to skip lip sync entirely.

```bash
pnpm models:setup:local
```

Start the app with the models:

```bash
pnpm dev:models
```

It uses the lighter M2M100 translation model by default (set `TRANSLATOR` to
change it). Then dub a short clip into Spanish and French. The form selects
MuseTalk when TBDub is unavailable. Without either model, it creates audio-only
dubs. Set `LIPSYNC_ALLOW_CPU=1` to enable a slow MuseTalk CPU attempt.

**On a GPU host.** Use `bash infra/gpu-vm/setup.sh` to install the API and
models. Run `bash infra/gpu-vm/setup.sh start` after configuring B2. The runbook
covers the driver check, verification, and SSH tunnel for the web UI.
[GPU host runbook](infra/gpu-vm/README.md)

### Supported local environments

macOS, Linux and WSL2 (native Windows is not supported: the dev scripts use
POSIX shell syntax). See [docs/verification.md](docs/verification.md#local-environments).

## Consent and labelling

A voice is cloned only from a reference sample stored with a written consent
record, checked before a job is queued and again before any voice model loads;
revoking it blocks future cloning. Every variant is labelled AI-dubbed in B2
object metadata, MP4 container tags and the manifest. Details:
[docs/features/speakers-consent.md](docs/features/speakers-consent.md) and
[docs/SECURITY.md](docs/SECURITY.md).

## Models and licenses

Every model is pinned to a full commit SHA (or a SHA-256 for a file asset) in
[`services/api/app/config/models.py`](services/api/app/config/models.py), and
only permissively licensed models are allowed. **The repository's MIT license
does not cover model weights**: check each model's license against your use.
The full table, the license notes and the models considered and excluded are in
[docs/models.md](docs/models.md). Every model and GPL-family dependency, with its
license source, is listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Spanish and BETO.** MeloTTS uses BETO as its Spanish text frontend, and
BETO's authors note that its training corpora may not all be cleared for
commercial use. **MuseTalk and HDTF.** MuseTalk's authors ask users to contact
the HDTF dataset owners about commercial use of its weights. Both notes are in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Core Features

<!-- gen:begin readme-core-features -->
- [Dubbing Jobs](docs/features/dubbing-jobs.md) — transcribe, translate, voice and lip-sync a source video per language
- [Consented Speakers](docs/features/speakers-consent.md) — reference sample plus written consent record, checked before any voice is cloned
- [Job Manifest](docs/features/manifest.md) — per-video record of every stage output, checksum, model revision, license and consent
- [Translation Edit and Re-render](docs/features/translation-edit-rerender.md) — fix a translated segment and re-render only that language
- [Variants and Review Links](docs/features/variants-review.md) — browse AI-dubbed variants and issue presigned review links
- [Bucket Explorer](docs/features/file-browser.md) — browse, preview and download every object in the bucket
- [Metadata Extraction](docs/features/metadata-extraction.md) — image dimensions, EXIF, PDF info, checksums in the explorer
- [Settings](docs/features/settings.md) — theme, default languages, translation model and review link lifetime
<!-- gen:end readme-core-features -->

## Tech Stack

- TypeScript, Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query
- Python 3.12+ (API, tests, CI), FastAPI, boto3, Pydantic v2, imageio-ffmpeg
- Model stack (Python 3.11): PyTorch 2.0.1, Transformers, MeloTTS, OpenVoice V2,
  TBDub V1.1 Student, MuseTalk 1.5 (fallback), MMPose (DWPose), MediaPipe
- Backblaze B2 (S3-compatible API): one boto3 client with the
  `b2ai-video-dubbing-language-variants` user agent, endpoint derived from `B2_REGION`
- pnpm workspaces (monorepo)

## Commands

<!-- gen:begin readme-commands -->
| Command | What it does |
| --- | --- |
| `pnpm run setup` | One-time cold start: copy `.env.example` → `.env` (only if missing), install workspace deps, create the backend venv, install locked API deps |
| `pnpm dev` | Start frontend + backend (runs the `pnpm run doctor` preflight first) |
| `pnpm models:setup:local` | Install the model stack and pinned weights in a Python 3.11 virtualenv outside the repo (`MODELS_VENV`, default `~/.venvs/dubbing-models`); add `--skip-lipsync` to skip lip sync |
| `pnpm dev:models` | Start frontend + an API that runs the models from that virtualenv (`TRANSLATOR` defaults to `m2m100-1.2b`); stop `pnpm dev` first |
| `pnpm wait-ready` | Block until the running web + API answer, print one line, exit 0/1 — use instead of sleeping before driving the app |
| `pnpm contract:export` | Export the FastAPI OpenAPI contract into `docs/api/openapi.json` |
| `pnpm contract:check` | Verify the exported contract and the generated client routes agree, both ways |
| `pnpm gen:api` | Regenerate the shared types, the client route registry and the query-key factory from the exported contract |
| `pnpm gen:docs` | Regenerate the marker-delimited doc regions from `docs/exec-plans/sample.json` |
| `pnpm gen:check` | Fail if any generated file or doc region is stale (first step of `pnpm verify:web`) |
| `pnpm verify` | Credential-free pre-PR suite — runs `check:agent-docs`, `verify:api`, then `verify:web` |
| `pnpm verify:full` | `pnpm verify` plus Playwright E2E; needs a live local stack, real `.env`, a free web port, and Chromium |
| `pnpm test:verify` | Run throwaway verification specs from `apps/web/e2e/verify/` against the app, with the shared browser fixtures |
<!-- gen:end readme-commands -->

`pnpm verify` is the gate to run before opening a PR. It needs
`services/api/.venv` from `pnpm run setup`, but no B2 credentials, GPU or
browser, and it breaks down into `pnpm verify:api` (backend lint, tests,
structure), `pnpm verify:web` (frontend lint, unit tests, typecheck + build),
and `pnpm check:agent-docs` (agent-doc drift). GPU-side commands:
`pnpm models:setup`, `pnpm gpu:preflight`, `pnpm test:live:gpu`. The full
reference is in [docs/dev-workflows.md](docs/dev-workflows.md#commands).

<!-- gen:begin readme-deploy-button -->
_This app does not ship a one-click deploy button._
<!-- gen:end readme-deploy-button -->

## Deployment

There is no one-click deploy: the API loads PyTorch models and needs a GPU
host, which serverless platforms do not provide. Run the API on a GPU VM
([infra/gpu-vm/README.md](infra/gpu-vm/README.md)) and the web app locally or
anywhere that can reach it.

## Documentation Map

<!-- gen:begin readme-doc-map -->
| Doc | Purpose |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Agent table of contents — start here |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System layout, layering, data flows |
| [docs/features/](docs/features/) | Feature docs (dubbing jobs, consented speakers, job manifest, translation edit and re-render, variants and review links, bucket explorer, metadata extraction, settings) |
| [docs/design-system.md](docs/design-system.md) | Design tokens, primitives, loader, error/empty states |
| [docs/app-workflows.md](docs/app-workflows.md) | User journeys |
| [docs/dev-workflows.md](docs/dev-workflows.md) | Engineering workflows, command index, releases |
| [docs/verification.md](docs/verification.md) | What each gate checks, and failure recovery |
| [docs/models.md](docs/models.md) | Pinned models, their licenses, and models considered and excluded |
| [infra/gpu-vm/README.md](infra/gpu-vm/README.md) | GPU host runbook: install, preflight, live test, SSH tunnel |
| [docs/frontend-conventions.md](docs/frontend-conventions.md) | Frontend conventions, screens, data fetching |
| [docs/SECURITY.md](docs/SECURITY.md) | Security principles |
| [docs/RELIABILITY.md](docs/RELIABILITY.md) | Reliability expectations |
| [docs/api/openapi.json](docs/api/openapi.json) | The checked-in API contract the client seam is generated from |
| [docs/exec-plans/](docs/exec-plans/) | Execution plans, tech debt, and the sample manifest |
<!-- gen:end readme-doc-map -->

## FAQ

**Can I use it in production?**
Only after your own validation. It is a sample Backblaze maintains to show
Backblaze B2 in an AI video dubbing workflow. Before production use, note that there is no authentication, the
API is meant to run on a private host, and the model licenses
([docs/models.md](docs/models.md)) are yours to check against your use.

**Does it need a GPU?**
TBDub requires a Linux CUDA host with the CUDA 12.8 runtime. MuseTalk supports
CUDA and Apple MPS. On CPU-only hosts the form defaults to audio-only dubs.
Set `LIPSYNC_ALLOW_CPU=1` to enable a slow MuseTalk CPU attempt.

**Can it dub several speakers in one video?**
No. The pipeline dubs one speaker per video; speaker diarization is out of scope.

**Why not a hosted voice or dubbing API?**
This sample shows an open source dubbing pipeline with self-hosted models on
your own GPU. For hosted providers, see
[Genblaze](https://github.com/backblaze-labs/genblaze).

**Where do I get help or report bugs?**
Repository issues: [GitHub Issues](https://github.com/backblaze-b2-samples/ai-video-dubbing-voice-clone-lip-sync/issues).
B2 account, billing or API help: [Backblaze Support](https://www.backblaze.com/help).

## Maintenance and support

Backblaze maintains this open-source sample to help developers get started with
B2. It is not covered by the Backblaze service level agreement, and no SLA is
provided for the repository software; any B2 service or support commitments
are governed separately by the applicable Backblaze terms and support plan.

## Contributing

Start with [AGENTS.md](AGENTS.md). For local commit hooks, follow
[the pre-commit workflow](docs/verification.md#pre-commit).

## License

MIT License for the code in this repository; see [LICENSE](LICENSE). Model
weights are not covered (see [docs/models.md](docs/models.md)).

## Related projects

- [B2 voice AI reference architectures](https://github.com/backblaze-b2-samples/b2-voice-ai-reference-architectures): this sample implements `architectures/batch-voice-generation-and-dubbing` with open models.
- [Genblaze](https://github.com/backblaze-labs/genblaze): the route for hosted voice, video and image providers with B2 storage.
- Built from the [vibe-coding-starter-kit](https://github.com/backblaze-b2-samples/vibe-coding-starter-kit) template.
