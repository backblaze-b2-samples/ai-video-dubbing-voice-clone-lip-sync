"""ffmpeg adapter: probe, audio extract, segment time-fit, track assembly, mux.

The binary comes from `imageio-ffmpeg` (a static build with libx264 and AAC),
falling back to `ffmpeg` on PATH, so there is no system prerequisite for the
API. No ffprobe is needed: probing parses `ffmpeg -i`, and container tags are
read back with the `ffmetadata` muxer.
"""

import array
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

TEMPO_MIN = 0.8
TEMPO_MAX = 1.25
SPEECH_RATE = 24000


class MediaToolError(RuntimeError):
    """ffmpeg is missing or refused the input."""


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        found = shutil.which("ffmpeg")
        if not found:
            raise MediaToolError("ffmpeg not found: install imageio-ffmpeg or ffmpeg") from None
        return found


def _run(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostdin", *args],
                          capture_output=True, text=True, check=False)
    if check and proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-6:])
        raise MediaToolError(f"ffmpeg failed ({proc.returncode}): {tail}")
    return proc


@dataclass
class MediaInfo:
    duration_s: float
    fps: float
    width: int
    height: int
    has_video: bool
    has_audio: bool


def probe(path: str | Path) -> MediaInfo:
    err = _run(["-i", str(path)], check=False).stderr
    dur = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if not dur:
        raise MediaToolError(f"not a readable media file: {Path(path).name}")
    h, m, s = dur.groups()
    video = re.search(r"Stream #.*Video:.*?(\d{2,5})x(\d{2,5})", err)
    fps = re.search(r"(\d+(?:\.\d+)?) fps", err)
    return MediaInfo(
        duration_s=int(h) * 3600 + int(m) * 60 + float(s),
        fps=float(fps.group(1)) if fps else 0.0,
        width=int(video.group(1)) if video else 0,
        height=int(video.group(2)) if video else 0,
        has_video=video is not None,
        has_audio=re.search(r"Stream #.*Audio:", err) is not None,
    )


def normalize_video(src: Path, dst: Path, *, fps: int) -> Path:
    """Resample the first video stream to a constant frame rate without audio."""
    _run(["-y", "-i", str(src), "-map", "0:v:0", "-an", "-vf", f"fps={fps}",
          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(dst)])
    return dst


def extract_audio(src: str | Path, dst: str | Path, sample_rate: int = 16000) -> Path:
    """Mono 16-bit PCM WAV (16 kHz for Whisper by default)."""
    _run(["-y", "-i", str(src), "-vn", "-ac", "1", "-ar", str(sample_rate),
          "-c:a", "pcm_s16le", str(dst)])
    return Path(dst)


def to_wav(src: str | Path, dst: str | Path, sample_rate: int = SPEECH_RATE) -> Path:
    return extract_audio(src, dst, sample_rate)


def wav_duration(path: str | Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def tempo_for(actual_s: float, target_s: float) -> float:
    """atempo factor that brings `actual_s` toward `target_s`, clamped to
    0.8..1.25 so speech never sounds chipmunked or dragged. >1 speeds up."""
    if target_s <= 0 or actual_s <= 0:
        return 1.0
    return max(TEMPO_MIN, min(TEMPO_MAX, actual_s / target_s))


@dataclass
class FitResult:
    tempo: float
    actual_s: float
    target_s: float
    trimmed: bool


def time_fit(src: str | Path, target_s: float, dst: str | Path,
             sample_rate: int = SPEECH_RATE) -> FitResult:
    """Stretch a synthesized segment into its slot: atempo within the clamp,
    then pad with silence or trim to exactly `target_s`."""
    actual = wav_duration(src)
    tempo = tempo_for(actual, target_s)
    _run(["-y", "-i", str(src), "-filter:a", f"atempo={tempo:.4f},apad",
          "-t", f"{target_s:.3f}", "-ac", "1", "-ar", str(sample_rate),
          "-c:a", "pcm_s16le", str(dst)])
    return FitResult(tempo=tempo, actual_s=actual, target_s=target_s,
                     trimmed=actual / tempo > target_s + 1e-3)


def assemble_track(placements: list[tuple[float, Path]], total_s: float, dst: str | Path,
                   sample_rate: int = SPEECH_RATE) -> Path:
    """Lay fitted 16-bit mono segments onto silence at their start times."""
    total = round(total_s * sample_rate)
    track = array.array("h", bytes(2 * total))
    for start_s, path in placements:
        with wave.open(str(path), "rb") as w:
            if w.getsampwidth() != 2 or w.getnchannels() != 1 or w.getframerate() != sample_rate:
                raise MediaToolError(f"{path.name}: expected 16-bit mono {sample_rate} Hz")
            samples = array.array("h", w.readframes(w.getnframes()))
        offset = round(start_s * sample_rate)
        end = min(total, offset + len(samples))
        if offset < end:
            track[offset:end] = samples[: end - offset]
    with wave.open(str(dst), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes(track.tobytes())
    return Path(dst)


def _tag_args(tags: dict[str, str]) -> list[str]:
    args = ["-movflags", "+faststart+use_metadata_tags"]
    for key, value in tags.items():
        args += ["-metadata", f"{key}={value}"]
    return args


def mux(video: str | Path, audio: str | Path, dst: str | Path, tags: dict[str, str],
        duration_s: float | None = None) -> Path:
    """Replace the video's audio with `audio`; copy the video stream."""
    args = ["-y", "-i", str(video), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    if duration_s:
        args += ["-t", f"{duration_s:.3f}"]
    _run([*args, *_tag_args(tags), str(dst)])
    return Path(dst)


def extract_frames(video: str | Path, frames_dir: str | Path, fps: float | None = None) -> int:
    """Decode to `%08d.png`, resampled to `fps` when given."""
    out = Path(frames_dir)
    out.mkdir(parents=True, exist_ok=True)
    rate = ["-vf", f"fps={fps}"] if fps else ["-vsync", "0"]
    _run(["-y", "-i", str(video), *rate, str(out / "%08d.png")])
    return len(list(out.glob("*.png")))


def encode_frames(frames_dir: str | Path, fps: float, audio: str | Path, dst: str | Path,
                  tags: dict[str, str]) -> Path:
    """Frames (`%08d.png`) + audio -> H.264/AAC MP4 with the given tags."""
    _run(["-y", "-framerate", f"{fps:.3f}", "-i", str(Path(frames_dir) / "%08d.png"),
          "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264",
          "-pix_fmt", "yuv420p", "-crf", "18", "-c:a", "aac", "-b:a", "192k", "-shortest",
          *_tag_args(tags), str(dst)])
    return Path(dst)


def split_wav(src: str | Path, out_dir: str | Path, seconds: float = 10.0,
              sample_rate: int = 22050) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    _run(["-y", "-i", str(src), "-ac", "1", "-ar", str(sample_rate), "-f", "segment",
          "-segment_time", f"{seconds}", "-c:a", "pcm_s16le", str(out / "part%03d.wav")])
    return sorted(p for p in out.glob("part*.wav") if wav_duration(p) >= 0.5)


def read_container_tags(path: str | Path) -> dict[str, str]:
    """Global container tags, as the `ffmetadata` muxer reports them."""
    proc = _run(["-i", str(path), "-f", "ffmetadata", "-"])
    tags: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if line.startswith("["):
            break  # stream/chapter sections follow the global block
        if not line or line.startswith(";") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        tags[key.strip().lower()] = value.strip()
    return tags


def make_test_clip(dst: str | Path, seconds: float = 1.0, size: str = "64x64",
                   rate: int = 10) -> Path:
    """Tiny synthetic MP4 (test pattern + tone) for tests and smoke checks."""
    _run(["-y", "-f", "lavfi", "-i", f"testsrc=size={size}:rate={rate}",
          "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000", "-t", f"{seconds}",
          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(dst)])
    return Path(dst)
