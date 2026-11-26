"""Whisper large-v3-turbo transcription (Transformers), segment timestamps.

Heavy imports (torch, transformers) happen in `load()` only.
"""

import logging

from app.config.models import ASR_MODEL, get_model
from app.repo import device as device_mod
from app.repo.model_cache import check_hf_endpoint, import_or_explain

logger = logging.getLogger(__name__)


class WhisperASR:
    model_id = ASR_MODEL

    def __init__(self, device: str):
        self.device = device
        self.spec = get_model(ASR_MODEL)
        self.loads = 0
        self._pipe = None

    @property
    def loaded(self) -> bool:
        return self._pipe is not None

    def load(self) -> None:
        if self._pipe is not None:
            return
        check_hf_endpoint()
        transformers = import_or_explain("transformers")

        dtype = device_mod.torch_dtype(self.device)
        self._pipe = transformers.pipeline(
            "automatic-speech-recognition",
            model=self.spec.repo,
            revision=self.spec.revision,
            torch_dtype=dtype,
            device=self.device,
        )
        self.loads += 1
        logger.info("Loaded %s on %s", self.spec.repo, self.device)

    def transcribe(self, wav_path: str, language: str | None = None
                   ) -> tuple[str, list[tuple[float, float, str]]]:
        """Return (detected or given language, [(start, end, text), ...])."""
        self.load()
        generate_kwargs = {"task": "transcribe"}
        if language:
            generate_kwargs["language"] = language
        result = self._pipe(
            wav_path,
            return_timestamps=True,
            return_language=True,
            chunk_length_s=30,
            batch_size=8,
            generate_kwargs=generate_kwargs,
        )
        segments: list[tuple[float, float, str]] = []
        detected = language
        for chunk in result.get("chunks", []):
            start, end = chunk.get("timestamp") or (None, None)
            text = (chunk.get("text") or "").strip()
            if not text or start is None:
                continue
            if end is None:
                end = start + 2.0
            segments.append((float(start), float(end), text))
            detected = detected or _to_code(chunk.get("language"))
        return detected or "en", segments

    def unload(self) -> None:
        self._pipe = None
        device_mod.release_memory()


_NAMES = {"english": "en", "spanish": "es", "french": "fr", "chinese": "zh",
          "japanese": "ja", "korean": "ko", "german": "de", "italian": "it",
          "portuguese": "pt", "russian": "ru", "dutch": "nl", "arabic": "ar",
          "hindi": "hi", "turkish": "tr", "polish": "pl"}


def _to_code(name: str | None) -> str | None:
    if not name:
        return None
    name = name.lower()
    return name if len(name) == 2 else _NAMES.get(name)
