#!/usr/bin/env bash
# GPU host setup, verification, and API startup for this sample.
#
#   bash infra/gpu-vm/setup.sh                                  # setup only
#   bash infra/gpu-vm/setup.sh --clip clip.mp4 --reference ref.wav [--lang fr]
#   bash infra/gpu-vm/setup.sh start                            # serve the API
#
# Idempotent: rerun it after a failure and finished steps are skipped or
# become fast no-ops. Setup steps stop on the first error. Verification steps
# (preflight per lip-sync model, live B2 test) all run and are reported.
# Everything is logged under $REPORT_DIR (default ~/dubbing-gpu-report) with a
# summary.md to read first. B2 credentials are read from the repository-root
# env file, which you fill yourself (see infra/gpu-vm/README.md); this script
# never prints them.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
API="$ROOT/services/api"
HF_HOME="${HF_HOME:-/opt/hf-cache}"
TBDUB_VENV="${TBDUB_VENV:-$HOME/.venvs/tbdub}"
REPORT_DIR="${REPORT_DIR:-$HOME/dubbing-gpu-report}"
MIN_DRIVER=570
CLIP="" REFERENCE="" LANG_CODE="fr"

load_env_file() {
  if [ -f "$ROOT/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    . "$ROOT/.env"
    set +a
    return 0
  fi
  return 1
}

if [ "$#" -eq 1 ] && [ "$1" = start ]; then
  set +x +v
  if ! load_env_file; then
    echo "warning: no repository-root .env file found; using the current environment" >&2
  fi
  export HF_HOME
  if [ -z "${TBDUB_PYTHON:-}" ] && [ -f "$TBDUB_VENV/bin/python" ]; then
    export TBDUB_PYTHON="$TBDUB_VENV/bin/python"
  fi
  cd "$API"
  exec .venv/bin/uvicorn main:app --host 127.0.0.1 --port "${API_PORT:-8000}"
fi

while [ $# -gt 0 ]; do
  case "$1" in
    --clip) CLIP="$(realpath "$2")"; shift 2 ;;
    --reference) REFERENCE="$(realpath "$2")"; shift 2 ;;
    --lang) LANG_CODE="$2"; shift 2 ;;
    *)
      echo "unknown option: $1" >&2
      echo "Usage: bash infra/gpu-vm/setup.sh [--clip CLIP --reference REFERENCE [--lang LANG]]" >&2
      echo "       bash infra/gpu-vm/setup.sh start" >&2
      exit 2
      ;;
  esac
done

mkdir -p "$REPORT_DIR"
SUMMARY="$REPORT_DIR/summary.md"
printf '# GPU host report\n\nStarted %s on %s\n\n| Step | Result | Log |\n|---|---|---|\n' \
  "$(date -u +%FT%TZ)" "$(hostname)" > "$SUMMARY"

record() { printf '| %s | %s | %s |\n' "$1" "$2" "$3" >> "$SUMMARY"; }

# Setup step: log to a file, stop the script on failure.
setup_step() {
  local name="$1"; shift
  local log="$REPORT_DIR/$name.log"
  echo "== $name"
  if "$@" > "$log" 2>&1; then
    record "$name" ok "$name.log"
  else
    record "$name" "FAILED (setup stopped)" "$name.log"
    echo "setup step $name failed; see $log" >&2
    tail -n 30 "$log" >&2
    exit 1
  fi
}

# Verify step: log to a file, keep going on failure.
verify_step() {
  local name="$1"; shift
  local log="$REPORT_DIR/$name.log"
  echo "== $name"
  if "$@" > "$log" 2>&1; then
    record "$name" ok "$name.log"
  else
    record "$name" "FAILED (exit $?)" "$name.log"
  fi
}

check_driver() {
  nvidia-smi
  local version
  version="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1)"
  echo "driver $version"
  [ "${version%%.*}" -ge "$MIN_DRIVER" ] || { echo "driver older than R$MIN_DRIVER"; return 1; }
}

system_packages() {
  if ! command -v ffmpeg >/dev/null || ! command -v git >/dev/null || ! command -v gcc >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y git ffmpeg build-essential
  fi
  if ! command -v uv >/dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
  fi
  command -v uv || ls "$HOME/.local/bin/uv"
}

api_env() {
  cd "$API"
  [ -x .venv/bin/python ] || uv venv --python 3.11 .venv
  uv pip install --python .venv/bin/python -r requirements.lock
  uv pip install --python .venv/bin/python pip setuptools wheel
  .venv/bin/pip install --no-build-isolation chumpy==0.70
  .venv/bin/pip install -r requirements-model.txt
  .venv/bin/pip install --no-deps -r requirements-model-git.txt
  .venv/bin/python -c "import nltk; nltk.download('averaged_perceptron_tagger_eng'); nltk.download('cmudict')"
}

tbdub_env() {
  cd "$API"
  [ -x "$TBDUB_VENV/bin/python" ] || uv venv --python 3.10 "$TBDUB_VENV"
  # The cu128 index also serves common packages at other versions; every pin
  # is exact, so let uv pick each pinned version from whichever index has it.
  uv pip install --python "$TBDUB_VENV/bin/python" --index-strategy unsafe-best-match -r requirements-tbdub.txt
  "$TBDUB_VENV/bin/python" -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"
}

models() {
  cd "$API"
  sudo mkdir -p "$HF_HOME"
  sudo chown "$USER" "$HF_HOME"
  .venv/bin/python scripts/setup_models.py --lipsync-model tbdub-v1.1-student
}

preflight() {
  cd "$API"
  .venv/bin/python scripts/gpu_preflight.py --clip "$CLIP" --reference "$REFERENCE" --lang "$LANG_CODE" --lipsync-model "$@"
}

live_test() {
  cd "$API"
  DUBBING_TEST_SOURCE="$CLIP" DUBBING_TEST_REFERENCE="$REFERENCE" RUN_LIVE_B2_TESTS=1 \
    DUBBING_TEST_LIPSYNC_MODEL="$1" .venv/bin/python -m pytest live_tests/test_dubbing_e2e.py -m 'live and gpu' -s
}

export PATH="$HOME/.local/bin:$PATH" HF_HOME TBDUB_PYTHON="$TBDUB_VENV/bin/python"

setup_step 01-driver check_driver
setup_step 02-system-packages system_packages
setup_step 03-api-env api_env
setup_step 04-tbdub-env tbdub_env
setup_step 05-models models

if [ -z "$CLIP" ] || [ -z "$REFERENCE" ]; then
  record verify "skipped (no --clip/--reference)" "-"
  echo "Setup done. Summary: $SUMMARY"
  exit 0
fi

env_loaded=1
load_env_file || env_loaded=0

TBDUB_CPU_OFFLOAD=1 verify_step 06-preflight-tbdub preflight tbdub-v1.1-student
verify_step 07-preflight-tbdub-resident preflight tbdub-v1.1-student --limit-gib 46
verify_step 08-preflight-musetalk preflight musetalk-1.5
if [ "$env_loaded" = 1 ]; then
  verify_step 09-live-b2-tbdub live_test tbdub-v1.1-student
  verify_step 10-live-b2-musetalk live_test musetalk-1.5
else
  record live-b2 "skipped (no repository-root env file with B2 credentials)" "-"
fi

{
  printf '\nFinished %s\n\n## Preflight tables\n' "$(date -u +%FT%TZ)"
  for f in "$REPORT_DIR"/0[678]-preflight-*.log; do
    printf '\n### %s\n\n' "$(basename "$f" .log)"
    grep -E '^\|' "$f" || echo "(no table; see log)"
  done
  printf '\n## Versions\n\n```\n'
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
  "$API/.venv/bin/python" -c "import torch; print('api torch', torch.__version__)"
  "$TBDUB_PYTHON" -c "import torch; print('tbdub torch', torch.__version__)"
  printf '```\n'
} >> "$SUMMARY"

echo "Done. Summary: $SUMMARY"
