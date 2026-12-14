# Initial scaffold plan: ai-video-dubbing-voice-clone-lip-sync

Starter kit: `backblaze-b2-samples/vibe-coding-starter-kit` at commit `7a6a44bd7016998082d7b67551d8248da8da76ed`.
Published repository: `backblaze-b2-samples/ai-video-dubbing-voice-clone-lip-sync`.

## 1. Purpose

**Problem:** Dubbing a video into several languages produces a full render per language plus transcripts, translations and synthetic audio, and fixing one translation should not mean redoing every language.
**For:** Localization and media engineers who dub their own video libraries with open models on a single GPU and must keep every intermediate traceable.
**What it does:**
- Transcribes speech to timed text with Whisper large-v3-turbo and translates it per target language
- Speaks each translation in the speaker's cloned voice, only after a stored consent record is verified
- Lip-syncs the dubbed audio onto the source video with MuseTalk 1.5 and labels every render as AI-dubbed
- Resumes an interrupted job from its last finished stage and re-renders one language after a translation edit
- Records every stage output, checksum, model revision, license and consent record in a per-video manifest

**Where B2 fits:** B2 keeps the source, every stage output and each language variant under one job prefix, so a single language can be fixed and re-rendered later and reviewers get presigned links instead of a public bucket.

Out of scope: real-time dubbing, multi-speaker diarization (one speaker per video), hosted dubbing or voice APIs, model fine-tuning, user accounts, publishing to video platforms, and any model whose license restricts commercial use. NLLB-200 (CC-BY-NC-4.0), XTTS-v2 (non-commercial model license), Wav2Lip (research and personal use only) and LatentSync (its face detector pulls InsightFace models licensed for non-commercial research) are excluded and not offered as options; the README lists them under "Models considered and excluded".

### Models (pinned, huggingface.co only)

Every revision below is a full 40-hex commit SHA. The builder resolves each one at build time with `huggingface_hub.HfApi().model_info(repo).sha` (and `git ls-remote` for the two code repositories), hard-codes it in the registry, and never leaves a branch name such as `main`. A unit test asserts every entry has a 40-hex revision, a license from the allow-list (`mit`, `apache-2.0`, `bsd-3-clause`) and a `huggingface.co` or `github.com` source.

| Stage | id | Source | License | Notes |
|---|---|---|---|---|
| Transcribe | `whisper-large-v3-turbo` | `openai/whisper-large-v3-turbo` (Transformers) | MIT | segment-level timestamps, language auto-detect or `source_lang` |
| Translate (default) | `madlad400-3b-mt` | `google/madlad400-3b-mt` (Transformers T5) | Apache-2.0 | target prefix `<2xx>`; bf16 on CUDA |
| Translate (light) | `m2m100-1.2b` | `facebook/m2m100_1.2B` | MIT | selected with `TRANSLATOR=m2m100-1.2b` for smaller GPUs |
| Voice (base TTS) | `melotts-<lang>` | `myshell-ai/MeloTTS-English`, `-Spanish`, `-French`, `-Chinese`, `-Japanese`, `-Korean` | MIT | MeloTTS code installed from `github.com/myshell-ai/MeloTTS` at a pinned commit |
| Voice (tone color) | `openvoice-v2` | `myshell-ai/OpenVoiceV2` (converter checkpoint + base speaker embeddings) | MIT | OpenVoice code installed from `github.com/myshell-ai/OpenVoice` at a pinned commit |
| Lip sync (UNet) | `musetalk-1.5` | `TMElyralab/MuseTalk` (`musetalkV15/unet.pth`, `musetalkV15/musetalk.json`) | MIT (code), weights released for any purpose including commercial use | |
| Lip sync (VAE) | `sd-vae-ft-mse` | `stabilityai/sd-vae-ft-mse` | MIT | |
| Lip sync (audio features) | `whisper-tiny` | `openai/whisper-tiny` | MIT | MuseTalk's audio encoder |
| Lip sync (pose) | `dwpose` | `yzd-v/DWPose` | Apache-2.0 | face landmarks for crop alignment |
| Lip sync (face detect) | `s3fd` | `face-alignment` package (S3FD weights it fetches) | BSD-3-Clause | |
| Lip sync (blend mask) | `mediapipe-face-landmarker` | `face_landmarker.task` from the MediaPipe model card, pinned by SHA-256 | Apache-2.0 | replaces MuseTalk's face parser, see below |

- **Target languages** are the intersection of what the translator and MeloTTS support: `en`, `es`, `fr`, `zh`, `ja`, `ko`. The source language is any language Whisper detects. Demo: English source, `es` and `fr` targets.
- **Face parser decision.** MuseTalk's default blending downloads face-parsing weights (`79999_iter.pth`) that declare no license and were trained on a dataset for non-commercial use. No commercial-use license is confirmed, so the sample does not download or load them. The lower-face blending mask is built from MediaPipe Face Landmarker landmarks (Apache-2.0) instead: a convex hull of the jaw and mouth landmarks, feathered with a Gaussian blur. The README records the face parser used and its license.
- **MuseTalk code.** MuseTalk is not a pip package. `services/api/scripts/setup_models.py` clones `github.com/TMElyralab/MuseTalk` at the pinned commit into `services/api/.vendor/MuseTalk/` (gitignored), and `app/repo/lipsync_musetalk.py` imports its inference modules from there. The repository's `download_weights.sh` is never run (it points at a third-party mirror); `setup_models.py` downloads every weight with `huggingface_hub.hf_hub_download(repo, filename, revision=<sha>)`. MuseTalk's bundled test videos and demo assets are never used, copied or referenced.
- **Mirror guard.** If `HF_ENDPOINT` is set and is not `https://huggingface.co`, model loading refuses with a clear error. None of the models is gated, so `HF_TOKEN` is optional.
- **Not run by Whisper-from-source.** The voice reference comes only from the consented reference sample under `dubbing/consent/<speaker-id>/`. The voice stage has no code path that extracts a tone color from the source video's audio; a unit test asserts the tone color extractor is called with the consent reference key only.

### 24 GB GPU confirmation (voice and lip sync on one GPU)

Stages load one model family at a time and release it (`del`, `gc.collect()`, `torch.cuda.empty_cache()`) before the next stage, so peak memory is the largest single stage, not the sum. `services/api/scripts/gpu_preflight.py` runs the voice and lip-sync stages on a short clip (the self-test clip, 10 to 20 s) on the GPU host, records `torch.cuda.max_memory_allocated()` per stage, and exits non-zero if any stage peaks above 24 GiB. Its output table (stage, peak GiB, seconds) goes into the README "GPU validation" section. Reference hardware: a single NVIDIA A40 48 GB on a GPU cloud of your choice.

### Third-party licenses

Each model, weights file and GPL-family dependency the sample loads or installs, with its
license as declared upstream and the action for `THIRD_PARTY_NOTICES.md` (`disclose`, or
`warn` when upstream adds a caveat about commercial use).

- license: Whisper large-v3-turbo | MIT | https://huggingface.co/openai/whisper-large-v3-turbo | disclose
- license: MADLAD-400 3B | Apache-2.0 | https://huggingface.co/google/madlad400-3b-mt | disclose
- license: M2M100 1.2B | MIT | https://huggingface.co/facebook/m2m100_1.2B | disclose
- license: MeloTTS weights | MIT | https://huggingface.co/myshell-ai/MeloTTS-English | disclose
- license: MeloTTS code | MIT | https://github.com/myshell-ai/MeloTTS | disclose
- license: OpenVoice V2 | MIT | https://huggingface.co/myshell-ai/OpenVoiceV2 | disclose
- license: OpenVoice code | MIT | https://github.com/myshell-ai/OpenVoice | disclose
- license: BERT base uncased | Apache-2.0 | https://huggingface.co/google-bert/bert-base-uncased | disclose
- license: BETO | CC-BY-4.0 | https://github.com/dccuchile/beto | warn
- license: BERT base French Europeana cased | MIT | https://huggingface.co/dbmdz/bert-base-french-europeana-cased | disclose
- license: Chinese RoBERTa wwm ext large | Apache-2.0 | https://huggingface.co/hfl/chinese-roberta-wwm-ext-large | disclose
- license: BERT base multilingual uncased | Apache-2.0 | https://huggingface.co/google-bert/bert-base-multilingual-uncased | disclose
- license: BERT base Japanese v3 | Apache-2.0 | https://huggingface.co/tohoku-nlp/bert-base-japanese-v3 | disclose
- license: BERT Korean base | Apache-2.0 | https://github.com/kiyoungkim1/LMkor | disclose
- license: TBDub V1.1 Student | Apache-2.0 | https://huggingface.co/TaoLiveAIGC/TBDub | disclose
- license: TBDub code | Apache-2.0 | https://github.com/TaoLiveAIGC/TBDub | disclose
- license: Wan2.2 VAE | Apache-2.0 | https://huggingface.co/KlingTeam/X-Dub | disclose
- license: HuBERT large | Apache-2.0 | https://huggingface.co/facebook/hubert-large-ll60k | disclose
- license: MuseTalk 1.5 weights | MIT | https://huggingface.co/TMElyralab/MuseTalk | warn
- license: MuseTalk code | MIT | https://github.com/TMElyralab/MuseTalk | disclose
- license: sd-vae-ft-mse | MIT | https://huggingface.co/stabilityai/sd-vae-ft-mse | disclose
- license: Whisper tiny | Apache-2.0 | https://huggingface.co/openai/whisper-tiny | disclose
- license: DWPose | Apache-2.0 | https://huggingface.co/yzd-v/DWPose | disclose
- license: S3FD (face-alignment) | BSD-3-Clause | https://github.com/1adrianb/face-alignment | disclose
- license: MediaPipe Face Landmarker | Apache-2.0 | https://huggingface.co/litert-community/MediaPipe-FaceLandmarker | disclose
- license: ffmpeg (imageio-ffmpeg binary) | GPL | https://ffmpeg.org/legal.html | disclose
- license: pykakasi | GPL-3.0-or-later | https://codeberg.org/miurahr/pykakasi | disclose
- license: Unidecode | GPL-2.0-or-later | https://pypi.org/project/Unidecode/ | disclose
- license: Distance | GPL-3.0-or-later | https://github.com/doukremt/distance | disclose
- license: num2words | LGPL-2.1 | https://github.com/savoirfairelinux/num2words | disclose
- license: soxr | LGPL-2.1-or-later | https://github.com/dofuuz/python-soxr | disclose

## 2. Architecture delta from vibe-coding-starter-kit

| keep (as-is) | trim (remove) | add (new) |
|---|---|---|
| Layered FastAPI (`types/ config/ repo/ service/ runtime/`), structured logging, `/health`, `/metrics`, rate limit, CORS-last ordering | Generic `/upload` page, `components/upload/upload-form.tsx`, `upload-queue-context.tsx`, `upload-status.ts` and its test, `e2e/upload.spec.ts` (sources and reference samples enter B2 only through the dubbing flows, so every stored file has a known role) | `app/config/models.py`: typed model registry (section 1 table), allow-listed licenses, language matrix |
| **Bucket explorer** (`/files`, `file-browser.tsx`, preview, metadata panel, every `/files*` and `/files-by-key*` route) | `runtime/upload.py` routes `/upload/presign` and `/upload/verify` (replaced by the source and speaker upload routes below) | `app/repo/device.py`: device autodetect CUDA, then MPS, then CPU; `DUBBING_DEVICE` override |
| `repo/b2_upload.py` presigned PUT + verify machinery, `components/upload/dropzone.tsx` and `upload-progress.tsx` (reused by the new source and speaker forms) | Dashboard: `components/dashboard/*`, `docs/features/dashboard.md`; `/` becomes the Jobs library | `app/repo/asr_whisper.py`, `translate_madlad.py`, `translate_m2m100.py`, `voice_openvoice.py`, `lipsync_musetalk.py`, `face_mask_mediapipe.py`: lazy heavy imports, one loaded model at a time |
| Metadata extraction for the explorer metadata panel | Deploy configs that cannot host a torch GPU worker: root `vercel.json`, `services/api/vercel.json`, `services/api/index.py`, `test_vercel_entrypoint.py`, `railway.json`, `services/api/railway.json`, `infra/vercel/`, `infra/railway/` | `app/repo/media_ffmpeg.py`: probe, audio extract (16 kHz mono), per-segment time-fit (`atempo` within 0.8 to 1.25, then pad or trim), track assembly to source duration, mux, AI-dubbed container tags (`comment=AI-dubbed`, `ai_dubbed=true`, `ai_label=AI-dubbed`, `source_video_id`, `language`); `read_container_tags()` |
| Settings page + `settings-form.tsx` exemplar (fields rewritten, see below) | Starter kit screenshots in `docs/images/` | `app/repo/dubbing_store.py`: key layout, put with `sha256` metadata, get, head, list, delete under a prefix, presigned GET |
| `/design` page, theme, command palette, sidebar, health banner | | `app/repo/manifest_store.py`: read and write `dubbing/manifests/<video-id>.json` (read-modify-write under a per-video `threading.Lock`; the single API process is the single writer, documented in RELIABILITY) |
| OpenAPI export, `pnpm gen:api`, `pnpm gen:docs`, doctor, setup, CI workflow | | `app/service/consent.py` (create, verify, revoke speaker consent), `service/sources.py`, `service/pipeline.py` (stage runner, resume, per-language re-render), `service/jobs.py` (in-process FIFO, one worker thread, one GPU job at a time), `service/review.py` (presigned links) |
| `live_tests/test_b2_connectivity.py` | | `app/runtime/speakers.py`, `runtime/sources.py`, `runtime/jobs.py`, `runtime/models.py` |
| | | `services/api/scripts/dub.py` CLI over the service layer (`speaker-add`, `upload`, `run`, `resume`, `rerender`, `status`, `links`) so the GPU run needs no UI |
| | | `services/api/scripts/setup_models.py` (section 1), `scripts/gpu_preflight.py` |
| | | `live_tests/test_dubbing_e2e.py` (section 4) |
| | | Web: Jobs library `/`, New job `/jobs/new`, Job detail `/job?id=`, Speakers `/speakers` (consent records), Variants explorer `/variants` |
| | | `infra/gpu-vm/README.md`: NVIDIA A40 48 GB runbook (driver check, `uv` venv, `apt install ffmpeg`, `setup_models.py`, `HF_HOME` on local disk, SSH tunnel to the web UI) |

Notes:
- **Bucket explorer tension.** Deleting a managed object from the explorer (anything under `dubbing/`) would leave a manifest pointing at a missing output or a job without its consent record. The explorer stays; `DELETE /files/{key}` and `DELETE /files-by-key` return `409` for keys under `dubbing/` with a message pointing to the Jobs or Speakers page. Browse, preview and download are unchanged.
- **Sample asset explorer.** `/variants` is scoped to `dubbing/variants/`: a grid of language variants grouped by video, each with an inline player, its AI-dubbed label, size and a presigned review link. The Jobs library is scoped to `dubbing/manifests/`.
- **Dependencies.** `requirements.txt` stays light (FastAPI, boto3, Pydantic, Pillow, pypdf, `imageio-ffmpeg` for an ffmpeg binary). `requirements-model.txt` adds `torch`, `torchaudio`, `transformers`, `accelerate`, `sentencepiece`, `huggingface_hub`, `diffusers` (MuseTalk's VAE), `face-alignment`, `mediapipe`, `opencv-python-headless`, `librosa`, `soundfile`, and MeloTTS and OpenVoice from git at pinned commits. DWPose inference needs `mmpose`/`mmcv`/`mmdet` as MuseTalk does; the builder pins the versions MuseTalk documents and the runbook lists the CUDA wheel index. Unit tests and CI never import torch; every `repo/*` model adapter imports lazily. `test_dependency_lock.py` covers both files.
- **Deployment.** `deployment_targets` is empty: the API needs a GPU host. Local development runs `pnpm dev`; the GPU run is documented in `infra/gpu-vm/README.md`.

## 3. B2 surface

S3-compatible API only, no b2-native calls. One `boto3` client in `repo/b2_client.py` with `Config(user_agent_extra="b2ai-video-dubbing-language-variants", signature_version="s3v4")`, endpoint `https://s3.<B2_REGION>.backblazeb2.com` derived from `B2_REGION`. `.env.example` has `B2_APPLICATION_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME`, `B2_REGION`, and `# B2_PUBLIC_URL_BASE=` as a commented line.

| Operation | Why |
|---|---|
| presigned PUT | the browser uploads the source video and the reference sample straight to B2 |
| `head_object` | verify an upload (size, content type), check that a stage output exists with the recorded checksum before skipping it on resume, `/health` probe |
| `put_object` | write each stage output, the consent record, the variant render and the manifest, each with `sha256` metadata |
| `get_object` | read the source, reference sample, consent record, timed text, translations and audio for the next stage |
| `list_objects_v2` | list jobs (`dubbing/manifests/`), speakers (`dubbing/consent/`), variants (`dubbing/variants/`), and back the full-bucket explorer |
| `delete_object` | delete a job's objects, revoke a speaker's reference sample, drop a stale variant before a re-render |
| presigned GET | per-variant review links and explorer downloads, without a public bucket |

Key layout (`b2_key_prefix`: `dubbing/`):
- `dubbing/sources/<video-id>/source.<ext>`
- `dubbing/consent/<speaker-id>/reference.<wav|mp3|m4a>` and `dubbing/consent/<speaker-id>/consent.json`
- `dubbing/jobs/<video-id>/source-audio.wav`, `dubbing/jobs/<video-id>/speech-text.json`
- `dubbing/jobs/<video-id>/<lang>/translation.json`, `dubbing/jobs/<video-id>/<lang>/audio.wav`
- `dubbing/variants/<video-id>/<lang>.mp4`
- `dubbing/manifests/<video-id>.json`

`video-id` and `speaker-id` match `^[a-z0-9][a-z0-9-]{0,62}$`; `lang` is one of the supported codes.

Object metadata on every variant: `ai-dubbed: true`, `ai-label: AI-dubbed`, `sha256`, `video-id`, `language`, `speaker-id`, `consent-sha256`. Every audio output carries `ai-generated: true` and `sha256`.

**Consent record** (`consent.json`, schema `ConsentRecord`): `speaker_id`, `display_name`, `consent_statement` (the exact text agreed to), `scope` (fixed: voice cloning for AI dubbing of videos processed by this app), `signed_by`, `signed_at`, `reference_key`, `reference_sha256`, `created_at`, `revoked_at` (null until revoked). The checkbox "I am the speaker, or I have the speaker's written consent" must be checked; the API rejects a record with an empty statement or signer.

**Consent gate.** `service/consent.verify(speaker_id)` runs before the job is queued and again at the start of the voice stage: the consent record exists, is not revoked, and the reference sample's SHA-256 matches `reference_sha256`. A failure returns `409 consent_required` (or `consent_revoked`, `consent_mismatch`) before any model is loaded, and the job records `status=refused`.

### API endpoints (recorded once)

Kept unchanged: `GET /health`, `GET /metrics`, `GET /files`, `GET /files/stats`, `GET /files/stats/activity`, `GET /files-by-key/download`, `GET /files-by-key/preview`, `GET /files-by-key/metadata`, `GET /files-by-key/detail`, `GET /files/{key}/download`, `GET /files/{key}/preview`, `GET /files/{key}`. Changed: `DELETE /files/{key}` and `DELETE /files-by-key` (409 under `dubbing/`). Removed: `POST /upload/presign`, `POST /upload/verify`.

| Path | Method | Request model | Response model |
|---|---|---|---|
| `/models` | GET | none | `ModelCatalog` (stages: `list[ModelInfo]` with id, stage, source, revision, license, loaded; `languages`: supported target codes; `translator`; `device`; `lipsync_available`) |
| `/speakers` | GET | none | `list[SpeakerSummary]` (speaker_id, display_name, signed_at, revoked, reference_key) |
| `/speakers/reference-upload` | POST | `ReferenceUploadRequest` (speaker_id, filename, content_type, size_bytes) | `PresignUploadResponse` (url, key, headers, expires_in) |
| `/speakers` | POST | `CreateSpeakerRequest` (speaker_id, display_name, reference_key, consent_statement, signed_by, signed_at, confirm_consent: true) | `ConsentRecord` (201) |
| `/speakers/{speaker_id}` | GET | none | `ConsentRecord` |
| `/speakers/{speaker_id}/revoke` | POST | none | `ConsentRecord` (revoked_at set; reference sample deleted; existing variants keep their record of the consent that was valid when they were made) |
| `/sources/upload` | POST | `SourceUploadRequest` (video_id, filename, content_type, size_bytes) | `PresignUploadResponse` |
| `/jobs` | POST | `CreateJobRequest` (video_id, source_key, speaker_id, target_languages: `list[str]` 1..6, source_lang?: str, translator?: `madlad400-3b-mt` or `m2m100-1.2b`, lip_sync: bool) | `JobView` (202) |
| `/jobs` | GET | query: status? | `list[JobSummary]` (video_id, speaker_id, languages, status, stages_done, stages_total, updated_at) |
| `/jobs/{video_id}` | GET | none | `JobView` (manifest + live status: current stage, progress, error) |
| `/jobs/{video_id}/run` | POST | none | `JobView` (202; resumes from the last finished stage, refused by the consent gate) |
| `/jobs/{video_id}/languages/{lang}/translation` | PUT | `TranslationEdit` (segments: `list[{index, text}]`) | `JobView` (translation saved; that language's audio and variant marked stale) |
| `/jobs/{video_id}/languages/{lang}/rerender` | POST | none | `JobView` (202; re-runs voice and lip sync for that language only) |
| `/jobs/{video_id}/review-links` | POST | `ReviewLinkRequest` (expires_in_seconds) | `list[ReviewLink]` (language, url, expires_at, key, ai_label) |
| `/jobs/{video_id}` | DELETE | none | `DeleteJobResponse` (video_id, deleted_keys; consent records untouched) |

**Manifest** (`DubbingManifest`, primary entity, `dubbing/manifests/<video-id>.json`): `schema_version`, `video_id`, `source` {key, sha256, duration_s, fps, size_bytes}, `speaker_id`, `consent` {key, sha256, reference_key, reference_sha256, signed_at}, `source_lang`, `target_languages`, `translator`, `lip_sync`, `status` (`queued|running|succeeded|failed|refused|partial`), `stages`: list of `StageRecord` {stage `extract|transcribe|translate|voice|lipsync`, language (null for shared stages), status `pending|running|done|failed|stale`, output_key, sha256, size_bytes, model, model_revision, model_license, started_at, finished_at, seconds, error}, `variants`: list of `VariantRecord` {language, key, sha256, size_bytes, ai_dubbed: true, ai_label: "AI-dubbed", lip_synced: bool}, `created_at`, `updated_at`, `ai_dubbed: true`.

**Resume rule.** A stage is skipped when its record says `done` and `head_object` on its `output_key` returns the recorded `sha256` metadata; otherwise it runs again. The manifest is written after every stage, so a killed process resumes from the last finished stage.

**Lip-sync availability.** Lip sync runs on CUDA. When no CUDA device is present (`DUBBING_DEVICE` resolves to `mps` or `cpu`), `lip_sync: true` jobs still produce a variant by muxing the dubbed audio onto the source video, with `lip_synced: false` on the variant and a warning in the job view; `LIPSYNC_ALLOW_CPU=1` forces a slow CPU attempt. The other stages run on CUDA, MPS or CPU.

## 4. Key features

1. **Consented speakers** (`/speakers`): upload a reference sample with a written consent record; revoke it later. No voice is cloned without one.
2. **Dubbing jobs** (`/jobs/new`, `/job`): upload a source, pick a consented speaker and target languages, run transcribe, translate, voice and lip sync with live stage progress.
3. **Per-video manifest**: every stage output with checksum, model, revision, license and the consent record; drives resume.
4. **Translation edit and single-language re-render**: correct a translated segment and re-render only that language.
5. **Variants explorer and review links** (`/variants`): asset explorer scoped to `dubbing/variants/`, inline playback, presigned review links, AI-dubbed label on every variant.

Kept: Bucket explorer (`/files`), Settings (`/settings`), Metadata extraction.

### Provider and deployment

| Feature | Provider / model | deployment | Est. cost per full demo run | Key env var |
|---|---|---|---|---|
| Transcribe | Whisper large-v3-turbo via Transformers | `local` | $0 in API fees (GPU host time only) | none |
| Translate | MADLAD-400 3B MT (default), M2M100 1.2B (light) | `local` | $0 in API fees | none |
| Voice | OpenVoice V2 tone color converter over MeloTTS | `local` | $0 in API fees | none |
| Lip sync | MuseTalk 1.5 (+ sd-vae-ft-mse, whisper-tiny, DWPose, S3FD, MediaPipe mask) | `local` | $0 in API fees | none |

All features are core and local by definition (open models on one GPU are the sample's point). There is no external API provider, so there is no second key: B2 credentials are the only required secrets (`HF_TOKEN` optional). Device autodetect CUDA, then Apple MPS, then CPU, overridable with `DUBBING_DEVICE`. Weak MPS support is expected for MuseTalk (CUDA only, see the fallback above) and for parts of MeloTTS; those run on CPU when CUDA is absent. Genblaze is not used: the card asks for open models running locally, and Genblaze's connectors call hosted providers.

### Primary-entity lifecycle: `DubbingManifest` (a dubbing job for one source video)

| Verb | UI | Where |
|---|---|---|
| create | yes | `/jobs/new` (upload source, pick speaker, languages, translator, lip sync) |
| read | yes | Jobs library `/` + `/job?id=` detail (stage timeline, transcript, translations, players, manifest JSON) |
| edit | yes | translation segment editor on the detail page, per language; saving marks that language stale |
| delete | yes | detail page, confirm dialog; deletes every key under the job's `sources/`, `jobs/`, `variants/` prefixes and the manifest, never consent records |
| run | yes | Run / Resume, Re-render language, Create review links (detail) |

Secondary entity, `ConsentRecord`: create (`/speakers` form), read (list + detail), revoke (in place of edit and delete: a consent record is evidence and is never rewritten; revoke deletes the reference sample and blocks future cloning). Editing a consent record is not user-accessible because its statement, signer and reference checksum are what a variant's provenance points at.

### Form UX conventions

New job (create) form:
- Selectors: `speaker_id` (Select of non-revoked speakers from `/speakers`), `target_languages` (checkbox group of the supported codes, at most 6), `source_lang` (Select: Auto-detect or a code), `translator` (RadioGroup: MADLAD-400 3B or M2M100 1.2B light), `lip_sync` (Switch, disabled with a note when `/models` says lip sync is unavailable).
- Free text: `video_id` (slug), plus the dropzone for the source file.
- Default guidance in placeholder / `FormDescription`, no autofill button: video id placeholder `demo-intro`; targets hint "Spanish and French for a first run"; source language hint "Auto-detect"; translator default MADLAD-400 3B (hint: "M2M100 if your GPU has less than 16 GB"); lip sync on when CUDA is present; source hint "a 10 to 60 second clip with one speaker facing the camera for a first run".

New speaker (create) form: `speaker_id` placeholder `host-1`; display name; reference sample dropzone (hint: "20 to 60 s of clean speech by this speaker, recorded for this purpose"); consent statement (textarea pre-labelled with the suggested wording as placeholder only); signed by; signed at (date, hint: today); required checkbox "I am the speaker, or I hold the speaker's written consent for voice cloning".

Translation editor (edit): opens pre-filled with the saved segments; source text shown read-only beside each.

Review links dialog: TTL segmented control 15 min / 1 h / 24 h / 7 days, default 1 h.

Settings (edit, opens pre-filled): default target languages (checkbox group), default translator (RadioGroup), default review-link TTL (Select), theme. Follows `settings-form.tsx`.

### Tests

Live end-to-end (`live_tests/test_dubbing_e2e.py`, markers `live` and `gpu`), against a B2 test bucket under a unique `selftest-<run id>` video id and speaker id, with a short test clip and a consented reference sample supplied by the operator through `DUBBING_TEST_SOURCE` and `DUBBING_TEST_REFERENCE` (the repository ships no media of real people):
1. Create a job without a consent record: assert `409 consent_required` and that no model was loaded (the adapter load counters stay at 0).
2. Create the speaker with consent, run `es` and `fr`, and kill the run after the translate stage (test hook `DUBBING_STOP_AFTER=translate`); resume and assert transcribe and translate were not re-run (their `started_at` is unchanged) and the job finishes.
3. Assert every stage output and the manifest are in B2, and each manifest entry's `sha256` equals the SHA-256 of the downloaded object.
4. For both variants: object metadata `ai-dubbed: true`, MP4 container tag `ai_dubbed=true`, manifest `ai_dubbed: true` and `ai_label`; the test fails if any label is missing. Presigned review links return 200 `video/mp4`.
5. Edit one `es` segment, re-render `es`, assert `fr` outputs are untouched (same sha256, same `finished_at`).
6. Audit B2 standards (user agent string, endpoint from `B2_REGION`, `B2_*` names).
Cleanup deletes only keys under the test ids.

Unit tests (no GPU, no B2): fake model adapters injected through the service constructor and an in-memory object store; cover key layout and id validation, consent gate (missing, revoked, checksum mismatch, refused before any adapter load), the voice stage's reference always coming from the consent key, manifest writes and resume skip logic, stale marking on translation edit, segment time-fit math, AI-dubbed label writing and reading on a tiny real MP4 generated by ffmpeg, TTL clamping, registry pins and license allow-list, the `HF_ENDPOINT` guard, the explorer 409 guard, lip-sync fallback when CUDA is absent, and the `user_agent_extra` value. New scripts: `test:live:gpu`, `gpu:preflight`, `models:setup`.

## 5. Doc transforms

- Rewrite: `README.md` (gen regions plus hand sections: Models and licenses table with pinned revisions; "The repository license does not cover model weights"; face parser used and its license; Models considered and excluded; ffmpeg LGPL/GPL note; Consent and labelling; Quickstart for local development (M2M100, lip sync off); GPU validation section with empty tables for the GPU run: per-stage time, output sizes per language, total stored per source video, peak VRAM per stage; Human checks section with an empty table for listening, transcript and translation review, timing and lip sync), `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md`/`GEMINI.md`/copilot instructions (rename only), `PRODUCT.md`, `docs/app-workflows.md`, `docs/SECURITY.md` (consent gate, review link TTL, no public bucket, explorer guard), `docs/RELIABILITY.md` (single writer, stage resume, re-render isolation), `docs/verification.md` (live test + preflight), `docs/features/file-browser.md` (titled Bucket explorer, `dubbing/` guard), `docs/features/settings.md`.
- Delete: `docs/features/file-upload.md`, `docs/features/dashboard.md`.
- Keep: `docs/features/metadata-extraction.md`, `docs/design-system.md`, `docs/frontend-conventions.md`, `docs/dev-workflows.md`, `_template.md`.
- Add: `docs/features/speakers-consent.md`, `dubbing-jobs.md`, `manifest.md`, `translation-edit-rerender.md`, `variants-review.md`, `infra/gpu-vm/README.md`.
- Related: the README links `backblaze-b2-samples/b2-voice-ai-reference-architectures` (`architectures/batch-voice-generation-and-dubbing`) as the architecture this sample implements with open models, and `backblaze-labs/genblaze` as the route for hosted providers.

### Declared identity: `docs/exec-plans/sample.json`

```json
{
  "$schema": "../../scripts/gen/sample.schema.json",
  "schema_version": 1,
  "name": "AI Video Dubbing Voice Clone Lip Sync",
  "slug": "ai-video-dubbing-voice-clone-lip-sync",
  "package_scope": "@ai-video-dubbing-voice-clone-lip-sync",
  "purpose": "Dub a source video into several languages with open models on one GPU (Whisper, MADLAD-400, OpenVoice V2 with MeloTTS, MuseTalk 1.5), cloning a voice only from a consented reference sample, and keep every stage output and language variant in Backblaze B2 under one job with a manifest.",
  "tagline": "Every language variant, every intermediate and the consent behind the voice, kept together in B2.",
  "primary_entity": { "schema": "DubbingManifest", "singular": "dubbing job", "plural": "dubbing jobs" },
  "features": [
    { "title": "Dubbing Jobs", "route": "/jobs/new", "doc": "docs/features/dubbing-jobs.md", "summary": "transcribe, translate, voice and lip-sync a source video per language", "workflow_heading": "Dub a Video" },
    { "title": "Consented Speakers", "route": "/speakers", "doc": "docs/features/speakers-consent.md", "summary": "reference sample plus written consent record, checked before any voice is cloned", "workflow_heading": "Add a Consented Speaker" },
    { "title": "Job Manifest", "route": null, "doc": "docs/features/manifest.md", "summary": "per-video record of every stage output, checksum, model revision, license and consent" },
    { "title": "Translation Edit and Re-render", "route": "/job", "doc": "docs/features/translation-edit-rerender.md", "summary": "fix a translated segment and re-render only that language", "workflow_heading": "Fix One Language" },
    { "title": "Variants and Review Links", "route": "/variants", "doc": "docs/features/variants-review.md", "summary": "browse AI-dubbed variants and issue presigned review links", "workflow_heading": "Review Variants" },
    { "title": "Bucket Explorer", "route": "/files", "doc": "docs/features/file-browser.md", "summary": "browse, preview and download every object in the bucket", "workflow_heading": "Browse the Bucket" },
    { "title": "Metadata Extraction", "route": null, "doc": "docs/features/metadata-extraction.md", "summary": "image dimensions, EXIF, PDF info, checksums in the explorer" },
    { "title": "Settings", "route": "/settings", "doc": "docs/features/settings.md", "summary": "theme, default languages, translator and review link lifetime", "workflow_heading": "Change Preferences" }
  ],
  "b2_surface": [
    { "operation": "presigned PUT", "why": "the browser uploads the source video and the reference sample straight to B2" },
    { "operation": "head_object", "why": "verify uploads, confirm a finished stage's checksum before skipping it on resume, and the /health probe" },
    { "operation": "put_object", "why": "store every stage output, consent record, variant and manifest with a sha256" },
    { "operation": "get_object", "why": "read the inputs of the next stage and the manifest" },
    { "operation": "list_objects_v2", "why": "list jobs, speakers and variants, and back the full-bucket explorer" },
    { "operation": "delete_object", "why": "delete a job, revoke a reference sample, replace a stale variant" },
    { "operation": "presigned GET", "why": "per-variant review links and explorer downloads without a public bucket" }
  ],
  "b2_key_prefix": "dubbing/",
  "stack": {
    "web": "Next.js 16, React 19, Tailwind v4, shadcn/ui, TanStack Query",
    "api": "FastAPI, Python 3.12+, boto3, Pydantic v2, PyTorch, Transformers, OpenVoice, MeloTTS, MuseTalk, ffmpeg",
    "storage": "Backblaze B2 (S3-compatible API)",
    "package_manager": "pnpm workspaces"
  },
  "deployment_targets": [],
  "env_vars": [
    { "name": "B2_APPLICATION_KEY_ID", "required": true, "secret": true, "note": "B2 application key ID (**keyID** in the B2 console)" },
    { "name": "B2_APPLICATION_KEY", "required": true, "secret": true, "note": "B2 application key (**applicationKey**), shown once at creation" },
    { "name": "B2_BUCKET_NAME", "required": true, "secret": false, "note": "bucket unique name (**Bucket Unique Name** in the B2 console)" },
    { "name": "B2_REGION", "required": true, "secret": false, "note": "the region inside the bucket's **Endpoint** (`s3.<region>.backblazeb2.com`); the S3 endpoint is derived from it" },
    { "name": "B2_PUBLIC_URL_BASE", "required": false, "secret": false, "note": "public object base URL, only when the bucket is public; review links never need it" },
    { "name": "DUBBING_DEVICE", "required": false, "secret": false, "note": "`auto` (CUDA, then MPS, then CPU), `cuda`, `mps` or `cpu`" },
    { "name": "TRANSLATOR", "required": false, "secret": false, "note": "`madlad400-3b-mt` (default) or `m2m100-1.2b` for smaller GPUs" },
    { "name": "LIPSYNC_ALLOW_CPU", "required": false, "secret": false, "note": "`1` forces a slow lip-sync attempt without CUDA; otherwise variants are audio-only dubs" },
    { "name": "HF_TOKEN", "required": false, "secret": true, "note": "optional; every pinned model is public on huggingface.co" },
    { "name": "HF_HOME", "required": false, "secret": false, "note": "local cache directory for model weights" },
    { "name": "REVIEW_LINK_TTL_SECONDS", "required": false, "secret": false, "note": "default review link lifetime (default 3600, max 604800)" },
    { "name": "NEXT_PUBLIC_API_URL", "required": false, "secret": false, "note": "API origin when the web app runs on a different host; Next.js inlines it at build time" }
  ],
  "attribution_token": "b2ai-video-dubbing-language-variants",
  "repo": { "org": "backblaze-b2-samples", "name": "ai-video-dubbing-voice-clone-lip-sync" },
  "screenshots": []
}
```

The attribution token follows the user agent value this sample was specified with (`b2ai-video-dubbing-language-variants`), so it intentionally differs from the slug; `user_agent_extra` and every `utm_content` use it.

## 6. Rename table

| From | To |
|---|---|
| `vibe-coding-starter-kit` (kebab: package.json name, workflow names, docs, CORS rule id, localStorage namespace via slug) | `ai-video-dubbing-voice-clone-lip-sync` |
| `vibe_coding_starter_kit` (snake, if present) | `ai_video_dubbing_voice_clone_lip_sync` |
| `Vibe Coding Starter Kit` (Title Case, `APP_NAME`, FastAPI title) | `AI Video Dubbing Voice Clone Lip Sync` |
| `@vibe-coding-starter-kit/web`, `@vibe-coding-starter-kit/shared` (and every `--filter`) | `@ai-video-dubbing-voice-clone-lip-sync/web`, `@ai-video-dubbing-voice-clone-lip-sync/shared` |
| `user_agent_extra="b2ai-oss-start"` and the starter kit attribution token / `utm_content` | `b2ai-video-dubbing-language-variants` |
| starter kit key prefix | `dubbing/` |
| `backblaze-b2-samples/vibe-coding-starter-kit` repo URLs (clone, issues) | `backblaze-b2-samples/ai-video-dubbing-voice-clone-lip-sync` |
| Image tags / service names (`vibe-coding-starter-kit-api`, `-web`, if present) | `ai-video-dubbing-voice-clone-lip-sync-api`, `-web` |
| Starter kit screenshots in `docs/images/` | removed (`screenshots: []` until screenshots of this app are taken) |

After the sweep, `grep -ri "vibe-coding\|vibe_coding\|Vibe Coding\|b2ai-oss-start"` returns only the provenance line naming the starter kit in this plan and the README credits.
