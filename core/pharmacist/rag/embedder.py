"""Model embedding: trả về vector dense và sparse cho mỗi đoạn văn.

BgeM3Embedder  dùng thật (cần tải model, khoảng 2 GB).
FakeEmbedder   dùng cho kiểm thử: không cần model, không cần mạng.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

Sparse = tuple[list[int], list[float]]  # (chỉ số, trọng số)


class Embedder(Protocol):
    dim: int

    def encode(self, texts: list[str]) -> tuple[list[list[float]], list[Sparse]]: ...


class BgeM3Embedder:
    """BGE-M3 sinh cả dense (1024 chiều) và sparse trong một lần chạy."""

    dim = 1024

    def __init__(self, model_name: str = "BAAI/bge-m3") -> None:
        # Kho đã embed bằng BGE-M3 (dense + sparse) chạy cục bộ. Model khác (kể cả model embedding trên
        # NVIDIA NIM) không cho vector sparse, và bắt câu hỏi phải gửi ra ngoài trước khi che định danh.
        if "bge-m3" not in model_name.lower():
            raise RuntimeError(
                f"EMBEDDING_MODEL='{model_name}' không dùng được: kho tri thức embed bằng BGE-M3 chạy cục bộ trên GPU. "
                "NVIDIA NIM chỉ dùng cho LLM. Xoá dòng EMBEDDING_MODEL trong .env để dùng mặc định BAAI/bge-m3.")
        from FlagEmbedding import BGEM3FlagModel  # import muộn: thư viện nặng

        self.model = BGEM3FlagModel(model_name, use_fp16=True)

    def encode(self, texts: list[str]) -> tuple[list[list[float]], list[Sparse]]:
        out = self.model.encode(texts, batch_size=8, max_length=1024,
                                return_dense=True, return_sparse=True)
        dense = [v.tolist() for v in out["dense_vecs"]]
        sparse = []
        for weights in out["lexical_weights"]:  # dict: mã token -> trọng số
            idx = [int(k) for k in weights]
            val = [float(v) for v in weights.values()]
            sparse.append((idx, val))
        return dense, sparse


class FakeEmbedder:
    """Embedding giả theo cách băm từ. Chỉ để kiểm thử đường ống, không có nghĩa ngữ nghĩa."""

    dim = 64

    @staticmethod
    def _words(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    @staticmethod
    def _h(word: str) -> int:
        return int(hashlib.md5(word.encode()).hexdigest()[:8], 16)

    def encode(self, texts: list[str]) -> tuple[list[list[float]], list[Sparse]]:
        dense, sparse = [], []
        for t in texts:
            vec = [0.0] * self.dim
            counts: dict[int, float] = {}
            for w in self._words(t):
                h = self._h(w)
                vec[h % self.dim] += 1.0
                counts[h % 100_000] = counts.get(h % 100_000, 0.0) + 1.0
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            dense.append([x / norm for x in vec])
            sparse.append((list(counts), list(counts.values())))
        return dense, sparse
