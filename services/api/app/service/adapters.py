"""The model adapters a pipeline runs, injected so tests can pass fakes.

Each adapter exposes `model_id`, `loads` (a load counter), `loaded`, and
`unload()`. Shapes:

- asr.transcribe(wav_path, language|None) -> (language, [(start, end, text)])
- translators[id].translate(texts, source_lang, target_lang) -> [text]
- voice.prepare(reference_wav, reference_key, work_dir) -> tone
  voice.speak(text, language, tone, out_path, work_dir) -> out_path
- lipsync.render(video, audio, frames_out, work_dir) -> fps (MuseTalk)
- tbdub.render(video, audio, scratch) -> mp4 (TBDub child process)

Constructing the defaults imports no ML library; each adapter imports torch
and friends only inside `load()`.
"""

from dataclasses import dataclass
from typing import Any

from app.config import settings
from app.repo.asr_whisper import WhisperASR
from app.repo.device import resolve_device
from app.repo.lipsync_musetalk import MuseTalkLipSync, lipsync_available
from app.repo.lipsync_tbdub import TBDubLipSync
from app.repo.translate_m2m100 import M2M100Translator
from app.repo.translate_madlad import MadladTranslator
from app.repo.voice_openvoice import OpenVoiceCloner
from app.types.dubbing import TBDUB_MODEL, LipSyncModelId


@dataclass
class ModelAdapters:
    device: str
    asr: Any
    translators: dict[str, Any]
    voice: Any
    lipsync: Any
    lipsync_available: bool
    tbdub: Any = None

    def lipsync_unavailable_reason(self, model_id: LipSyncModelId) -> str | None:
        if model_id == TBDUB_MODEL:
            if self.tbdub is None:
                return "Configure the TBDub runtime with TBDUB_PYTHON and download its weights."
            return self.tbdub.unavailable_reason()
        if not self.lipsync_available:
            return "MuseTalk needs CUDA or Apple MPS. Set LIPSYNC_ALLOW_CPU=1 for CPU mode."
        return None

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
        tbdub=TBDubLipSync(settings.tbdub_python, settings.tbdub_cpu_offload),
        lipsync_available=lipsync_available(device, settings.lipsync_allow_cpu),
    )
