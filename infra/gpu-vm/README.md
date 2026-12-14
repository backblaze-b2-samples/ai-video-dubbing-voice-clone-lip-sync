<!-- last_verified: 2026-12-14 -->
# GPU host runbook (NVIDIA A40 48 GB reference)

Run the API on a Linux GPU host and reach it from your laptop through an SSH
tunnel. The reference host uses an NVIDIA A40 48 GB with Ubuntu 22.04.
TBDub V1.1 Student runs in a dedicated Python 3.10 process with CUDA 12.8.
The API and the other models use a separate Python 3.11 environment. Measure
memory on your clip with the preflight before running a dubbing job.

Provision the GPU host and clone this repository onto it. Run the host
commands below from the repository root. Node and pnpm are required only
on the laptop running the web app.

## 1. Check the driver

Check that the GPU appears and the driver is R570 or newer for CUDA 12.8.
MuseTalk uses the CUDA 11.8 model environment.

```bash
nvidia-smi
```

## 2. Install the API and models

The idempotent script installs system dependencies, creates the API and TBDub
virtual environments, and downloads the pinned models. The run report is at
`~/dubbing-gpu-report/summary.md` by default.

```bash
bash infra/gpu-vm/setup.sh
```

The TBDub virtual environment uses `uv pip install --index-strategy unsafe-best-match`.
The CUDA 12.8 wheel index also serves common packages at other versions. Every
pin is exact, and this strategy lets uv find the pinned version on either index.

## 3. API configuration

Copy `.env.example` to `.env` at the repository root.

```bash
cp .env.example .env
```

Fill in `B2_APPLICATION_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME`, and
`B2_REGION` in the copy. Use shell-compatible assignments. Optionally set
`TBDUB_CPU_OFFLOAD=1` to move TBDub weights to system memory between stages.

## 4. Verify GPU memory and B2 storage

Use a short clip (10 to 20 seconds, one speaker facing the camera) and a
reference sample recorded with that speaker's consent. Replace the example
paths with your clip and reference sample.

```bash
bash infra/gpu-vm/setup.sh --clip /data/clip.mp4 --reference /data/reference.wav --lang fr
```

The script runs preflight for TBDub with CPU offload, TBDub with weights
resident on the GPU, and MuseTalk. It then runs the live end-to-end B2 test
for both lip-sync models. Each live test deletes its own objects. Compare the
report with the [reference GPU results](../../docs/verification.md#results-on-the-reference-gpu).

## 5. Start the API

The script loads the repository-root `.env` and starts the API on
`127.0.0.1:8000`. It defaults `HF_HOME` to `/opt/hf-cache` and uses
`$HOME/.venvs/tbdub/bin/python` when the interpreter is present and
`TBDUB_PYTHON` is unset. It warns if the env file is missing and continues
with the current environment.

```bash
bash infra/gpu-vm/setup.sh start
```

## 6. Open the SSH tunnel

On your laptop, open the SSH tunnel to the API and leave it running:

```bash
ssh -N -L 8000:127.0.0.1:8000 user@gpu-host
```

## 7. Start the web app

In a second terminal on your laptop, run the web app from the repository root.
The web app at `http://localhost:3000` reaches the API through the tunnel at
`http://localhost:8000`.

```bash
pnpm dev:web
```

Keep the unauthenticated API bound to `127.0.0.1` on the GPU host. To use
the CLI, run `services/api/.venv/bin/python services/api/scripts/dub.py --help`
from the repository root on the host.

## 8. Clean up

Stop the API (the outputs are already in B2) and destroy the VM from the
provider console when you are done.
