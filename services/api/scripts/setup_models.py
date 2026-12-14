"""Download the pinned models and optional TBDub assets onto the GPU host.

    pnpm models:setup                 # includes MuseTalk
    pnpm models:setup -- --lipsync-model tbdub-v1.1-student
    pnpm models:setup -- --dry-run    # print the plan, download nothing
    pnpm models:setup -- --skip-lipsync
    pnpm models:setup -- --translator m2m100-1.2b   # one translator only

- MuseTalk is cloned from github.com/TMElyralab/MuseTalk at the pinned commit
  into services/api/.vendor/MuseTalk (gitignored). Its download_weights.sh is
  never run: it pulls from a third-party mirror and fetches the face parser.
- Every Hugging Face file is fetched with hf_hub_download/snapshot_download at
  the 40-hex revision in app/config/models.py. HF_ENDPOINT mirrors are refused.
- MeloTTS text-frontend BERTs are snapshotted at their pins and the cache's
  refs/main is pointed at that commit, so MeloTTS (which cannot pass a
  revision) loads the pin with the Hub offline.
- MediaPipe's face_landmarker.task is verified against its SHA-256.
- S3FD weights land in the torch hub cache, checked against the hash prefix
  in their file name.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(API_ROOT.parents[1] / ".env")

from app.config.models import (  # noqa: E402
    REGISTRY,
    S3FD_SHA256_PREFIX,
    S3FD_WEIGHTS_URL,
    TRANSLATORS,
    ModelSpec,
)
from app.repo import model_cache  # noqa: E402
from app.repo.lipsync_tbdub import checkpoint_files  # noqa: E402
from app.types.dubbing import MUSETALK_MODEL, TBDUB_MODEL  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("setup_models")

# Where MuseTalk expects each weight, relative to .vendor/MuseTalk/models.
MUSETALK_LAYOUT = {
    MUSETALK_MODEL: "",
    "sd-vae-ft-mse": "sd-vae",
    "whisper-tiny": "whisper",
    "dwpose": "dwpose",
}
LIPSYNC_IDS = {*MUSETALK_LAYOUT, "musetalk-code", "s3fd", "mediapipe-face-landmarker"}
WEIGHT_FILES = ("model.safetensors", "pytorch_model.bin")


def run(cmd: list[str], cwd: Path | None = None) -> str:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def clone_vendor(spec: ModelSpec, target: Path, dry: bool) -> None:
    log.info("code   %-28s %s@%s -> %s", spec.id, spec.repo, spec.revision[:12], target)
    if dry:
        return
    if not (target / ".git").is_dir():
        target.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--filter=blob:none", "--no-checkout", spec.source, str(target)])
    run(["git", "fetch", "--depth", "1", "origin", spec.revision], cwd=target)
    run(["git", "checkout", "--detach", spec.revision], cwd=target)
    head = run(["git", "rev-parse", "HEAD"], cwd=target)
    if head != spec.revision:
        raise SystemExit(f"{spec.id} HEAD {head} != pinned {spec.revision}")


def transformer_patterns(spec: ModelSpec) -> list[str]:
    """Tokenizer/config files plus ONE weight format (safetensors if present)."""
    from huggingface_hub import HfApi

    files = HfApi().list_repo_files(spec.repo, revision=spec.revision)
    weights = [f for f in files if f.endswith(".safetensors")] or [
        f for f in files if f.startswith("pytorch_model") and f.endswith((".bin", ".json"))
    ]
    small = [f for f in files if f.endswith((".json", ".txt", ".model", "vocab.txt"))
             and not f.startswith(("flax_", "tf_"))]
    return sorted(set(small + weights))


def fetch_hf(spec: ModelSpec, dry: bool) -> None:
    if not dry:  # huggingface_hub ships with requirements-model.txt only
        from huggingface_hub import hf_hub_download, snapshot_download

    if spec.id in MUSETALK_LAYOUT:
        local = model_cache.MUSETALK_DIR / "models" / MUSETALK_LAYOUT[spec.id]
        log.info("weight %-28s %s@%s -> %s", spec.id, spec.repo, spec.revision[:12], local)
        if not dry:
            for name in spec.files:
                hf_hub_download(spec.repo, name, revision=spec.revision, local_dir=str(local))
        return
    if spec.files:
        log.info("weight %-28s %s@%s (%d files)", spec.id, spec.repo, spec.revision[:12],
                 len(spec.files))
        if not dry:
            for name in spec.files:
                hf_hub_download(spec.repo, name, revision=spec.revision)
        return
    log.info("weight %-28s %s@%s (snapshot)", spec.id, spec.repo, spec.revision[:12])
    if dry:
        return
    snapshot_download(spec.repo, revision=spec.revision, allow_patterns=transformer_patterns(spec))
    if spec.role == "text-frontend":
        ref = model_cache.pin_refs_main(spec)
        log.info("       pinned %s -> %s", ref, spec.revision[:12])


def setup_tbdub(spec: ModelSpec, dry: bool) -> None:
    clone_vendor(spec, model_cache.TBDUB_DIR, dry)
    for asset, target in checkpoint_files(model_cache.TBDUB_DIR / "checkpoints"):
        log.info("weight %-28s %s -> %s", asset.id, asset.revision[:12], target)
        if dry:
            continue
        if asset.kind == "url":
            source = model_cache.url_asset(asset)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            target.symlink_to(source.resolve())
        else:
            from huggingface_hub import hf_hub_download

            hf_hub_download(asset.repo, target.name, revision=asset.revision,
                            local_dir=str(target.parent))


def fetch_s3fd(dry: bool) -> None:
    hub = Path(os.environ.get("TORCH_HOME") or Path.home() / ".cache" / "torch") / "hub"
    target = hub / "checkpoints" / S3FD_WEIGHTS_URL.rsplit("/", 1)[-1]
    log.info("weight %-28s %s -> %s", "s3fd", S3FD_WEIGHTS_URL, target)
    if dry:
        return
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(S3FD_WEIGHTS_URL, timeout=120) as r, open(target, "wb") as f:
            shutil.copyfileobj(r, f)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if not digest.startswith(S3FD_SHA256_PREFIX):
        target.unlink()
        raise SystemExit(f"s3fd sha256 {digest[:12]} does not start with {S3FD_SHA256_PREFIX}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="print the plan only")
    parser.add_argument("--skip-lipsync", action="store_true",
                        help="skip all lip-sync models (audio-only dubs)")
    parser.add_argument("--lipsync-model", choices=[MUSETALK_MODEL, TBDUB_MODEL],
                        help="opt in to TBDub downloads alongside MuseTalk")
    parser.add_argument("--translator", choices=[*TRANSLATORS, "all"], default="all",
                        help="download only this translator (default: both)")
    args = parser.parse_args()
    model_cache.check_hf_endpoint()

    tbdub_assets = {spec.id for spec, _ in checkpoint_files(model_cache.TBDUB_DIR)
                    if spec.kind == "hf"}
    # The MuseTalk checkout first: its weights are downloaded into it.
    for spec in sorted(REGISTRY, key=lambda s: s.id != "musetalk-code"):
        if args.skip_lipsync and spec.id in LIPSYNC_IDS:
            continue
        if spec.stage == "translate" and args.translator not in ("all", spec.id):
            continue
        if spec.id in tbdub_assets:
            continue
        if spec.id == "tbdub-code":
            if not args.skip_lipsync and args.lipsync_model == TBDUB_MODEL:
                setup_tbdub(spec, args.dry_run)
        elif spec.id == "musetalk-code":
            clone_vendor(spec, model_cache.MUSETALK_DIR, args.dry_run)
        elif spec.kind == "hf":
            fetch_hf(spec, args.dry_run)
        elif spec.kind == "url":
            log.info("asset  %-28s sha256 %s…", spec.id, spec.sha256[:12])
            if not args.dry_run:
                model_cache.url_asset(spec)
        elif spec.id == "s3fd":
            fetch_s3fd(args.dry_run)
        else:
            log.info("code   %-28s pip: requirements-model-git.txt (%s)", spec.id,
                     spec.revision[:12])
    log.info("done%s", " (dry run)" if args.dry_run else "")
    if not args.dry_run and not args.skip_lipsync:
        unet = model_cache.MUSETALK_DIR / "models" / "musetalkV15" / "unet.pth"
        if not unet.exists():
            raise SystemExit(f"MuseTalk weights missing at {unet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
