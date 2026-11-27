"""MADLAD-400 3B MT translation (Transformers T5). Target prefix `<2xx>`.

MADLAD is trained on single sentences. Given a Whisper segment holding a
sentence end plus the start of the next one ("...pretty common. But like a
lot of kids, I often stood by") it drops the first sentence and invents an
ending for the fragment. So each segment is split into sentences, the
sentences are translated one per input, and the results are joined back
into one line per segment.
"""

import logging
import re

from app.config.models import get_model
from app.repo import device as device_mod
from app.repo.model_cache import check_hf_endpoint, import_or_explain

logger = logging.getLogger(__name__)
_BATCH = 8
_SENTENCE_END = re.compile(r"(?<=[.!?\u3002\uff01\uff1f])\s+")
_NO_SPACE_LANGS = {"zh", "ja"}


def split_sentences(text: str) -> list[str]:
    return [p for p in (s.strip() for s in _SENTENCE_END.split(text)) if p] or [text]


def join_sentences(parts: list[str], lang: str) -> str:
    return ("" if lang in _NO_SPACE_LANGS else " ").join(parts)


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

        sentences = [split_sentences(t) for t in texts]
        flat = [s for group in sentences for s in group]
        done: list[str] = []
        for i in range(0, len(flat), _BATCH):
            batch = [f"<2{target_lang}> {t}" for t in flat[i : i + _BATCH]]
            enc = self._tok(batch, return_tensors="pt", padding=True).to(self.device)
            with torch.inference_mode():
                gen = self._model.generate(**enc, max_new_tokens=256, num_beams=4)
            done.extend(s.strip() for s in self._tok.batch_decode(gen, skip_special_tokens=True))
        out, pos = [], 0
        for group in sentences:
            out.append(join_sentences(done[pos : pos + len(group)], target_lang))
            pos += len(group)
        return out

    def unload(self) -> None:
        self._model = None
        self._tok = None
        device_mod.release_memory()
