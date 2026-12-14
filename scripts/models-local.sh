#!/bin/sh
# Run the model stack on this machine, without a GPU host.
#
#   sh scripts/models-local.sh setup [--skip-lipsync]   (= pnpm models:setup:local)
#   sh scripts/models-local.sh dev                      (= pnpm dev:models)
#
# `setup` builds a Python 3.11 virtualenv outside the repository (MODELS_VENV,
# default ~/.venvs/dubbing-models), installs the API and the model stack into
# it, and downloads the pinned weights. It is safe to rerun: installed packages
# and cached weights are skipped. `dev` starts the web app and an API served
# from that virtualenv, through the same scripts/dev.sh as `pnpm dev`.
#
# requirements-model.txt lists a CUDA wheel index and OpenMMLab find-links that
# only serve Linux CUDA builds, so `setup` installs a filtered copy, then builds
# the OpenMMLab packages (lip sync only) from source against the installed
# torch. The compiler flag lets current Apple clang accept torch 2.0.1's headers.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API_DIR="$ROOT/services/api"
VENV="${MODELS_VENV:-$HOME/.venvs/dubbing-models}"
PY="$VENV/bin/python"
TRANSLATOR="${TRANSLATOR:-m2m100-1.2b}"
OPENMMLAB='^(mmengine|mmcv|mmdet|mmpose)=='

usage() {
  cat >&2 <<'EOF'
usage: sh scripts/models-local.sh setup [--skip-lipsync]
       sh scripts/models-local.sh dev

  setup   create the model virtualenv (MODELS_VENV, default ~/.venvs/dubbing-models),
          install the model stack and download the pinned weights
          --skip-lipsync  skip the OpenMMLab build and the lip sync weights
  dev     start the web app and an API that runs the models from that virtualenv
          (TRANSLATOR defaults to m2m100-1.2b)
EOF
  exit 2
}

die() {
  printf 'models-local: %s\n' "$1" >&2
  exit 1
}

setup() {
  skip_lipsync=0
  for arg in "$@"; do
    case "$arg" in
      --skip-lipsync) skip_lipsync=1 ;;
      --) ;; # some pnpm versions forward the separator itself
      *) usage ;;
    esac
  done

  command -v uv >/dev/null 2>&1 ||
    die "uv is required. Install it (https://docs.astral.sh/uv/getting-started/installation/), then rerun."

  if [ -x "$PY" ]; then
    "$PY" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 11))' ||
      die "$VENV is not a Python 3.11 virtualenv. Move it aside or set MODELS_VENV to another path."
    printf 'Reusing %s\n' "$VENV"
  else
    uv venv --python 3.11 "$VENV"
  fi

  req="$(mktemp "${TMPDIR:-/tmp}/dubbing-req-model.XXXXXX")"
  trap 'rm -f "$req"' EXIT
  grep -vE "^(--extra-index-url|--find-links)|$OPENMMLAB" \
    "$API_DIR/requirements-model.txt" >"$req"

  cd "$API_DIR"
  uv pip install --python "$PY" -r requirements.lock
  uv pip install --python "$PY" -r "$req"
  uv pip install --python "$PY" --no-deps -r requirements-model-git.txt

  if [ "$skip_lipsync" -eq 1 ]; then
    "$PY" scripts/setup_models.py --translator "$TRANSLATOR" --skip-lipsync
  else
    uv pip install --python "$PY" pip
    # Word splitting is intended: one argument per OpenMMLab pin.
    # shellcheck disable=SC2046
    CFLAGS=-Wno-invalid-specialization CXXFLAGS=-Wno-invalid-specialization MMCV_WITH_OPS=1 \
      uv pip install --python "$PY" --no-build-isolation -c "$req" \
      $(grep -E "$OPENMMLAB" requirements-model.txt)
    "$PY" scripts/setup_models.py --translator "$TRANSLATOR"
  fi

  printf '\nModel stack ready in %s. Start it with: pnpm dev:models\n' "$VENV"
}

dev() {
  [ "$#" -eq 0 ] || usage
  [ -x "$VENV/bin/uvicorn" ] ||
    die "no model virtualenv at $VENV. Run: pnpm models:setup:local"

  node "$ROOT/scripts/doctor.mjs"

  API_VENV="$VENV"
  export API_VENV TRANSLATOR
  printf '\nAPI runs the models from %s (TRANSLATOR=%s)\n' "$VENV" "$TRANSLATOR"
  exec sh "$ROOT/scripts/dev.sh"
}

[ "$#" -ge 1 ] || usage
command="$1"
shift
case "$command" in
  setup) setup "$@" ;;
  dev) dev "$@" ;;
  *) usage ;;
esac
