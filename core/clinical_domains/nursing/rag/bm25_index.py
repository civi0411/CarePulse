"""Chỉ mục BM25Okapi (rank_bm25, k1=1.2, b=0.75) dựng sẵn và lưu tại data/nurse/bm25_index/.

Tệp bm25.json giữ danh sách (id, text_hash) và token đã tách của từng chunk. Lúc chạy chỉ nạp tệp này;
thiếu tệp hoặc không khớp kho CP03 hiện tại → RuntimeError (không tự dựng lại trong RAM).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from rank_bm25 import BM25Okapi

from core.clinical_domains.nursing.rag.text_utils import expand_medical_query, tokenize_vi


class BM25Index:
    """Chấm điểm BM25 trên tập ứng viên Top-50 với IDF toàn kho."""

    FILE = "bm25.json"

    def __init__(self, ids: list[str], text_hashes: list[str], tokens: list[list[str]], k1: float, b: float):
        if not ids or len(ids) != len(tokens) or len(ids) != len(text_hashes):
            raise RuntimeError("Chỉ mục BM25 rỗng hoặc hỏng. Chạy: uv run python scripts/build_nurse_faiss_index.py")
        self.k1, self.b = k1, b
        self.ids, self.text_hashes, self.corpus_tokens = ids, text_hashes, tokens
        self.id_to_pos: dict[str, int] = {cid: idx for idx, cid in enumerate(ids)}
        self._engine = BM25Okapi(tokens, k1=k1, b=b)

    @classmethod
    def build(cls, chunks: Sequence[dict[str, Any]], k1: float = 1.2, b: float = 0.75,
              qt_titles: dict[str, str] | None = None) -> BM25Index:
        return cls([c["id"] for c in chunks], [c["text_hash"] for c in chunks],
                   [tokenize_vi(cls.searchable_text(c, qt_titles)) for c in chunks], k1, b)

    def save(self, index_dir: Path) -> Path:
        index_dir = Path(index_dir)
        index_dir.mkdir(parents=True, exist_ok=True)
        path = index_dir / self.FILE
        payload = {"k1": self.k1, "b": self.b, "ids": self.ids, "text_hashes": self.text_hashes,
                   "tokens": self.corpus_tokens}
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def load(cls, index_dir: Path, chunks: Sequence[dict[str, Any]], k1: float, b: float) -> BM25Index:
        path = Path(index_dir) / cls.FILE
        if not path.is_file():
            raise RuntimeError(f"Thiếu chỉ mục BM25 tại {path}. Chạy: uv run python scripts/build_nurse_faiss_index.py")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            index = cls(data["ids"], data["text_hashes"], data["tokens"], float(data["k1"]), float(data["b"]))
        except (ValueError, KeyError, TypeError) as e:
            raise RuntimeError(f"Chỉ mục BM25 hỏng ({type(e).__name__}). Chạy: uv run python scripts/build_nurse_faiss_index.py") from e
        if (index.k1, index.b) != (k1, b):
            raise RuntimeError(
                f"Chỉ mục BM25 dựng với k1={index.k1}, b={index.b}, cấu hình cần k1={k1}, b={b}. Chạy: uv run python scripts/build_nurse_faiss_index.py")
        if list(zip(index.ids, index.text_hashes)) != [(c["id"], c["text_hash"]) for c in chunks]:
            raise RuntimeError("Chỉ mục BM25 lỗi thời so với kho CP03 hiện tại. Chạy: uv run python scripts/build_nurse_faiss_index.py")
        return index

    @staticmethod
    def searchable_text(chunk: dict[str, Any], qt_titles: dict[str, str] | None = None) -> str:
        nguon = chunk.get("nguon") or {}
        meta = chunk.get("meta") or {}
        qt_code = str(nguon.get("quy_trinh", "")).lower()
        extras = [
            qt_code,
            (qt_titles or {}).get(qt_code, ""),
            str(nguon.get("ma_van_ban", "")),
            str(meta.get("ma_nanda", "")),
            str(meta.get("ma_nic", "")),
            str(meta.get("chapter_title") or ""),
            str(meta.get("section_title") or ""),
        ]
        return f"{chunk.get('text', '')} {' '.join(x for x in extras if x)}"

    def score_candidates(self, query: str, candidate_ids: Sequence[str]) -> list[tuple[str, float]]:
        if not candidate_ids:
            return []
        q_tokens = tokenize_vi(expand_medical_query(query))
        if not q_tokens:
            return [(cid, 0.0) for cid in candidate_ids]
        all_scores = self._engine.get_scores(q_tokens)
        scored = [(cid, float(all_scores[self.id_to_pos[cid]])) for cid in candidate_ids if cid in self.id_to_pos]
        scored.sort(key=lambda x: -x[1])
        return scored
