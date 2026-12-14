# Third-party notices

The MIT license in [LICENSE](LICENSE) covers the code in this repository only. The models,
weights and packages below are downloaded or installed by the setup commands
(`pnpm models:setup`, `pnpm models:setup:local`, `infra/gpu-vm/setup.sh`); none of them is
committed here. Each keeps its own license, listed as its upstream declares it on the linked
page. Check each one against your use before you ship anything. Pinned revisions are in
[`services/api/app/config/models.py`](services/api/app/config/models.py) and
[docs/models.md](docs/models.md).

## Models and weights

| Name | License | Source | Note |
|---|---|---|---|
| Whisper large-v3-turbo | MIT | https://huggingface.co/openai/whisper-large-v3-turbo | Transcription |
| MADLAD-400 3B | Apache-2.0 | https://huggingface.co/google/madlad400-3b-mt | Translation (default) |
| M2M100 1.2B | MIT | https://huggingface.co/facebook/m2m100_1.2B | Translation (light) |
| MeloTTS weights | MIT | https://huggingface.co/myshell-ai/MeloTTS-English | Base text to speech; the Spanish, French, Chinese, Japanese and Korean repositories (`myshell-ai/MeloTTS-<Language>`) declare the same license |
| MeloTTS code | MIT | https://github.com/myshell-ai/MeloTTS | Installed from a pinned commit |
| OpenVoice V2 | MIT | https://huggingface.co/myshell-ai/OpenVoiceV2 | Tone color conversion (voice cloning) |
| OpenVoice code | MIT | https://github.com/myshell-ai/OpenVoice | Installed from a pinned commit |
| BERT base uncased | Apache-2.0 | https://huggingface.co/google-bert/bert-base-uncased | MeloTTS English text frontend |
| BETO | CC-BY-4.0 | https://github.com/dccuchile/beto | WARNING: MeloTTS uses BETO (`dccuchile/bert-base-spanish-wwm-uncased`) as its Spanish text frontend, so every Spanish dub runs it, and its files are downloaded whatever the target language. The Hub card declares no license; the CC-BY-4.0 license comes from the linked repository. Its authors state they are not sure that every dataset used to train BETO is compatible with CC-BY-4.0, especially for commercial use, and ask users to verify those licenses for their needs. |
| BERT base French Europeana cased | MIT | https://huggingface.co/dbmdz/bert-base-french-europeana-cased | MeloTTS French text frontend |
| Chinese RoBERTa wwm ext large | Apache-2.0 | https://huggingface.co/hfl/chinese-roberta-wwm-ext-large | MeloTTS Chinese text frontend |
| BERT base multilingual uncased | Apache-2.0 | https://huggingface.co/google-bert/bert-base-multilingual-uncased | MeloTTS text frontend |
| BERT base Japanese v3 | Apache-2.0 | https://huggingface.co/tohoku-nlp/bert-base-japanese-v3 | MeloTTS Japanese text frontend |
| BERT Korean base | Apache-2.0 | https://github.com/kiyoungkim1/LMkor | MeloTTS Korean text frontend (`kykim/bert-kor-base`); the Hub card declares no license, the license comes from the linked upstream repository |
| TBDub V1.1 Student | Apache-2.0 | https://huggingface.co/TaoLiveAIGC/TBDub | Default lip-sync model; its README adds that third-party dependencies and checkpoints keep their own licenses |
| TBDub code | Apache-2.0 | https://github.com/TaoLiveAIGC/TBDub | Installed from a pinned commit |
| Wan2.2 VAE | Apache-2.0 | https://huggingface.co/KlingTeam/X-Dub | VAE weights used by TBDub, downloaded from this repository |
| HuBERT large | Apache-2.0 | https://huggingface.co/facebook/hubert-large-ll60k | TBDub audio features |
| MuseTalk 1.5 weights | MIT | https://huggingface.co/TMElyralab/MuseTalk | WARNING: lip-sync fallback. The MuseTalk README states the weights are available for any purpose, including commercial use, and also that they were trained on the HDTF dataset and a private dataset, and asks users to contact the HDTF owners about commercial use. |
| MuseTalk code | MIT | https://github.com/TMElyralab/MuseTalk | Installed from a pinned commit; its `download_weights.sh` and bundled demo assets are never used |
| sd-vae-ft-mse | MIT | https://huggingface.co/stabilityai/sd-vae-ft-mse | MuseTalk VAE |
| Whisper tiny | Apache-2.0 | https://huggingface.co/openai/whisper-tiny | MuseTalk audio features |
| DWPose | Apache-2.0 | https://huggingface.co/yzd-v/DWPose | MuseTalk pose and face landmarks |
| S3FD (face-alignment) | BSD-3-Clause | https://github.com/1adrianb/face-alignment | MuseTalk face detection, through the `face-alignment` package |
| MediaPipe Face Landmarker | Apache-2.0 | https://huggingface.co/litert-community/MediaPipe-FaceLandmarker | `face_landmarker.task`, pinned by SHA-256; replaces MuseTalk's face parser, whose weights declare no license and are never downloaded |

## GPL-family dependencies

These are installed by `pip` from their own distributions and run unmodified; none of them is
redistributed by this repository. If you redistribute them, for example in a container image,
their license terms apply.

| Name | License | Source | Note |
|---|---|---|---|
| ffmpeg (imageio-ffmpeg binary) | GPL | https://ffmpeg.org/legal.html | The static ffmpeg build shipped in the `imageio-ffmpeg` wheel (the package itself is BSD-2-Clause) is configured with `--enable-gpl` and includes libx264 |
| pykakasi | GPL-3.0-or-later | https://codeberg.org/miurahr/pykakasi | MeloTTS Japanese text processing, in the model virtualenv |
| Unidecode | GPL-2.0-or-later | https://pypi.org/project/Unidecode/ | MeloTTS text normalization, in the model virtualenv |
| Distance | GPL-3.0-or-later | https://github.com/doukremt/distance | Dependency of `g2p-en` (MeloTTS English), in the model virtualenv |
| num2words | LGPL-2.1 | https://github.com/savoirfairelinux/num2words | MeloTTS number expansion, in the model virtualenv |
| soxr | LGPL-2.1-or-later | https://github.com/dofuuz/python-soxr | Resampling, dependency of `librosa`, in the model virtualenv |

## Other notable dependencies

| Name | License | Source | Note |
|---|---|---|---|
| PyTorch | BSD-3-Clause | https://github.com/pytorch/pytorch | Model runtime |
| Transformers | Apache-2.0 | https://github.com/huggingface/transformers | Whisper, MADLAD-400, M2M100 and BERT loading |
| Diffusers | Apache-2.0 | https://github.com/huggingface/diffusers | MuseTalk and TBDub VAE loading |
| MMPose, MMCV, MMDetection, MMEngine | Apache-2.0 | https://github.com/open-mmlab/mmpose | DWPose inference for MuseTalk |
| MediaPipe | Apache-2.0 | https://github.com/google-ai-edge/mediapipe | Face landmarks and the BlazeFace detector |
| boto3 | Apache-2.0 | https://github.com/boto/boto3 | S3-compatible API client for Backblaze B2 |
| FastAPI | MIT | https://github.com/fastapi/fastapi | API server |
| Next.js | MIT | https://github.com/vercel/next.js | Web app |
