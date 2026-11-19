"""Bo sinh vector embedding cuc bo dung BAAI/bge-m3 (lazy-load, CUDA/CPU auto, L2-norm)."""
from __future__ import annotations

import logging
from typing import Sequence

import numpy as np

logger = logging.getLogger("NursingBgeM3Embedder")


class BgeM3Embedder:
    """Wrapper lazy-load cho SentenceTransformer('BAAI/bge-m3')."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        device: str = "auto",
        batch_size: int = 32,
        max_length: int = 1024,
        normalize: bool = True,
    ):
        self.model_name = model_name
        self.requested_device = device
        self.batch_size = batch_size
        self.max_length = max_length
        self.normalize = normalize
        self._model = None
        self._device: str | None = None

    @property
    def device(self) -> str:
        if self._device is None:
            if self.requested_device != "auto":
                self._device = self.requested_device
            else:
                import torch
                self._device = "cuda" if torch.cuda.is_available() else "cpu"
        return self._device

    def _load(self):
        if self._model is not None:
            return self._model
        import torch
        from sentence_transformers import SentenceTransformer

        dev = self.device
        model_kwargs = {"dtype": torch.float16} if dev.startswith("cuda") else {}
        logger.info("Dang nap embedding model %s tren %s", self.model_name, dev)
        model = SentenceTransformer(self.model_name, device=dev, model_kwargs=model_kwargs)
        model.max_seq_length = self.max_length
        self._model = model
        return self._model

    def encode(self, texts: Sequence[str], show_progress: bool = False) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1024), dtype=np.float32)
        model = self._load()
        vecs = model.encode(
            list(texts),
            batch_size=self.batch_size,
            show_progress_bar=show_progress,
            convert_to_numpy=True,
            normalize_embeddings=self.normalize,
        )
        vecs = np.asarray(vecs, dtype=np.float32)
        if vecs.ndim == 1:
            vecs = vecs.reshape(1, -1)
        if self.normalize:
            norms = np.linalg.norm(vecs, axis=1, keepdims=True)
            vecs = vecs / np.where(norms == 0, 1.0, norms)
        return np.ascontiguousarray(vecs, dtype=np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        return self.encode([query], show_progress=False)[0]
