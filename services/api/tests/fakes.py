"""Test doubles: an in-memory object store and fake model adapters.

The fakes produce real artifacts (WAV files, an MP4 through real ffmpeg), so
the pipeline, the time-fit math and the AI-dubbed labels are exercised end to
end without a GPU, model weights or B2.
"""

import array
import math
import wave
from datetime import UTC, datetime
from pathlib import Path

from app.repo import dubbing_keys as keys
from app.repo import media_ffmpeg as media
from app.repo.dubbing_store import ObjectHead, sha256_bytes
from app.service.adapters import ModelAdapters
from app.service.container import build_services
from app.types import CreateSpeakerRequest


class InMemoryStore:
    def __init__(self):
        self.objects: dict[str, tuple[bytes, str, dict[str, str], datetime]] = {}
        self.calls: list[tuple[str, str]] = []

    def _put(self, key, data, content_type, metadata):
        self.objects[key] = (data, content_type, dict(metadata), datetime.now(UTC))

    def put_bytes(self, key, data, content_type, metadata=None):
        digest = sha256_bytes(data)
        self.calls.append(("put", key))
        self._put(key, data, content_type, {**(metadata or {}), "sha256": digest})
        return digest

    def put_file(self, key, path, content_type, metadata=None):
        data = Path(path).read_bytes()
        return self.put_bytes(key, data, content_type, metadata), len(data)

    def put_raw(self, key, data, content_type):
        """What a browser presigned PUT does: bytes, no metadata."""
        self._put(key, data, content_type, {})

    def get_bytes(self, key):
        self.calls.append(("get", key))
        if key not in self.objects:
            raise FileNotFoundError(key)
        return self.objects[key][0]

    def download(self, key, path):
        self.calls.append(("download", key))
        if key not in self.objects:
            raise FileNotFoundError(key)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(self.objects[key][0])
        return Path(path)

    def head(self, key):
        if key not in self.objects:
            return None
        data, ct, meta, ts = self.objects[key]
        return ObjectHead(key=key, size=len(data), content_type=ct, metadata=dict(meta),
                          last_modified=ts)

    def head_bytes(self, key, length):
        return self.objects[key][0][:length] if key in self.objects else None

    def list(self, prefix):
        return [self.head(k) for k in sorted(self.objects) if k.startswith(prefix)]

    def delete(self, key):
        self.calls.append(("delete", key))
        self.objects.pop(key, None)

    def presign_get(self, key, expires_in, filename=None, inline=True):
        return f"https://s3.test.example/bucket/{key}?X-Amz-Expires={expires_in}"

    def presign_put(self, key, content_type, size_bytes, expires_in):
        return f"https://s3.test.example/bucket/{key}?X-Amz-Expires={expires_in}&put=1"


def wav_bytes(seconds: float, rate: int = 16000, freq: float = 220.0) -> bytes:
    import io

    n = int(seconds * rate)
    samples = array.array("h", (int(8000 * math.sin(2 * math.pi * freq * i / rate))
                                for i in range(n)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())
    return buf.getvalue()


class _Fake:
    def __init__(self, model_id):
        self.model_id = model_id
        self.loads = 0
        self.loaded = False

    def _load(self):
        if not self.loaded:
            self.loaded = True
            self.loads += 1

    def unload(self):
        self.loaded = False


class FakeASR(_Fake):
    def __init__(self):
        super().__init__("whisper-large-v3-turbo")

    def transcribe(self, wav_path, language=None):
        self._load()
        return language or "en", [(0.0, 0.8, "Hello there."), (1.0, 1.8, "Welcome to the demo.")]


class FakeTranslator(_Fake):
    def translate(self, texts, source_lang, target_lang):
        self._load()
        return [f"[{target_lang}] {t}" for t in texts]


class FakeVoice(_Fake):
    def __init__(self):
        super().__init__("openvoice-v2")
        self.reference_keys: list[str] = []
        self.spoken: list[tuple[str, str]] = []

    def prepare(self, reference_wav, reference_key, work_dir):
        self._load()
        self.reference_keys.append(reference_key)
        return {"tone": reference_key}

    def speak(self, text, language, tone, out_path, work_dir):
        self._load()
        self.spoken.append((language, text))
        Path(out_path).write_bytes(wav_bytes(1.0, 22050, 200.0 + 7 * len(text)))
        return Path(out_path)


class FakeLipSync(_Fake):
    def __init__(self):
        super().__init__("musetalk-1.5")

    def render(self, video, audio, frames_out, work_dir, on_progress=None):
        self._load()
        media.extract_frames(video, frames_out, fps=10)
        if on_progress:
            on_progress(0.5, "frame 1/2")
            on_progress(1.0, "frame 2/2")
        return 10.0


def fake_adapters(device: str = "cpu", lipsync_available: bool = False) -> ModelAdapters:
    return ModelAdapters(
        device=device, asr=FakeASR(),
        translators={"madlad400-3b-mt": FakeTranslator("madlad400-3b-mt"),
                     "m2m100-1.2b": FakeTranslator("m2m100-1.2b")},
        voice=FakeVoice(), lipsync=FakeLipSync(), lipsync_available=lipsync_available,
    )


def make_services(tmp_path: Path, **adapter_kwargs):
    return build_services(store=InMemoryStore(), adapters=fake_adapters(**adapter_kwargs),
                          inline=True, work_root=tmp_path / "work")


def seed_speaker(services, speaker_id: str = "host-1"):
    key = keys.reference_key(speaker_id, "wav")
    services.store.put_raw(key, wav_bytes(3.0), "audio/wav")
    return services.consent.create(CreateSpeakerRequest(
        speaker_id=speaker_id, display_name="Host One", reference_key=key,
        consent_statement="I agree that my voice may be cloned for dubbing.",
        signed_by="Host One", signed_at="2026-11-26", confirm_consent=True,
    ))


def seed_source(services, tmp_path: Path, video_id: str = "demo-intro") -> str:
    clip = media.make_test_clip(tmp_path / f"{video_id}.mp4", seconds=2.0)
    key = keys.source_key(video_id, "mp4")
    services.store.put_raw(key, clip.read_bytes(), "video/mp4")
    return key
