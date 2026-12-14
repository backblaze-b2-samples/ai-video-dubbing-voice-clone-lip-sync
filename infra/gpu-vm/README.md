<!-- last_verified: 2026-12-14 -->
# GPU host runbook (NVIDIA A40 48 GB reference)

Run the API on a Linux GPU host and reach it from your laptop through an SSH
tunnel. The reference host uses an NVIDIA A40 48 GB with Ubuntu 22.04.
TBDub V1.1 Student runs in a dedicated Python 3.10 process with CUDA 12.8.
The API and the other models use a separate Python 3.11 environment. Measure
memory on your clip with the preflight before running a dubbing job.

Provisioning, paying for and destroying the VM is your call; nothing in this
repository creates cloud resources. Node and pnpm are not needed on the GPU
host: every step below calls Python directly (the matching `pnpm` script name is
noted for reference).

## 1. Check the driver

Check that the GPU appears and the driver is R570 or newer for CUDA 12.8.
MuseTalk uses the CUDA 11.8 model environment.

```bash
nvidia-smi
```

## 2. System packages and uv

Install system FFmpeg, the build tools, and uv. TBDub calls FFmpeg from PATH.

```bash
sudo apt-get update && sudo apt-get install -y git ffmpeg build-essential
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.bashrc
```

## 3. Clone and create the API environment

Create the Python 3.11 environment for the API and in-process models.
Run the remaining host commands from `services/api`.

```bash
git clone https://github.com/backblaze-b2-samples/ai-video-dubbing-voice-clone-lip-sync.git
cd ai-video-dubbing-voice-clone-lip-sync/services/api
uv venv --python 3.11 .venv
```

Python 3.11 supports the Torch 2.0.1 and MMCV 2.0.1 wheels for MuseTalk.
Development and CI use Python 3.12.

## 4. Install the API and the model stack

Install the API lock, pip build tools, the in-process model stack, and the
NLTK data. Build chumpy without isolation so its setup can import pip.

```bash
uv pip install --python .venv/bin/python -r requirements.lock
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

## 5. Set up the TBDub environment

Create a separate Python 3.10 venv and install the pinned TBDub runtime.
The Torch and TorchVision packages use the CUDA 12.8 wheel index. Keep this
environment separate from the API environment.

```bash
mkdir -p "$HOME/.venvs"
uv venv --python 3.10 "$HOME/.venvs/tbdub"
uv pip install --python "$HOME/.venvs/tbdub/bin/python" -r requirements-tbdub.txt
```

## 6. Download the pinned models

Put the Hugging Face cache on local NVMe. Print the plan with `--dry-run`.
The next command downloads the standard assets, including MuseTalk, and the
opt-in TBDub code and Student weights. Allow roughly 15.3 GB of additional
local disk space for TBDub weights.

```bash
export HF_HOME=/opt/hf-cache
sudo mkdir -p "$HF_HOME" && sudo chown "$USER" "$HF_HOME"
.venv/bin/python scripts/setup_models.py --dry-run --lipsync-model tbdub-v1.1-student
.venv/bin/python scripts/setup_models.py --lipsync-model tbdub-v1.1-student
```

Omit `--lipsync-model` for a MuseTalk-only lip-sync installation. Use
`--skip-lipsync` for audio-only dubs.

`setup_models.py` clones MuseTalk at its pinned commit into
`services/api/.vendor/MuseTalk`, downloads every weight at its 40-hex revision,
pins MeloTTS's text-frontend BERTs (`refs/main` points at the pinned commit),
verifies `face_landmarker.task` by SHA-256 and the S3FD weights by their hash
prefix. It refuses to run when `HF_ENDPOINT` points at a mirror. MuseTalk's
`download_weights.sh` is never run, and its face-parsing weights are never
downloaded.

## 7. API configuration

Copy `.env.example` at the repository root to a new env file next to it, fill
`B2_APPLICATION_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME` and `B2_REGION`,
and set `HF_HOME=/opt/hf-cache` to locate the cache. Set `TBDUB_PYTHON` to
an absolute path such as `/home/user/.venvs/tbdub/bin/python`. Set
`TBDUB_CPU_OFFLOAD=1` for lower VRAM use with higher host memory use.

## 8. Preflight GPU memory

Supply a short clip (10 to 20 s, one speaker facing the camera) and a
reference sample recorded with that speaker's consent. The repository ships no
media of real people. Run the preflight (the same as `pnpm gpu:preflight`):

```bash
TBDUB_CPU_OFFLOAD=1 .venv/bin/python scripts/gpu_preflight.py --clip /data/clip.mp4 --reference /data/reference.wav --lang es --lipsync-model tbdub-v1.1-student
```

It runs transcribe, translate, voice and lip sync locally (no B2), one model
family at a time, prints a Markdown table (stage, peak GiB, seconds) and exits
nonzero if a stage exceeds the default 24 GiB budget. PyTorch's allocator
counter cannot see TBDub's separate process, so preflight samples its PID
with `nvidia-smi`. Select `--lipsync-model musetalk-1.5` to measure MuseTalk.
Record the results in
[Results on the reference GPU](../../docs/verification.md#results-on-the-reference-gpu).

## 9. Live end-to-end test against B2

Run the live test with TBDub (the same as `pnpm test:live:gpu`). To verify
MuseTalk, set `DUBBING_TEST_LIPSYNC_MODEL=musetalk-1.5`.

```bash
DUBBING_TEST_SOURCE=/data/clip.mp4 DUBBING_TEST_REFERENCE=/data/reference.wav RUN_LIVE_B2_TESTS=1 .venv/bin/python -m pytest live_tests/test_dubbing_e2e.py -m 'live and gpu' -s
```

It writes under a unique `selftest-<run id>` video and speaker id and deletes
only those keys at the end.

## 10. Start the API

On the GPU host, in `services/api`, start the API:

```bash
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
```

## 11. Open the SSH tunnel

On your laptop, open the SSH tunnel to the API and leave it running:

```bash
ssh -N -L 8000:127.0.0.1:8000 user@gpu-host
```

## 12. Start the web app

In a second terminal on your laptop, at the repository root, run only the web
app; `http://localhost:3000` talks to the API through the tunnel at
`http://localhost:8000`:

```bash
pnpm dev:web
```

The API binds to `127.0.0.1` on the GPU host: it has no authentication, so it
must not be exposed on a public interface. Without the UI, use the CLI on the
host: `.venv/bin/python scripts/dub.py --help`.

## 13. Clean up

Stop the API (the outputs are already in B2) and destroy the VM from the
provider console when you are done.
