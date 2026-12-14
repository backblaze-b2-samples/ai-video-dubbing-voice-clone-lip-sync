<!-- last_verified: 2026-12-14 -->
# Models and licenses

Every model the dubbing pipeline loads, the revision it is pinned to, and its
license. The repository's MIT license covers its code only, not these models.

## Pinned models

Every revision is a full commit SHA resolved when the sample was built and
hard-coded in [`services/api/app/config/models.py`](../services/api/app/config/models.py);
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
| lipsync | `tbdub-v1.1-student` | model | [TBDub Student](https://huggingface.co/TaoLiveAIGC/TBDub/tree/b1ac43698859d35bca475301834be9d6133472e2) | `b1ac43698859d35bca475301834be9d6133472e2` | apache-2.0 |
| lipsync | `tbdub-code` | code | [TBDub inference code](https://github.com/TaoLiveAIGC/TBDub/tree/19e18e4ba8e2a19e6716cb38110ee2de1dae9bb3) | `19e18e4ba8e2a19e6716cb38110ee2de1dae9bb3` | apache-2.0 |
| lipsync | `tbdub-wan-vae` | model | [Wan2.2 VAE weights](https://huggingface.co/KlingTeam/X-Dub/tree/c84e9612b7c1160f06ea609882e12efd83cacbbe) | `c84e9612b7c1160f06ea609882e12efd83cacbbe` | apache-2.0 |
| lipsync | `tbdub-hubert-large` | model | [HuBERT large](https://huggingface.co/facebook/hubert-large-ll60k/tree/ff022d095678a2995f3c49bab18a96a9e553f782) | `ff022d095678a2995f3c49bab18a96a9e553f782` | apache-2.0 |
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

**TBDub V1.1 Student.** The default for new jobs uses the Student DiT,
fixed prompt embedding, runtime config, Wan2.2 VAE, HuBERT large, and the
same SHA-256-pinned MediaPipe Face Landmarker as MuseTalk. The MediaPipe
wheel supplies the BlazeFace detector. The setup command stages the pinned
files in `services/api/.vendor/TBDub/checkpoints/` and uses roughly 15.3 GB
for weights. Verify large files with `sha256sum` against the pinned Hub
tree's LFS object IDs. The Student checksum is also in the pinned config.
[GPU host runbook](../infra/gpu-vm/README.md)

**MuseTalk fallback.** MuseTalk is not a pip package: `setup_models.py` clones it at
the pinned commit into `services/api/.vendor/MuseTalk/` (gitignored). Its
`download_weights.sh` is never run (it points at a third-party mirror); every
weight comes from huggingface.co at its pinned revision. MuseTalk's bundled test
videos and demo assets are never used, copied or referenced.

**ffmpeg.** The API uses the static ffmpeg build shipped by `imageio-ffmpeg`
(it includes GPL components such as libx264). Running it is fine; if you
redistribute that binary, its GPL/LGPL terms apply to it. The repository's MIT
license does not cover ffmpeg.

## Models considered and excluded

| Model | Why excluded |
|---|---|
| NLLB-200 | CC-BY-NC-4.0 (non-commercial) |
| XTTS-v2 | Coqui Public Model License (non-commercial) |
| Wav2Lip | research and personal use only |
| LatentSync | its face detector pulls InsightFace models licensed for non-commercial research |
| MuseTalk face parser (`79999_iter.pth`) | no declared license; trained on a non-commercial dataset |
