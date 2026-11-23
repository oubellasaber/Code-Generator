"""Optional CodeBERT-based quality signal.

Transformers/torch are imported lazily and only when VALIDATION_MODE=codebert.
The default static mode keeps the backend lightweight and fast.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class CodeBERTScorer:
    def __init__(self) -> None:
        self._loaded = False
        self._available = False
        self._tokenizer = None
        self._model = None
        self._torch = None

    def _load(self) -> bool:
        if self._loaded:
            return self._available

        self._loaded = True
        try:
            import torch  # type: ignore
            from transformers import AutoModel, AutoTokenizer  # type: ignore
        except ImportError:
            logger.info(
                "transformers/torch are not installed; CodeBERT mode will fall "
                "back to static analysis."
            )
            self._available = False
            return False

        try:
            self._tokenizer = AutoTokenizer.from_pretrained(
                "microsoft/codebert-base", cache_dir="./models_cache"
            )
            self._model = AutoModel.from_pretrained(
                "microsoft/codebert-base", cache_dir="./models_cache"
            )
            self._model.eval()
            self._torch = torch
            self._available = True
            logger.info("CodeBERT scorer loaded")
        except Exception:
            logger.warning("Could not load CodeBERT", exc_info=True)
            self._available = False

        return self._available

    def score(self, code: str) -> float | None:
        if not self._load():
            return None

        torch = self._torch
        inputs = self._tokenizer(
            code,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True,
        )
        with torch.no_grad():
            outputs = self._model(**inputs)
            embeddings = outputs.last_hidden_state

        variance = embeddings.var(dim=1).mean().item()
        return max(0.0, min(10.0, 10.0 / (1.0 + variance)))


_scorer: CodeBERTScorer | None = None


def get_codebert_scorer() -> CodeBERTScorer:
    global _scorer
    if _scorer is None:
        _scorer = CodeBERTScorer()
    return _scorer
