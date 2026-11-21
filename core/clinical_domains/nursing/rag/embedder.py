"""Bo sinh vector embedding cuc bo dung BGE-M3 (lazy-load, CUDA/CPU auto, L2-norm).

Model mac dinh: models/bge-m3-medical-vn-lora-v2-merged/ (LoRA da gop san, tao bang scripts/merge_nurse_lora.py).
Thieu model cuc bo -> RuntimeError, khong tu tai tu Hugging Face.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Sequence

import numpy as np

logger = logging.getLogger("NursingBgeM3Embedder")

REPO_ROOT = Path(__file__).resolve().parents[4]
MODELS_DIR = REPO_ROOT / "models"
DEFAULT_MODEL_NAME = "bge-m3-medical-vn-lora-v2-merged"


class NurseEmbedder:
    """Wrapper lazy-load cho SentenceTransformer."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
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

    def _resolve_model_path(self) -> str:
        target_path = Path(self.model_name)
        if target_path.is_dir():
            return str(target_path)

        local_dir = MODELS_DIR / self.model_name.split("/")[-1]
        if not (local_dir / "modules.json").is_file() or not (local_dir / "config.json").is_file():
            raise RuntimeError(
                f"Thiếu model embedding tại {local_dir}. Chạy: uv run python scripts/merge_nurse_lora.py")
        return str(local_dir)

    def _load(self):
        if self._model is not None:
            return self._model
        import torch
        from sentence_transformers import SentenceTransformer

        dev = self.device
        model_kwargs = {"dtype": torch.float16} if dev.startswith("cuda") else {}
        model_path = self._resolve_model_path()
        logger.info("Dang nap embedding model %s tren %s", self.model_name, dev)
        model = SentenceTransformer(model_path, device=dev, model_kwargs=model_kwargs)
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


BgeM3Embedder = NurseEmbedder
