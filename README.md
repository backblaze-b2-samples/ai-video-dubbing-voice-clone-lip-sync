<!-- last_verified: 2026-11-26 -->
<!-- gen:begin readme-header -->
# AI Video Dubbing Voice Clone Lip Sync

Every language variant, every intermediate and the consent behind the voice, kept together in B2. Dub a source video into several languages with open models on one GPU (Whisper, MADLAD-400, OpenVoice V2 with MeloTTS, MuseTalk 1.5), cloning a voice only from a consented reference sample, and keep every stage output and language variant in Backblaze B2 under one job with a manifest.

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
- Settings — theme, default languages, translator and review link lifetime
- Backend with a strict layered architecture and structural tests (FastAPI, Python 3.12+, boto3, Pydantic v2, PyTorch, Transformers, OpenVoice, MeloTTS, MuseTalk, ffmpeg)
- Agent-optimized docs — your AI coding agent can read the repo and start contributing immediately
<!-- gen:end readme-header -->

<!-- gen:begin readme-screenshots -->

<!-- gen:end readme-screenshots -->

## Why this sample

Dubbing one video into several languages produces far more than the final
renders: a timed transcript, a translation per language, synthetic speech per
language, and a lip-synced video per language. When one translated line is
wrong you want to fix that line and re-render that one language, not redo
everything. This sample keeps every one of those artifacts in Backblaze B2
under one job prefix, with a manifest that records each output's checksum, the
model and pinned revision that produced it, its license, and the consent record
the voice was cloned under.

It is for localization and media engineers who dub their own video libraries
with open models on a single GPU and must keep every intermediate traceable.

**Where B2 fits.** B2 holds the source, every stage output and each language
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
4. **Translate** each segment with MADLAD-400 3B (or M2M100 1.2B on smaller GPUs).
5. **Voice**: MeloTTS speaks each segment, OpenVoice V2 converts it to the
   consented speaker's tone color, and each segment is time-fitted to its slot
   (`atempo` 0.8 to 1.25, then pad or trim).
6. **Lip sync** with MuseTalk 1.5 and a MediaPipe lower-face blend mask; every
   render is labelled AI-dubbed in object metadata, MP4 tags and the manifest.
7. **Review**: inline players and presigned review links per variant.

Stages load one model family at a time and release it before the next, so peak
GPU memory is the largest single stage. The manifest is written after every
stage; Run / Resume skips any stage whose stored output still matches its
recorded SHA-256.

## Quick Start

You need: Node.js >= 20, pnpm >= 10, Python >= 3.12 and a free
**[Backblaze B2 account](https://www.backblaze.com/sign-up/ai-cloud-storage?utm_source=github&utm_medium=referral&utm_campaign=ai_artifacts&utm_content=b2ai-video-dubbing-language-variants)**.
ffmpeg comes bundled (`imageio-ffmpeg`). The default setup runs the whole UI,
the upload and consent flows and the bucket explorer without any model
installed; dubbing itself needs the model stack ([Run the models](#run-the-models)),
on a GPU host or, slowly, on your own machine.

### Setup

**1. Run setup**

```bash
pnpm run setup
```

This copies `.env.example` to `.env` only when `.env` does not already exist,
installs workspace dependencies, creates `services/api/.venv` (Python 3.12+) and
installs `services/api/requirements.lock`. It is safe to rerun.

> Use the `pnpm run` form: `setup` (like `doctor`) is a built-in pnpm command
> before pnpm 11, so bare `pnpm setup` would run pnpm's own command instead.

**2. Add your B2 credentials**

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

> Walkthroughs: [creating a bucket](https://www.backblaze.com/docs/cloud-storage-create-and-manage-buckets) and [creating app keys](https://www.backblaze.com/docs/cloud-storage-create-and-manage-app-keys).

The browser uploads straight to the bucket, so allow your local origin once:
`services/api/.venv/bin/python services/api/scripts/setup_b2_cors.py --origin http://localhost:3000`.

**3. Run it**

```bash
pnpm dev
```

Frontend at `localhost:3000`, API at `localhost:8000` (Swagger UI at `/docs`).
`pnpm dev` runs `pnpm run doctor` first and explains any setup problem.

Without the model stack you can add a speaker and create a job: the job stops
at its first model stage with a message naming the install step. That is
expected.

### Run the models

**On a GPU host (the intended setup).** Follow
[infra/gpu-vm/README.md](infra/gpu-vm/README.md): an NVIDIA A40 48 GB runbook with the
driver check, a Python 3.11 `uv` venv, `requirements-model.txt`,
`pnpm models:setup`, the VRAM preflight and an SSH tunnel to the web UI.

**Locally on an Apple-silicon Mac (MPS, M2M100, lip sync on).** Every stage
runs on MPS; a 10 s clip takes about 6 minutes end to end, most of it lip sync.
Use a separate Python 3.11 venv outside the repository. `requirements-model.txt`
lists a CUDA wheel index and OpenMMLab find-links that only serve Linux builds,
so the recipe strips them, and builds `mmcv` from source (several minutes; the
compiler flag lets current Apple clang accept torch 2.0.1's headers):

```bash
uv venv --python 3.11 ~/.venvs/dubbing-models
cd services/api
PY=~/.venvs/dubbing-models/bin/python
uv pip install --python $PY -r requirements.lock
grep -vE '^(--extra-index-url|--find-links|mmengine==|mmcv==|mmdet==|mmpose==)' \
  requirements-model.txt > /tmp/req-model-local.txt
uv pip install --python $PY -r /tmp/req-model-local.txt
uv pip install --python $PY --no-deps -r requirements-model-git.txt
# Lip sync only: OpenMMLab, built without isolation against the torch above
uv pip install --python $PY pip
CFLAGS=-Wno-invalid-specialization CXXFLAGS=-Wno-invalid-specialization MMCV_WITH_OPS=1 \
  uv pip install --python $PY --no-build-isolation -c /tmp/req-model-local.txt \
  $(grep -E '^(mmengine|mmcv|mmdet|mmpose)==' requirements-model.txt)
$PY scripts/setup_models.py --translator m2m100-1.2b
TRANSLATOR=m2m100-1.2b ~/.venvs/dubbing-models/bin/uvicorn main:app --port 8000
# second terminal, repo root
pnpm dev:web
```

Then dub a 10 to 30 s clip into Spanish and French. To skip lip sync (no
OpenMMLab build), leave out the two "Lip sync only" commands, add
`--skip-lipsync` to `setup_models.py` and turn lip sync off on the New job form.
On Linux or WSL2 without a GPU the same recipe works, but lip sync falls back to
audio-only dubs unless `LIPSYNC_ALLOW_CPU=1`.

### Supported local environments

macOS, Linux and WSL2 (native Windows is not supported: the dev scripts use
POSIX shell syntax). See [docs/verification.md](docs/verification.md#local-environments).

## Models and licenses

Every revision is a full commit SHA resolved when the sample was built and
hard-coded in [`services/api/app/config/models.py`](services/api/app/config/models.py);
nothing loads from a moving branch. `tests/test_model_registry.py` asserts every
pin, the license allow-list (`mit`, `apache-2.0`, `bsd-3-clause`, plus
`cc-by-4.0` for text-frontend entries only) and the source hosts. Model loading
refuses any `HF_ENDPOINT` other than `https://huggingface.co`. None of the
models is gated, so `HF_TOKEN` is optional.

| Stage | Id | Role | Source | Pin | License |
|---|---|---|---|---|---|
| transcribe | `whisper-large-v3-turbo` | model | [huggingface.co/openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) | `41f01f3fe87f28c78e2fbf8b568835947dd65ed9` | mit |
| translate | `madlad400-3b-mt` | model | [huggingface.co/google/madlad400-3b-mt](https://huggingface.co/google/madlad400-3b-mt) | `fa184c675da0b5c9e1c8694fccd4e12e2d422094` | apache-2.0 |
| translate | `m2m100-1.2b` | model | [huggingface.co/facebook/m2m100_1.2B](https://huggingface.co/facebook/m2m100_1.2B) | `7b36184180524c1a1bbfa37f120a608046250b98` | mit |
| voice | `melotts-en` | model | [huggingface.co/myshell-ai/MeloTTS-English](https://huggingface.co/myshell-ai/MeloTTS-English) | `bb4fb7346d566d277ba8c8c7dbfdf6786139b8ef` | mit |
| voice | `melotts-es` | model | [huggingface.co/myshell-ai/MeloTTS-Spanish](https://huggingface.co/myshell-ai/MeloTTS-Spanish) | `dbb5496df39d11a66c1d5f5a9ca357c3c9fb95fb` | mit |
| voice | `melotts-fr` | model | [huggingface.co/myshell-ai/MeloTTS-French](https://huggingface.co/myshell-ai/MeloTTS-French) | `1e9bf590262392d8bffb679b0a3b0c16b0f9fdaf` | mit |
| voice | `melotts-zh` | model | [huggingface.co/myshell-ai/MeloTTS-Chinese](https://huggingface.co/myshell-ai/MeloTTS-Chinese) | `af5d207a364ea4208c6f589c89f57f88414bdd16` | mit |
| voice | `melotts-ja` | model | [huggingface.co/myshell-ai/MeloTTS-Japanese](https://huggingface.co/myshell-ai/MeloTTS-Japanese) | `367f8795464b531b4e97c1515bddfc1243e60891` | mit |
| voice | `melotts-ko` | model | [huggingface.co/myshell-ai/MeloTTS-Korean](https://huggingface.co/myshell-ai/MeloTTS-Korean) | `0207e5adfc90129a51b6b03d89be6d84360ed323` | mit |
| voice | `melotts-code` | code | [github.com/myshell-ai/MeloTTS](https://github.com/myshell-ai/MeloTTS) | `209145371cff8fc3bd60d7be902ea69cbdb7965a` | mit |
| voice | `openvoice-v2` | model | [huggingface.co/myshell-ai/OpenVoiceV2](https://huggingface.co/myshell-ai/OpenVoiceV2) | `f36e7edfe1684461a8343844af60babc2efbb727` | mit |
| voice | `openvoice-code` | code | [github.com/myshell-ai/OpenVoice](https://github.com/myshell-ai/OpenVoice) | `74a1d147b17a8c3092dd5430504bd83ef6c7eb23` | mit |
| voice | `bert-en` | text-frontend | [huggingface.co/google-bert/bert-base-uncased](https://huggingface.co/google-bert/bert-base-uncased) | `86b5e0934494bd15c9632b12f734a8a67f723594` | apache-2.0 |
| voice | `bert-es` | text-frontend | [huggingface.co/dccuchile/bert-base-spanish-wwm-uncased](https://huggingface.co/dccuchile/bert-base-spanish-wwm-uncased) | `d1c9c4565c9d6731e57ed7f027b802697bad861e` | cc-by-4.0 |
| voice | `bert-fr` | text-frontend | [huggingface.co/dbmdz/bert-base-french-europeana-cased](https://huggingface.co/dbmdz/bert-base-french-europeana-cased) | `b895c3cf291f7bf4c15639078a6bee0b3e272c5b` | mit |
| voice | `bert-zh` | text-frontend | [huggingface.co/hfl/chinese-roberta-wwm-ext-large](https://huggingface.co/hfl/chinese-roberta-wwm-ext-large) | `a25cc9e05974bd9687e528edd516f2cfdb3f5db9` | apache-2.0 |
| voice | `bert-multilingual` | text-frontend | [huggingface.co/google-bert/bert-base-multilingual-uncased](https://huggingface.co/google-bert/bert-base-multilingual-uncased) | `7cbf9a625e29989f6b9c6c2fa68234c304f7e38f` | apache-2.0 |
| voice | `bert-ja` | text-frontend | [huggingface.co/tohoku-nlp/bert-base-japanese-v3](https://huggingface.co/tohoku-nlp/bert-base-japanese-v3) | `65243d6e5629b969c77309f217bd7b1a79d43c7e` | apache-2.0 |
| voice | `bert-ko` | text-frontend | [huggingface.co/kykim/bert-kor-base](https://huggingface.co/kykim/bert-kor-base) | `1779cc0982ada0216dd6de0dd4e86fb78201926d` | apache-2.0 |
| lipsync | `musetalk-1.5` | model | [huggingface.co/TMElyralab/MuseTalk](https://huggingface.co/TMElyralab/MuseTalk) | `c9ac4cdcedcae22c186fbbf67261961e246c4760` | mit |
| lipsync | `musetalk-code` | code | [github.com/TMElyralab/MuseTalk](https://github.com/TMElyralab/MuseTalk) | `2536eaf06b85f775d8e04b7fd81bf6699155a58d` | mit |
| lipsync | `sd-vae-ft-mse` | model | [huggingface.co/stabilityai/sd-vae-ft-mse](https://huggingface.co/stabilityai/sd-vae-ft-mse) | `31f26fdeee1355a5c34592e401dd41e45d25a493` | mit |
| lipsync | `whisper-tiny` | model | [huggingface.co/openai/whisper-tiny](https://huggingface.co/openai/whisper-tiny) | `169d4a4341b33bc18d8881c4b69c2e104e1cc0af` | apache-2.0 |
| lipsync | `dwpose` | model | [huggingface.co/yzd-v/DWPose](https://huggingface.co/yzd-v/DWPose) | `1a7144101628d69ee7a3768d1ee3a094070dc388` | apache-2.0 |
| lipsync | `s3fd` | code | [github.com/1adrianb/face-alignment](https://github.com/1adrianb/face-alignment) | `c94dd024b1f5410ef160ff82a8423141e2bbb6b4` | bsd-3-clause |
| lipsync | `mediapipe-face-landmarker` | asset | [storage.googleapis.com/mediapipe-models/…/face_landmarker.task](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) | sha256 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff` | apache-2.0 |

**The repository license does not cover model weights.** The MIT license of
this repository applies to its code only. Each model keeps its own license
(table above); check them against your use before you ship anything.

**Text frontends.** MeloTTS loads a BERT model per language for prosody and
imports every language module when it loads, so all of these tokenizers are
fetched (by `setup_models.py`, at their pins) whatever the target language.
MeloTTS cannot pass a revision, so the cache's `refs/main` is pointed at the
pinned commit and MeloTTS runs with the Hub forced offline.

- **Spanish, BETO (`dccuchile/bert-base-spanish-wwm-uncased`), CC-BY-4.0.** The
  Hub card declares no license; the license comes from
  [github.com/dccuchile/beto](https://github.com/dccuchile/beto). CC-BY-4.0
  permits commercial use with attribution. Its authors add this disclaimer,
  quoted verbatim:

  > The license CC BY 4.0 best describes our intentions for our work. However we are not sure that all the datasets used to train BETO have licenses compatible with CC BY 4.0 (specially for commercial use). Please use at your own discretion and verify that the licenses of the original text resources match your needs.

- **Korean, `kykim/bert-kor-base`.** The Hub card declares no license; it is
  recorded as Apache-2.0 from its upstream repository
  [github.com/kiyoungkim1/LMkor](https://github.com/kiyoungkim1/LMkor).

**Face parser used: MediaPipe Face Landmarker (Apache-2.0).** MuseTalk's default
blending downloads face-parsing weights (`79999_iter.pth`) that declare no
license and were trained on a dataset for non-commercial use, so this sample
never downloads or loads them. The lower-face blending mask is the convex hull
of MediaPipe's jaw and mouth landmarks, feathered with a Gaussian blur
(`services/api/app/repo/face_mask_mediapipe.py`). `face_landmarker.task` is
pinned by SHA-256.

**MuseTalk code.** MuseTalk is not a pip package: `setup_models.py` clones it at
the pinned commit into `services/api/.vendor/MuseTalk/` (gitignored). Its
`download_weights.sh` is never run (it points at a third-party mirror); every
weight comes from huggingface.co at its pinned revision. MuseTalk's bundled test
videos and demo assets are never used, copied or referenced.

**ffmpeg.** The API uses the static ffmpeg build shipped by `imageio-ffmpeg`
(it includes GPL components such as libx264). Running it is fine; if you
redistribute that binary, its GPL/LGPL terms apply to it. The repository's MIT
license does not cover ffmpeg.

### Models considered and excluded

| Model | Why excluded |
|---|---|
| NLLB-200 | CC-BY-NC-4.0 (non-commercial) |
| XTTS-v2 | Coqui Public Model License (non-commercial) |
| Wav2Lip | research and personal use only |
| LatentSync | its face detector pulls InsightFace models licensed for non-commercial research |
| MuseTalk face parser (`79999_iter.pth`) | no declared license; trained on a non-commercial dataset |

## Consent and labelling

- A voice is cloned only from a reference sample stored with a consent record
  (`dubbing/consent/<speaker-id>/consent.json`): the exact statement agreed to,
  who signed it and when, and the reference's SHA-256.
- The consent gate runs before a job is queued and again at the start of the
  voice stage, before any voice model loads: missing, revoked or mismatched
  records answer `409 consent_required | consent_revoked | consent_mismatch`
  and the job records `status=refused`.
- The tone color comes only from that consented reference; no code path
  extracts a voice from the source video.
- Revoking deletes the reference sample and blocks future cloning. Variants
  already made keep the consent checksum they were made under.
- Every variant is labelled AI-dubbed three ways: B2 object metadata
  (`ai-dubbed: true`, `ai-label: AI-dubbed`), MP4 container tags
  (`comment=AI-dubbed`, `ai_dubbed=true`, `ai_label=AI-dubbed`) and the
  manifest (`ai_dubbed: true`). Every audio output carries `ai-generated: true`.

## Core Features

<!-- gen:begin readme-core-features -->
- [Dubbing Jobs](docs/features/dubbing-jobs.md) — transcribe, translate, voice and lip-sync a source video per language
- [Consented Speakers](docs/features/speakers-consent.md) — reference sample plus written consent record, checked before any voice is cloned
- [Job Manifest](docs/features/manifest.md) — per-video record of every stage output, checksum, model revision, license and consent
- [Translation Edit and Re-render](docs/features/translation-edit-rerender.md) — fix a translated segment and re-render only that language
- [Variants and Review Links](docs/features/variants-review.md) — browse AI-dubbed variants and issue presigned review links
- [Bucket Explorer](docs/features/file-browser.md) — browse, preview and download every object in the bucket
- [Metadata Extraction](docs/features/metadata-extraction.md) — image dimensions, EXIF, PDF info, checksums in the explorer
- [Settings](docs/features/settings.md) — theme, default languages, translator and review link lifetime
<!-- gen:end readme-core-features -->

## GPU validation

To be filled from a GPU run on the reference hardware (a single NVIDIA A40 48 GB) with
`pnpm gpu:preflight` and the live test ([infra/gpu-vm/README.md](infra/gpu-vm/README.md)).

**Per-stage time and peak VRAM** (10 to 20 s clip, `es`)

| Stage | Peak VRAM (GiB) | Seconds |
|---|---|---|
| Transcribe (Whisper large-v3-turbo) | | |
| Translate (MADLAD-400 3B) | | |
| Voice (MeloTTS + OpenVoice V2) | | |
| Lip sync (MuseTalk 1.5) | | |

**Output sizes per language**

| Language | translation.json | audio.wav | variant .mp4 |
|---|---|---|---|
| es | | | |
| fr | | | |

**Total stored per source video**

| Source | Stage outputs | Variants | Manifest | Total |
|---|---|---|---|---|
| | | | | |

## Human checks

Automated tests cannot judge these; record them after each GPU run.

| Check | es | fr | Notes |
|---|---|---|---|
| Listening: the voice sounds like the consented speaker | | | |
| Transcript accuracy | | | |
| Translation quality | | | |
| Timing: speech fits its segment, no clipped words | | | |
| Lip sync: mouth matches the dubbed speech, no blend seams | | | |

## Tech Stack

- TypeScript, Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query
- Python 3.12+ (API, tests, CI), FastAPI, boto3, Pydantic v2, imageio-ffmpeg
- Model stack (Python 3.11 on the GPU host): PyTorch 2.0.1, Transformers,
  MeloTTS, OpenVoice V2, MuseTalk 1.5, MMPose (DWPose), MediaPipe
- Backblaze B2 (S3-compatible API): one boto3 client with the
  `b2ai-video-dubbing-language-variants` user agent, endpoint derived from `B2_REGION`
- pnpm workspaces (monorepo)

## Commands

<!-- gen:begin readme-commands -->
| Command | What it does |
| --- | --- |
| `pnpm run setup` | One-time cold start: copy `.env.example` → `.env` (only if missing), install workspace deps, create the backend venv, install locked API deps |
| `pnpm dev` | Start frontend + backend (runs the `pnpm run doctor` preflight first) |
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
| [docs/frontend-conventions.md](docs/frontend-conventions.md) | Frontend conventions, screens, data fetching |
| [docs/SECURITY.md](docs/SECURITY.md) | Security principles |
| [docs/RELIABILITY.md](docs/RELIABILITY.md) | Reliability expectations |
| [docs/api/openapi.json](docs/api/openapi.json) | The checked-in API contract the client seam is generated from |
| [docs/exec-plans/](docs/exec-plans/) | Execution plans, tech debt, and the sample manifest |
<!-- gen:end readme-doc-map -->

## FAQ

**Can I use it in production?**
It is a sample Backblaze maintains to show B2 in an AI dubbing workflow.
Production use requires your own validation: there is no authentication, the
API is meant to run on a private host, and the model licenses (above) are yours
to check against your use.

**Does it need a GPU?**
A CUDA GPU or an Apple-silicon Mac. Every stage, lip sync included, runs on
CUDA or Apple MPS (an M-series Mac
dubs a 10 s clip with lip sync in about 6 minutes). On CPU only, variants are
audio-only dubs unless you set `LIPSYNC_ALLOW_CPU=1`.

**Can it dub several speakers in one video?**
No. One speaker per video; diarization is out of scope.

**Why not a hosted voice or dubbing API?**
This sample shows open models on your own GPU. For hosted providers, see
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
weights are not covered (see [Models and licenses](#models-and-licenses)).

## Related projects

- [B2 voice AI reference architectures](https://github.com/backblaze-b2-samples/b2-voice-ai-reference-architectures): this sample implements `architectures/batch-voice-generation-and-dubbing` with open models.
- [Genblaze](https://github.com/backblaze-labs/genblaze): the route for hosted voice, video and image providers with B2 storage.
- Built from the [vibe-coding-starter-kit](https://github.com/backblaze-b2-samples/vibe-coding-starter-kit) template.
