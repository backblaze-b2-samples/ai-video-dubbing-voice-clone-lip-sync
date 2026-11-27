"""Voice cloning: MeloTTS base speech, then OpenVoice V2 tone color conversion.

The tone color comes only from the consented reference sample: `prepare()`
takes the downloaded reference and the consent record's reference key, and
the service never passes it anything else (asserted in the unit tests).

MeloTTS loads its text-frontend BERTs with `from_pretrained(<id>)` and no
revision, and its cleaner imports every language module (so every frontend
tokenizer) at import time. `pnpm models:setup` downloads each frontend at its
pinned SHA and points the cache's `refs/main` at it; every MeloTTS import and
call here runs with the Hub forced offline, so only those pins can load.

MeloTTS on MPS is unreliable, so voice runs on CUDA when present, else CPU.
OpenVoice's audio watermark is disabled (its model is downloaded unpinned);
AI labelling is carried by object metadata, container tags and the manifest.
"""

import logging
from pathlib import Path

from app.config.models import (
    BASE_SPEAKER_SE,
    MELO_LANGUAGE,
    MELO_SPEAKER,
    VOICE_MODEL,
    get_model,
)
from app.repo import device as device_mod
from app.repo import media_ffmpeg as media
from app.repo.model_cache import check_hf_endpoint, hf_file, hub_offline, import_or_explain

logger = logging.getLogger(__name__)


def _converter_without_watermark(api, config_path: str, device: str):
    """ToneColorConverter with no watermark model.

    At the pinned OpenVoice commit, `ToneColorConverter.__init__` forwards
    every kwarg to `OpenVoiceBaseClass.__init__`, which rejects
    `enable_watermark`, and leaving it out imports `wavmark` and downloads
    its model unpinned. So the base class is initialised directly and the
    two attributes the converter's own `__init__` would set are set here.
    """
    converter = api.ToneColorConverter.__new__(api.ToneColorConverter)
    api.OpenVoiceBaseClass.__init__(converter, config_path, device=device)
    converter.watermark_model = None
    converter.version = getattr(converter.hps, "_version_", "v1")
    return converter


class OpenVoiceCloner:
    model_id = VOICE_MODEL

    def __init__(self, device: str):
        self.device = "cuda" if device == "cuda" else "cpu"
        self.spec = get_model(VOICE_MODEL)
        self.loads = 0
        self.reference_keys: list[str] = []
        self._converter = None
        self._tts = None
        self._tts_lang: str | None = None
        self._source_se: dict[str, object] = {}

    @property
    def loaded(self) -> bool:
        return self._converter is not None

    def load(self) -> None:
        if self._converter is not None:
            return
        check_hf_endpoint()
        import_or_explain("torch")
        import_or_explain("huggingface_hub")
        config = hf_file(self.spec, "converter/config.json")
        ckpt = hf_file(self.spec, "converter/checkpoint.pth")
        with hub_offline():
            api = import_or_explain("openvoice.api")
            converter = _converter_without_watermark(api, config, self.device)
            converter.load_ckpt(ckpt)
        self._converter = converter
        self.loads += 1
        logger.info("Loaded OpenVoice V2 converter on %s", self.device)

    def prepare(self, reference_wav: Path, reference_key: str, work_dir: Path):
        """Tone color embedding from the consented reference sample."""
        self.load()
        self.reference_keys.append(reference_key)
        rate = self._converter.hps.data.sampling_rate
        parts = media.split_wav(reference_wav, work_dir / "reference-parts", 10.0, rate)
        if not parts:
            raise RuntimeError("reference sample is too short to extract a voice (need >= 1 s)")
        return self._converter.extract_se([str(p) for p in parts])

    def _tts_for(self, language: str):
        if self._tts_lang == language:
            return self._tts
        self._tts = None
        device_mod.release_memory()
        spec = get_model(f"melotts-{language}")
        config = hf_file(spec, "config.json")
        ckpt = hf_file(spec, "checkpoint.pth")
        with hub_offline():
            melo = import_or_explain("melo.api")
            self._tts = melo.TTS(language=MELO_LANGUAGE[language], device=self.device,
                            use_hf=False, config_path=config, ckpt_path=ckpt)
        self._tts_lang = language
        return self._tts

    def _base_se(self, language: str):
        if language not in self._source_se:
            import torch

            path = hf_file(self.spec, f"base_speakers/ses/{BASE_SPEAKER_SE[language]}.pth")
            self._source_se[language] = torch.load(path, map_location=self.device)
        return self._source_se[language]

    def speak(self, text: str, language: str, tone, out_path: Path, work_dir: Path) -> Path:
        """Synthesize `text` in the base voice, then convert it to `tone`."""
        self.load()
        tts = self._tts_for(language)
        speakers = tts.hps.data.spk2id
        speaker = MELO_SPEAKER[language]
        speaker_id = speakers[speaker] if speaker in speakers else next(iter(speakers.values()))
        base = work_dir / f"base-{out_path.stem}.wav"
        with hub_offline():
            tts.tts_to_file(text, speaker_id, str(base), speed=1.0, quiet=True)
        self._converter.convert(audio_src_path=str(base), src_se=self._base_se(language),
                                tgt_se=tone, output_path=str(out_path))
        return out_path

    def unload(self) -> None:
        self._converter = None
        self._tts = None
        self._tts_lang = None
        self._source_se.clear()
        device_mod.release_memory()
