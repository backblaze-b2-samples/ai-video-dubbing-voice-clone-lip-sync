"""Exercise the child process boundary without CUDA or model weights."""

import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.repo import lipsync_tbdub as tbdub
from app.repo import media_ffmpeg as media
from tests.fakes import wav_bytes


@pytest.fixture
def installed(tmp_path, monkeypatch):
    python = tmp_path / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.symlink_to("/bin/sh")
    code = tmp_path / "vendor" / "TBDub"
    code.mkdir(parents=True)
    (code / "inference.py").touch()
    checkpoints = tmp_path / "checkpoints"
    for _, path in tbdub.checkpoint_files(checkpoints):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fake weight")
    monkeypatch.setattr(tbdub.sys, "platform", "linux")
    monkeypatch.setattr(tbdub.shutil, "which", lambda cmd, **_options: f"/bin/{cmd}")
    monkeypatch.setattr(tbdub, "_probe_runtime", lambda _python: None)
    return tbdub.TBDubLipSync(str(python), code=code, checkpoints=checkpoints)


def test_availability_checks_interpreter_assets_and_runtime(installed, monkeypatch):
    assert installed.unavailable_reason() is None
    monkeypatch.setattr(tbdub, "_probe_runtime", lambda _python: "TBDub needs CUDA 12.8.")
    assert "CUDA 12.8" in installed.unavailable_reason()
    (installed.checkpoints / "tbdub_student.safetensors").unlink()
    assert "setup_models.py --lipsync-model tbdub-v1.1-student" in installed.unavailable_reason()
    installed.python.unlink()
    assert "TBDUB_PYTHON" in installed.unavailable_reason()


def test_runtime_probe_checks_python_and_cuda_in_child(installed, monkeypatch):
    monkeypatch.undo()
    def run(args, **options):
        assert args[:2] == [str(installed.python), "-I"]
        assert "sys.version_info[:2] == (3, 10)" in args[-1]
        assert "torch.version.cuda" in args[-1]
        assert "torch.cuda.is_available()" in args[-1]
        assert options["timeout"] > 0
        return SimpleNamespace(returncode=1)
    monkeypatch.setattr(tbdub.subprocess, "run", run)
    assert "CUDA 12.8" in tbdub._probe_runtime(installed.python)


@pytest.mark.parametrize("offload", [False, True])
def test_exact_subprocess_arguments(installed, tmp_path, monkeypatch, offload):
    monkeypatch.chdir(tmp_path)
    installed.cpu_offload = offload
    source = media.make_test_clip(tmp_path / "source.mp4", seconds=1)
    video = installed.prepare_video(source, tmp_path / "source-25fps.mp4")
    assert media.probe(video).fps == 25
    audio = tmp_path / "dubbed.wav"
    audio.write_bytes(wav_bytes(1, 24000))
    scratch = tmp_path / "es-tbdub"
    output = scratch / "clip_tbdub.mp4"

    def run(args, **kwargs):
        assert args == [
            str(installed.python), str(installed.code / "inference.py"),
            "--video", str(video), "--audio", str(audio),
            "--checkpoint-dir", str(installed.checkpoints), "--inference-mode", "student",
            "--num-student-steps", "2", "--sigma-shift", "1.0",
            "--motion-from-latents", "--seed", "42", "--sample-name", "clip",
            "--output-dir", str(scratch),
        ] + (["--cpu-offload"] if offload else [])
        assert kwargs["cwd"] == installed.code
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        assert kwargs["env"]["TMPDIR"] == str(scratch)
        assert kwargs["start_new_session"] is True
        output.write_bytes(b"fake rendered video")
        return SimpleNamespace(wait=lambda timeout: 0)

    monkeypatch.setattr(tbdub, "subprocess", SimpleNamespace(
        Popen=run, DEVNULL=subprocess.DEVNULL, STDOUT=subprocess.STDOUT,
    ))
    assert installed.render(Path(video.name), Path(audio.name), Path(scratch.name)) == output


@pytest.mark.parametrize("failure", ["timeout", "missing output", "missing interpreter"])
def test_render_failures(installed, tmp_path, monkeypatch, failure):
    scratch = tmp_path / "es-tbdub"
    scratch.mkdir()
    (scratch / "clip_tbdub.mp4").write_bytes(b"stale output")
    monkeypatch.setattr(tbdub, "_validate_duration", lambda *_args: None)
    if failure == "missing interpreter":
        installed.python.unlink()
        with pytest.raises(RuntimeError, match="TBDUB_PYTHON"):
            installed.render(tmp_path / "source.mp4", tmp_path / "dub.wav", scratch)
        return

    def wait(timeout=None):
        if failure == "timeout" and timeout is not None:
            raise subprocess.TimeoutExpired("inference.py", timeout)
        return 0

    killed = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: killed.append((pid, sig)))
    monkeypatch.setattr(tbdub.subprocess, "Popen", lambda *_args, **_kw: SimpleNamespace(
        pid=100, wait=wait,
    ))
    with pytest.raises(RuntimeError, match="timed out" if failure == "timeout" else "produced no"):
        installed.render(tmp_path / "source.mp4", tmp_path / "dub.wav", scratch)
    assert bool(killed) == (failure == "timeout")


def test_rejects_audio_that_would_repeat_source_frames(installed, tmp_path):
    video = media.make_test_clip(tmp_path / "source.mp4", seconds=1)
    audio = tmp_path / "dubbed.wav"
    audio.write_bytes(wav_bytes(2, 24000))
    with pytest.raises(RuntimeError, match="duration"):
        installed.render(video, audio, tmp_path / "es-tbdub")
