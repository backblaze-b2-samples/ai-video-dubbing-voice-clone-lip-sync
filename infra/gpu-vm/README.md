<!-- last_verified: 2026-11-26 -->
# GPU host runbook (NVIDIA A40 48 GB reference)

The API runs the models in-process, so it needs a GPU host. The web UI can stay
on your laptop and reach the API through an SSH tunnel. Reference hardware: a single NVIDIA A40 48 GB on a GPU cloud of your choice, running Ubuntu 22.04. Any CUDA 11.8 capable NVIDIA
GPU with 24 GB works; the preflight below proves it.

Provisioning, paying for and destroying the VM is your call; nothing in this
repository creates cloud resources. Node and pnpm are not needed on the GPU
host: every step below calls Python directly (the matching `pnpm` script name is
noted for reference).

## 1. Check the driver

```bash
nvidia-smi            # shows the GPU and a driver that supports CUDA 11.8+
```

## 2. System packages and uv

```bash
sudo apt-get update && sudo apt-get install -y git ffmpeg build-essential
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.bashrc
```

`ffmpeg` from apt is optional (the API uses the static build from
`imageio-ffmpeg`), but it is handy for inspecting outputs.

## 3. Clone and create the venv (Python 3.11)

```bash
git clone https://github.com/backblaze-b2-samples/ai-video-dubbing-voice-clone-lip-sync.git
cd ai-video-dubbing-voice-clone-lip-sync/services/api
uv venv --python 3.11 .venv
```

Python 3.11, not the 3.12 baseline used for development and CI: MuseTalk
documents torch 2.0.1 and mmcv 2.0.1, which publish no cp312 wheels. Every
command from here on runs in `services/api`.

## 4. Install the API and the model stack

```bash
uv pip install --python .venv/bin/python -r requirements.lock
# mmpose depends on chumpy, whose sdist needs pip at build time
uv pip install --python .venv/bin/python pip setuptools wheel
.venv/bin/pip install --no-build-isolation chumpy==0.70
.venv/bin/pip install -r requirements-model.txt
.venv/bin/pip install --no-deps -r requirements-model-git.txt
.venv/bin/python -c "import nltk; nltk.download('averaged_perceptron_tagger_eng'); nltk.download('cmudict')"
```

- `requirements-model.txt` pins torch 2.0.1 (CUDA 11.8 wheel index), the
  OpenMMLab packages (find-links to the OpenMMLab CUDA 11.8 / torch 2.0 index),
  MediaPipe, and every import-time dependency of MeloTTS and OpenVoice.
- `requirements-model-git.txt` installs MeloTTS and OpenVoice from GitHub at the
  commits recorded in `app/config/models.py`, with `--no-deps`: their own pins
  (`transformers==4.27.4`, `numpy==1.22.0`, `librosa==0.9.1`) conflict with
  the stack above.
- The NLTK data is used by MeloTTS's English text frontend (`g2p_en`).

## 5. Model cache on local disk, then download the pinned models

```bash
export HF_HOME=/opt/hf-cache     # local NVMe, not a network volume
sudo mkdir -p "$HF_HOME" && sudo chown "$USER" "$HF_HOME"
.venv/bin/python scripts/setup_models.py --dry-run   # print the plan
.venv/bin/python scripts/setup_models.py             # = pnpm models:setup
```

`setup_models.py` clones MuseTalk at its pinned commit into
`services/api/.vendor/MuseTalk`, downloads every weight at its 40-hex revision,
pins MeloTTS's text-frontend BERTs (`refs/main` points at the pinned commit),
verifies `face_landmarker.task` by SHA-256 and the S3FD weights by their hash
prefix. It refuses to run when `HF_ENDPOINT` points at a mirror. MuseTalk's
`download_weights.sh` is never run, and its face-parsing weights are never
downloaded.

## 6. Credentials

Copy `.env.example` at the repository root to a new env file next to it, fill
`B2_APPLICATION_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME` and `B2_REGION`,
and add `HF_HOME=/opt/hf-cache` so the API finds the model cache.

## 7. Preflight: peak VRAM per stage

Supply a short clip (10 to 20 s, one speaker facing the camera) and a
reference sample recorded with that speaker's consent. The repository ships no
media of real people.

```bash
.venv/bin/python scripts/gpu_preflight.py --clip /data/clip.mp4 \
  --reference /data/reference.wav --lang es          # = pnpm gpu:preflight
```

It runs transcribe, translate, voice and lip sync locally (no B2), one model
family at a time, prints a Markdown table (stage, peak GiB, seconds) and exits
non-zero if any stage peaks above 24 GiB. Paste the table into the README
"GPU validation" section.

## 8. Live end-to-end test against B2

```bash
DUBBING_TEST_SOURCE=/data/clip.mp4 DUBBING_TEST_REFERENCE=/data/reference.wav \
RUN_LIVE_B2_TESTS=1 .venv/bin/python -m pytest live_tests/test_dubbing_e2e.py \
  -m 'live and gpu' -s                                # = pnpm test:live:gpu
```

It writes under a unique `selftest-<run id>` video and speaker id and deletes
only those keys at the end.

## 9. Run the API and reach it from your laptop

```bash
# on the GPU host, in services/api
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000

# on your laptop: tunnel the API, then run only the web app locally
ssh -N -L 8000:127.0.0.1:8000 user@gpu-host
pnpm dev:web     # http://localhost:3000 talks to http://localhost:8000
```

The API binds to `127.0.0.1` on the GPU host: it has no authentication, so it
must not be exposed on a public interface. Without the UI, use the CLI on the
host: `.venv/bin/python scripts/dub.py --help`.

## 10. Clean up

Stop the API (the outputs are already in B2) and destroy the VM from the
provider console when you are done.
