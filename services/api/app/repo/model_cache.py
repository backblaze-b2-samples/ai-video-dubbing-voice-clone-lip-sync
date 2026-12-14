"""Pinned model downloads, the mirror guard, and the local vendor tree.

Every download goes through here with the registry's revision, so nothing
loads from a moving branch. `HF_ENDPOINT` pointing anywhere other than
https://huggingface.co is refused before any network call.
"""

import contextlib
import hashlib
import importlib
import os
import shutil
import sys
import urllib.request
from pathlib import Path

from app.config.models import ModelSpec

HF_OFFICIAL = "https://huggingface.co"
API_ROOT = Path(__file__).resolve().parents[2]
VENDOR_DIR = API_ROOT / ".vendor"
MUSETALK_DIR = VENDOR_DIR / "MuseTalk"
TBDUB_DIR = VENDOR_DIR / "TBDub"


class ModelSourceError(RuntimeError):
    """A model would come from somewhere other than its pinned source."""


class ModelStackMissing(RuntimeError):
    """The optional model stack (requirements-model.txt) is not installed."""


def import_or_explain(module: str):
    """Import a model library, or explain how to install the model stack.

    The default dev setup and CI install no ML libraries, so a job run there
    stops at its first model stage with this message on the stage record
    instead of a bare ModuleNotFoundError.
    """
    try:
        return importlib.import_module(module)
    except ImportError as e:
        raise ModelStackMissing(
            f"{module} is not installed. Model stages need the model stack: install "
            "services/api/requirements-model.txt and requirements-model-git.txt, then run "
            "scripts/setup_models.py (README: 'Run the models')."
        ) from e


def check_hf_endpoint(value: str | None = None) -> None:
    endpoint = os.environ.get("HF_ENDPOINT", "") if value is None else value
    if endpoint and endpoint.rstrip("/") != HF_OFFICIAL:
        raise ModelSourceError(
            f"HF_ENDPOINT is set to {endpoint!r}. This app only loads models from "
            f"{HF_OFFICIAL}; unset HF_ENDPOINT (no mirrors) and retry."
        )


def _require_hf(spec: ModelSpec) -> None:
    if spec.kind != "hf":
        raise ValueError(f"{spec.id} is not a Hugging Face model")
    check_hf_endpoint()


def hf_file(spec: ModelSpec, filename: str) -> str:
    """Local path of one pinned file, downloaded on first use."""
    _require_hf(spec)
    from huggingface_hub import hf_hub_download

    return hf_hub_download(spec.repo, filename, revision=spec.revision)


def hf_snapshot(spec: ModelSpec) -> str:
    """Local directory of a pinned repo snapshot (only `spec.files` if listed)."""
    _require_hf(spec)
    from huggingface_hub import snapshot_download

    patterns = list(spec.files) or None
    return snapshot_download(spec.repo, revision=spec.revision, allow_patterns=patterns)


def pin_refs_main(spec: ModelSpec) -> Path:
    """Point the cache's `refs/main` at the pinned commit.

    MeloTTS calls `from_pretrained(<id>)` with no revision. With the Hub
    offline (see `hub_offline`) that resolves `refs/main` in the local cache,
    so writing the pinned SHA there makes the un-pinnable call load the pin.
    """
    from huggingface_hub import constants

    ref = Path(constants.HF_HUB_CACHE) / f"models--{spec.repo.replace('/', '--')}" / "refs" / "main"
    ref.parent.mkdir(parents=True, exist_ok=True)
    ref.write_text(spec.revision)
    return ref


@contextlib.contextmanager
def hub_offline():
    """Force Hub-offline resolution for third-party code that cannot pin."""
    import huggingface_hub.constants as hf_constants

    previous_env = os.environ.get("HF_HUB_OFFLINE")
    previous_const = hf_constants.HF_HUB_OFFLINE
    os.environ["HF_HUB_OFFLINE"] = "1"
    hf_constants.HF_HUB_OFFLINE = True
    try:
        yield
    finally:
        hf_constants.HF_HUB_OFFLINE = previous_const
        if previous_env is None:
            os.environ.pop("HF_HUB_OFFLINE", None)
        else:
            os.environ["HF_HUB_OFFLINE"] = previous_env


def assets_dir() -> Path:
    base = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
    return base / "b2-dubbing-assets"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def url_asset(spec: ModelSpec, download: bool = True) -> Path:
    """A sha256-pinned file published only at a URL; verified on every call."""
    if spec.kind != "url" or not spec.sha256:
        raise ModelSourceError(f"{spec.id} is not a sha256-pinned URL asset")
    target = assets_dir() / spec.id / spec.files[0]
    if not target.exists():
        if not download:
            raise FileNotFoundError(f"{target} missing; run `pnpm models:setup`")
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        with urllib.request.urlopen(spec.source, timeout=60) as resp, open(partial, "wb") as out:
            shutil.copyfileobj(resp, out)
        partial.replace(target)
    actual = sha256_of(target)
    if actual != spec.sha256:
        target.unlink(missing_ok=True)
        raise ModelSourceError(f"{spec.id}: sha256 {actual} != pinned {spec.sha256}")
    return target


def musetalk_on_path() -> Path:
    """Make the vendored MuseTalk checkout importable."""
    if not (MUSETALK_DIR / "musetalk").is_dir():
        raise ModelSourceError(
            f"MuseTalk code not found at {MUSETALK_DIR}; run `pnpm models:setup` on the GPU host"
        )
    for path in (MUSETALK_DIR, MUSETALK_DIR / "musetalk" / "utils"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    return MUSETALK_DIR


@contextlib.contextmanager
def working_dir(path: Path):
    """MuseTalk resolves config paths relative to its checkout at import."""
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)
