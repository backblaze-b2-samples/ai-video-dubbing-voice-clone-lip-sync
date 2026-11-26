"""MADLAD-400 3B MT translation (Transformers T5). Target prefix `<2xx>`."""

import logging

from app.config.models import get_model
from app.repo import device as device_mod
from app.repo.model_cache import check_hf_endpoint, import_or_explain

logger = logging.getLogger(__name__)
_BATCH = 8


class MadladTranslator:
    model_id = "madlad400-3b-mt"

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

        dtype = device_mod.torch_dtype(self.device, prefer_bf16=True)
        self._tok = transformers.T5Tokenizer.from_pretrained(self.spec.repo, revision=self.spec.revision)
        self._model = transformers.T5ForConditionalGeneration.from_pretrained(
            self.spec.repo, revision=self.spec.revision, torch_dtype=dtype
        ).to(self.device).eval()
        self.loads += 1
        logger.info("Loaded %s on %s", self.spec.repo, self.device)

    def translate(self, texts: list[str], source_lang: str, target_lang: str) -> list[str]:
        self.load()
        import torch

        out: list[str] = []
        for i in range(0, len(texts), _BATCH):
            batch = [f"<2{target_lang}> {t}" for t in texts[i : i + _BATCH]]
            enc = self._tok(batch, return_tensors="pt", padding=True).to(self.device)
            with torch.inference_mode():
                gen = self._model.generate(**enc, max_new_tokens=256, num_beams=4)
            out.extend(s.strip() for s in self._tok.batch_decode(gen, skip_special_tokens=True))
        return out

    def unload(self) -> None:
        self._model = None
        self._tok = None
        device_mod.release_memory()
