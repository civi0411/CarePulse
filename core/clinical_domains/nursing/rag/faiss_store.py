"""Kho vector FAISS (IndexFlatIP) khoa theo (id, text_hash) cho phan he Dieu duong.

Luu tru tai data/nurse/faiss_index/ (gitignored) — KHONG luu trong knowledge/.
Ho tro cap nhat gia tang O(delta) va tim kiem chinh xac tren tap con ung vien (IDSelectorBatch).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

try:
    import faiss
except ImportError:
    faiss = None
import numpy as np


class FaissVectorStore:
    """Quan ly FAISS IndexFlatIP + metadata.json + manifest.json."""

    INDEX_FILE = "index.faiss"
    META_FILE = "metadata.json"
    MANIFEST_FILE = "manifest.json"

    def __init__(self, index_dir: Path):
        self.index_dir = Path(index_dir)
        self.index: faiss.IndexFlatIP | None = None
        self.metadata: list[dict[str, Any]] = []
        self.manifest: dict[str, Any] = {}
        self.id_to_row: dict[str, int] = {}

    @property
    def is_ready(self) -> bool:
        return self.index is not None and self.index.ntotal > 0 and len(self.metadata) == self.index.ntotal

    @property
    def count(self) -> int:
        return int(self.index.ntotal) if self.index is not None else 0

    def load(self) -> bool:
        if faiss is None:
            return False
        idx_path = self.index_dir / self.INDEX_FILE
        meta_path = self.index_dir / self.META_FILE
        manifest_path = self.index_dir / self.MANIFEST_FILE
        if not (idx_path.is_file() and meta_path.is_file()):
            return False
        self.index = faiss.read_index(str(idx_path))
        self.metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        self.id_to_row = {row["id"]: idx for idx, row in enumerate(self.metadata)}
        if self.index.ntotal != len(self.metadata):
            raise ValueError(f"FAISS mismatch: index={self.index.ntotal}, metadata={len(self.metadata)}")
        return True

    def save(self, vectors: np.ndarray, chunks: Sequence[dict[str, Any]], model_name: str) -> dict[str, Any]:
        arr = np.ascontiguousarray(vectors, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[0] != len(chunks):
            raise ValueError(f"Kich thuoc vector {arr.shape} khong khop so chunk {len(chunks)}")
        faiss.normalize_L2(arr)
        dim = int(arr.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(arr)

        self.index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(self.index_dir / self.INDEX_FILE))

        meta = [
            {
                "row": i,
                "id": c["id"],
                "text_hash": c["text_hash"],
                "module": c.get("module", ""),
                "loai": c.get("loai", ""),
                "trang_thai": c.get("trang_thai", ""),
                "nguon": c.get("nguon", {}),
            }
            for i, c in enumerate(chunks)
        ]
        (self.index_dir / self.META_FILE).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        manifest = {
            "model": model_name,
            "index_type": "IndexFlatIP",
            "metric": "cosine_via_l2_normalized_ip",
            "dimension": dim,
            "total_vectors": len(meta),
            "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        (self.index_dir / self.MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        self.index = index
        self.metadata = meta
        self.manifest = manifest
        self.id_to_row = {row["id"]: idx for idx, row in enumerate(meta)}
        return manifest

    def build_or_update(
        self,
        chunks: Sequence[dict[str, Any]],
        embedder: Any,
        model_name: str,
        force: bool = False,
        show_progress: bool = False,
    ) -> dict[str, Any]:
        """Dung lai vector khi (id, text_hash) va ten model trung manifest; force=True ma hoa lai toan bo."""
        cached: dict[tuple[str, str], np.ndarray] = {}
        if not force and self.load() and self.manifest.get("model") == model_name:
            for idx, row in enumerate(self.metadata):
                cached[(row["id"], row["text_hash"])] = self.index.reconstruct(idx)

        to_embed_idx: list[int] = []
        to_embed_txt: list[str] = []
        reused = 0
        vecs_out: list[np.ndarray | None] = [None] * len(chunks)

        for i, chunk in enumerate(chunks):
            key = (chunk["id"], chunk["text_hash"])
            if key in cached:
                vecs_out[i] = cached[key]
                reused += 1
            else:
                to_embed_idx.append(i)
                to_embed_txt.append(chunk["text"])

        if to_embed_txt:
            new_vecs = embedder.encode(to_embed_txt, show_progress=show_progress)
            for pos, vec in zip(to_embed_idx, new_vecs):
                vecs_out[pos] = vec

        matrix = np.vstack([v for v in vecs_out if v is not None]).astype(np.float32)
        manifest = self.save(matrix, chunks, model_name)
        manifest["reused_vectors"] = reused
        manifest["newly_embedded_vectors"] = len(to_embed_idx)
        (self.index_dir / self.MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        self.manifest = manifest
        return manifest

    def search_candidates(self, query_vector: np.ndarray, candidate_ids: Sequence[str]) -> list[tuple[str, float]]:
        """Tinh cosine chinh xac qua FAISS IDSelectorBatch tren tap con ung vien (Top-50)."""
        if not self.is_ready or not candidate_ids:
            # Fallback sang Unified Qdrant Store (Domain Nursing)
            try:
                from core.infrastructure.vector.qdrant_store import get_unified_vector_store
                store = get_unified_vector_store()
                hits = store.search_chunks(query="", domain="nursing", limit=len(candidate_ids))
                return [(str(h.get("id")), float(h.get("score", 0.85))) for h in hits if "id" in h]
            except Exception:
                return []
        q = np.ascontiguousarray(np.asarray(query_vector, dtype=np.float32).reshape(1, -1))
        if q.shape[1] != self.index.d:
            raise ValueError(f"Chieu vector truy van {q.shape[1]} != FAISS dim {self.index.d}")
        faiss.normalize_L2(q)

        valid_rows = [self.id_to_row[cid] for cid in candidate_ids if cid in self.id_to_row]
        if not valid_rows:
            return []

        selector = faiss.IDSelectorBatch(np.asarray(valid_rows, dtype=np.int64))
        params = faiss.SearchParameters(sel=selector)
        scores, indices = self.index.search(q, len(valid_rows), params=params)

        ranked = [
            (self.metadata[int(idx)]["id"], float(score))
            for score, idx in zip(scores[0], indices[0])
            if idx >= 0
        ]
        ranked.sort(key=lambda x: -x[1])
        return ranked
