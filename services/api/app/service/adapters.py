"""The model adapters a pipeline runs, injected so tests can pass fakes.

Each adapter exposes `model_id`, `loads` (a load counter), `loaded`, and
`unload()`. Shapes:

- asr.transcribe(wav_path, language|None) -> (language, [(start, end, text)])
- translators[id].translate(texts, source_lang, target_lang) -> [text]
- voice.prepare(reference_wav, reference_key, work_dir) -> tone
  voice.speak(text, language, tone, out_path, work_dir) -> out_path
- lipsync.render(video, audio, frames_out, work_dir) -> fps

Constructing the defaults imports no ML library; each adapter imports torch
and friends only inside `load()`.
"""

from dataclasses import dataclass, field
from typing import Any

from app.config import settings
from app.repo.asr_whisper import WhisperASR
from app.repo.device import resolve_device
from app.repo.lipsync_musetalk import MuseTalkLipSync, lipsync_available
from app.repo.translate_m2m100 import M2M100Translator
from app.repo.translate_madlad import MadladTranslator
from app.repo.voice_openvoice import OpenVoiceCloner


@dataclass
class ModelAdapters:
    device: str
    asr: Any
    translators: dict[str, Any]
    voice: Any
    lipsync: Any
    lipsync_available: bool
    extra: dict[str, Any] = field(default_factory=dict)

    def all(self) -> list[Any]:
        return [self.asr, *self.translators.values(), self.voice, self.lipsync]

    def total_loads(self) -> int:
        return sum(getattr(a, "loads", 0) for a in self.all())

    def loaded_ids(self) -> set[str]:
        return {a.model_id for a in self.all() if getattr(a, "loaded", False)}

    def unload_all(self) -> None:
        for adapter in self.all():
            if getattr(adapter, "loaded", False):
                adapter.unload()


def default_adapters() -> ModelAdapters:
    device = resolve_device(settings.dubbing_device)
    return ModelAdapters(
        device=device,
        asr=WhisperASR(device),
        translators={
            "madlad400-3b-mt": MadladTranslator(device),
            "m2m100-1.2b": M2M100Translator(device),
        },
        voice=OpenVoiceCloner(device),
        lipsync=MuseTalkLipSync(device),
        lipsync_available=lipsync_available(device, settings.lipsync_allow_cpu),
    )
