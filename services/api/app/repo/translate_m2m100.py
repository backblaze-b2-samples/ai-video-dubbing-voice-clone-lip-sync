"""M2M100 1.2B translation, the light option for GPUs under 16 GB."""

import logging

from app.config.models import get_model
from app.repo import device as device_mod
from app.repo.model_cache import check_hf_endpoint, import_or_explain

logger = logging.getLogger(__name__)
_BATCH = 8


class M2M100Translator:
    model_id = "m2m100-1.2b"

    def __init__(self, device: str):
        self.device = device
        self.spec = get_model(self.model_id)
        self.loads = 0
        self._model = None
        self._tok = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is not None:
            return
        check_hf_endpoint()
        transformers = import_or_explain("transformers")

        dtype = device_mod.torch_dtype(self.device)
        self._tok = transformers.M2M100Tokenizer.from_pretrained(self.spec.repo, revision=self.spec.revision)
        self._model = transformers.M2M100ForConditionalGeneration.from_pretrained(
            self.spec.repo, revision=self.spec.revision, torch_dtype=dtype
        ).to(self.device).eval()
        self.loads += 1
        logger.info("Loaded %s on %s", self.spec.repo, self.device)

    def translate(self, texts: list[str], source_lang: str, target_lang: str) -> list[str]:
        self.load()
        import torch

        self._tok.src_lang = source_lang
        bos = self._tok.get_lang_id(target_lang)
        out: list[str] = []
        for i in range(0, len(texts), _BATCH):
            enc = self._tok(texts[i : i + _BATCH], return_tensors="pt", padding=True).to(self.device)
            with torch.inference_mode():
                gen = self._model.generate(**enc, forced_bos_token_id=bos, max_new_tokens=256,
                                           num_beams=4)
            out.extend(s.strip() for s in self._tok.batch_decode(gen, skip_special_tokens=True))
        return out

    def unload(self) -> None:
        self._model = None
        self._tok = None
        device_mod.release_memory()
