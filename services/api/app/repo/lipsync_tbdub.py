"""Run the pinned TBDub Student CLI in its own CUDA Python environment."""

import os
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import suppress
from pathlib import Path

from app.config.models import ModelSpec, get_model
from app.repo import media_ffmpeg as media
from app.repo.model_cache import TBDUB_DIR
from app.types.dubbing import TBDUB_MODEL

FPS = 25
PROBE_TIMEOUT_SECONDS = 30
RENDER_TIMEOUT_SECONDS = 1800
SETUP_COMMAND = "scripts/setup_models.py --lipsync-model tbdub-v1.1-student"
RUNTIME_HELP = "Set TBDUB_PYTHON to the dedicated Python 3.10 venv's bin/python."
CHECKPOINT_LAYOUT = {
    TBDUB_MODEL: "",
    "tbdub-wan-vae": "",
    "tbdub-hubert-large": "hubert-large-ll60k",
    "mediapipe-face-landmarker": "",
}


def checkpoint_files(root: Path) -> Iterator[tuple[ModelSpec, Path]]:
    for model_id, directory in CHECKPOINT_LAYOUT.items():
        spec = get_model(model_id)
        for filename in spec.files:
            yield spec, root / directory / filename


def _child_env(python: Path) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env["PATH"] = os.pathsep.join((str(python.parent), env.get("PATH", os.defpath)))
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    return env


def _probe_runtime(python: Path) -> str | None:
    # Keep imports and CUDA detection in the child. The API uses another Torch.
    probe = """
import sys
from shutil import which
assert sys.version_info[:2] == (3, 10)
import torch
import torchvision
import diffusers
import transformers
import cv2
import mediapipe
assert torch.version.cuda == "12.8" and torch.cuda.is_available()
assert which("ffmpeg")
"""
    try:
        result = subprocess.run([str(python), "-I", "-c", probe], env=_child_env(python),
                                capture_output=True, timeout=PROBE_TIMEOUT_SECONDS, check=False)
        if result.returncode == 0:
            return None
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "TBDub needs a working Python 3.10 venv, CUDA 12.8, and system FFmpeg. " + RUNTIME_HELP


def _validate_duration(video: Path, audio: Path) -> None:
    audio_seconds = media.wav_duration(audio)
    video_seconds = media.probe(video).duration_s
    # Allow one frame of resampling and the probe's centisecond rounding.
    if abs(audio_seconds - video_seconds) > 1 / FPS + 0.01:
        raise RuntimeError(
            f"TBDub input duration mismatch: video {video_seconds:.2f}s, "
            f"dubbed audio {audio_seconds:.2f}s. Use a source with aligned audio and video."
        )


class TBDubLipSync:
    model_id = TBDUB_MODEL

    def __init__(self, interpreter: str, cpu_offload: bool = False, *,
                 code: Path = TBDUB_DIR, checkpoints: Path | None = None):
        # Keep the venv's symlink path. Resolving it can select the base Python.
        self.python = Path(interpreter).expanduser().absolute() if interpreter else None
        self.cpu_offload = cpu_offload
        self.code = code.resolve()
        self.checkpoints = (checkpoints or code / "checkpoints").resolve()

    def unavailable_reason(self) -> str | None:
        if sys.platform != "linux":
            return "TBDub requires Linux with a CUDA 12.8-compatible GPU."
        if self.python is None or not self.python.is_file() or not os.access(self.python, os.X_OK):
            return RUNTIME_HELP
        if not shutil.which("ffmpeg", path=_child_env(self.python)["PATH"]):
            return "Install system FFmpeg and make it available on PATH."
        if not (self.code / "inference.py").is_file():
            return f"TBDub code is missing. Run {SETUP_COMMAND}."
        for _, path in checkpoint_files(self.checkpoints):
            if not path.is_file() or path.stat().st_size == 0:
                return f"TBDub weights are missing. Run {SETUP_COMMAND}."
        return _probe_runtime(self.python)

    def prepare_video(self, video: Path, output: Path) -> Path:
        return media.normalize_video(video, output, fps=FPS)

    def render(self, video: Path, audio: Path, scratch: Path, *,
               on_start: Callable[[int], None] | None = None) -> Path:
        if self.python is None or not self.python.is_file() or not os.access(self.python, os.X_OK):
            raise RuntimeError(RUNTIME_HELP)
        video, audio, scratch = video.resolve(), audio.resolve(), scratch.resolve()
        _validate_duration(video, audio)
        scratch.mkdir(parents=True, exist_ok=True)
        output = scratch / "clip_tbdub.mp4"
        output.unlink(missing_ok=True)
        args = [
            str(self.python), str(self.code / "inference.py"),
            "--video", str(video), "--audio", str(audio),
            "--checkpoint-dir", str(self.checkpoints),
            "--inference-mode", "student", "--num-student-steps", "2",
            "--sigma-shift", "1.0", "--motion-from-latents", "--seed", "42",
            "--sample-name", "clip", "--output-dir", str(scratch),
        ]
        if self.cpu_offload:
            args.append("--cpu-offload")

        log = scratch / "inference.log"
        with log.open("wb") as stream:
            try:
                child = subprocess.Popen(
                    args, cwd=self.code, env={**_child_env(self.python), "TMPDIR": str(scratch)},
                    stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            except OSError as exc:
                raise RuntimeError(f"Could not start TBDub. {RUNTIME_HELP}") from exc
            try:
                if on_start is not None:
                    on_start(child.pid)
                status = child.wait(timeout=RENDER_TIMEOUT_SECONDS)
            except BaseException as exc:
                # The upstream CLI can spawn a separate MediaPipe process.
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
                if isinstance(exc, subprocess.TimeoutExpired):
                    raise RuntimeError(f"TBDub timed out after {RENDER_TIMEOUT_SECONDS}s.") from exc
                raise
        if status:
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 2000))
                tail = stream.read().decode(errors="replace").strip().splitlines()
            detail = tail[-1][:240] if tail else "No error details from the child process."
            raise RuntimeError(f"TBDub inference failed (exit {status}): {detail}")
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError("TBDub produced no output video. Check the input clip and runtime.")
        return output
