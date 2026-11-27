"""Hybrid Retriever CP03 (Thuần Python/NumPy + UnifiedQdrantStore, không dùng FAISS/disk index)."""
from __future__ import annotations

import hashlib
import logging
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np
from rapidfuzz import fuzz as _rf_fuzz

from core.clinical_domains.nursing.rag.context_order import reorder_lost_in_middle
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository
from core.clinical_domains.nursing.rag.text_utils import expand_medical_query, normalize_vi, tokenize_vi
from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk as DomainRetrievedChunk

logger = logging.getLogger("NursingHybridRetriever")


def _fuzzy_score(q_norm: str, doc_norm: str) -> float:
    return 0.55 * _rf_fuzz.WRatio(q_norm, doc_norm) + 0.45 * _rf_fuzz.token_set_ratio(q_norm, doc_norm)


def _chunk_qt(chunk: dict[str, Any]) -> str:
    nguon = chunk.get("nguon") or {}
    return str(nguon.get("quy_trinh") or chunk.get("quy_trinh") or "").strip().lower()


def _chunk_text(chunk: dict[str, Any]) -> str:
    return str(chunk.get("text") or chunk.get("noi_dung") or "")


def _chunk_title(chunk: dict[str, Any]) -> str:
    meta = chunk.get("meta") or {}
    explicit = chunk.get("tieu_de") or meta.get("section_title") or meta.get("chapter_title")
    if explicit:
        return str(explicit).strip()
    text = _chunk_text(chunk).strip()
    return text.splitlines()[0][:140] if text else chunk.get("id", "")


def _searchable_text(chunk: dict[str, Any], qt_titles: dict[str, str] | None = None) -> str:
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


def _hash_encode(texts: list[str], dim: int = 128) -> np.ndarray:
    out = np.zeros((len(texts), dim), dtype=np.float32)
    for i, text in enumerate(texts):
        for tok in tokenize_vi(text):
            idx = int.from_bytes(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest(), "big") % dim
            out[i, idx] += 1.0
    norms = np.linalg.norm(out, axis=1, keepdims=True)
    return out / np.where(norms == 0, 1.0, norms)


@dataclass
class RetrievalConfig:
    rapidfuzz_top_n: int = 50
    rrf_k: int = 40
    rrf_top_k: int = 5
    bm25_k1: float = 1.2
    bm25_b: float = 0.75
    w_bm25: float = 0.8
    w_semantic: float = 1.2
    include_m1_support: bool = True
    include_ocr_draft: bool = False
    prefer_structured_over_ocr: bool = True


@dataclass
class RetrievedChunk:
    rank: int
    llm_position: int
    rrf_score: float
    bm25_rank: int | None
    semantic_rank: int | None
    rapidfuzz_score: float
    chunk: dict[str, Any]
    carepulse_source_id: str = ""
    semantic_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        c = self.chunk
        text = _chunk_text(c)
        return {
            "id": c["id"],
            "rank": self.rank,
            "llm_position": self.llm_position,
            "rrf_score": round(self.rrf_score, 6),
            "bm25_rank": self.bm25_rank,
            "semantic_rank": self.semantic_rank,
            "semantic_score": None if self.semantic_score is None else round(self.semantic_score, 4),
            "rapidfuzz_score": round(self.rapidfuzz_score, 2),
            "module": c.get("module", ""),
            "loai": c.get("loai", ""),
            "quy_trinh": _chunk_qt(c),
            "tieu_de": _chunk_title(c),
            "text": text,
            "noi_dung": text,
            "trang_thai": c.get("trang_thai", ""),
            "nguon": c.get("nguon") or {},
            "meta": c.get("meta") or {},
            "carepulse_source_id": self.carepulse_source_id,
        }


class BaseNursingRetriever(ABC):
    """Strategy Pattern ABC cho truy xuất tri thức điều dưỡng."""

    @abstractmethod
    def retrieve(
        self,
        query: str,
        *,
        quy_trinh: str = "",
        include_m1_support: bool | None = None,
        include_ocr_draft: bool | None = None,
        top_k: int | None = None,
    ) -> dict[str, Any]: ...


class HybridRRFStrategy(BaseNursingRetriever):
    """Pipeline in-memory 4 tầng (RapidFuzz + BM25 + Cosine Dense + RRF k=40 + LITM) không phụ thuộc FAISS."""

    def __init__(
        self,
        repo: CP03KnowledgeRepository | None = None,
        *,
        index_dir: Any = None,
        bm25_dir: Any = None,
        embedder: Any = None,
        config: RetrievalConfig | None = None,
    ) -> None:
        from rank_bm25 import BM25Okapi

        self.repo = repo or CP03KnowledgeRepository()
        self.config = config or RetrievalConfig()
        self._embedder = embedder
        self.chunks: list[dict[str, Any]] = self.repo.chunks
        self.chunk_count: int = len(self.chunks)
        self.id_to_pos: dict[str, int] = {c["id"]: i for i, c in enumerate(self.chunks)}
        self.structured_qts: set[str] = set(self.repo.structured_procedures.keys())

        searchable = [_searchable_text(c, self.repo.qt_titles) for c in self.chunks]
        self._norm_search_texts = [normalize_vi(t[:900]) for t in searchable]
        tokenized = [tokenize_vi(t) for t in searchable] or [["empty"]]
        self._bm25 = BM25Okapi(tokenized, k1=self.config.bm25_k1, b=self.config.bm25_b)
        dense_texts = [_chunk_text(c) for c in self.chunks]
        self._vecs = (
            embedder.encode(dense_texts) if embedder is not None and hasattr(embedder, "encode")
            else _hash_encode(dense_texts)
        )

    def _eligible_positions(self, *, quy_trinh: str = "", include_m1_support: bool = True, include_ocr_draft: bool = False) -> list[int]:
        qt_filter = (quy_trinh or "").strip().lower().split("_")[0]
        positions: list[int] = []
        for idx, c in enumerate(self.chunks):
            mod, c_qt = c.get("module", ""), _chunk_qt(c)
            if (mod == "m1" and not include_m1_support) or (not include_ocr_draft and c.get("trang_thai") == "nhap_ocr_chua_kiem"):
                continue
            if self.config.prefer_structured_over_ocr and c.get("loai") == "khoi_ocr" and c_qt in self.structured_qts:
                continue
            if qt_filter and mod == "m2" and c_qt and c_qt != qt_filter:
                continue
            positions.append(idx)
        return positions

    def _stage1_rapidfuzz(self, q_expanded_norm: str, eligible: list[int], top_n: int) -> list[tuple[int, float]]:
        q_tokens = set(q_expanded_norm.split())
        scored: list[tuple[int, float]] = []
        for idx in eligible:
            doc_norm = self._norm_search_texts[idx]
            base = _fuzzy_score(q_expanded_norm, doc_norm)
            if q_tokens:
                overlap = len(q_tokens & set(doc_norm.split())) / math.sqrt(len(q_tokens))
                base += min(overlap * 8.0, 20.0)
            scored.append((idx, float(base)))
        scored.sort(key=lambda x: -x[1])
        return scored[:top_n]

    def _score_bm25_and_dense(self, query: str, cand_indices: list[int]) -> tuple[dict[str, int], dict[str, int], dict[str, float]]:
        bm_all = self._bm25.get_scores(tokenize_vi(expand_medical_query(query)))
        bm_sorted = sorted(
            ((self.chunks[i]["id"], float(bm_all[i])) for i in cand_indices),
            key=lambda x: -x[1],
        )
        bm_ranks = {cid: r for r, (cid, _) in enumerate(bm_sorted, start=1)}

        q_vec = self._embedder.encode_query(query) if (self._embedder is not None and hasattr(self._embedder, "encode_query")) else _hash_encode([query])[0]
        sem_sorted = sorted(
            ((self.chunks[i]["id"], float(np.dot(self._vecs[i], q_vec))) for i in cand_indices),
            key=lambda x: -x[1],
        )
        return bm_ranks, {cid: r for r, (cid, _) in enumerate(sem_sorted, start=1)}, dict(sem_sorted)

    def retrieve(
        self,
        query: str,
        *,
        quy_trinh: str = "",
        include_m1_support: bool | None = None,
        include_ocr_draft: bool | None = None,
        top_k: int | None = None,
    ) -> dict[str, Any]:
        use_m1 = self.config.include_m1_support if include_m1_support is None else include_m1_support
        use_ocr = self.config.include_ocr_draft if include_ocr_draft is None else include_ocr_draft
        k_final = top_k or self.config.rrf_top_k
        eligible = self._eligible_positions(quy_trinh=quy_trinh, include_m1_support=use_m1, include_ocr_draft=use_ocr)
        if not eligible:
            return {"query": query, "mode": "empty", "eligible_count": 0, "rapidfuzz_candidates": 0, "rrf_k": self.config.rrf_k, "ranked": [], "llm_ordered": [], "order_pattern": []}

        rf_top = self._stage1_rapidfuzz(expand_medical_query(query), eligible, self.config.rapidfuzz_top_n)
        rf_scores = dict(rf_top)
        cand_indices = [idx for idx, _ in rf_top]
        cand_ids = [self.chunks[i]["id"] for i in cand_indices]
        bm25_rank_map, sem_rank_map, sem_score_map = self._score_bm25_and_dense(query, cand_indices)

        rrf_k = self.config.rrf_k
        fused = [
            (cid, (self.config.w_bm25 / (rrf_k + bm25_rank_map[cid])) + (self.config.w_semantic / (rrf_k + sem_rank_map[cid])))
            for cid in cand_ids
        ]
        fused.sort(key=lambda x: (-x[1], bm25_rank_map.get(x[0], 999)))

        ranked_items = [
            RetrievedChunk(
                rank=r1,
                llm_position=r1,
                rrf_score=sc,
                bm25_rank=bm25_rank_map.get(cid),
                semantic_rank=sem_rank_map.get(cid),
                semantic_score=sem_score_map.get(cid),
                rapidfuzz_score=rf_scores.get(self.id_to_pos[cid], 0.0),
                chunk=self.chunks[self.id_to_pos[cid]],
                carepulse_source_id=self.repo.resolve_carepulse_source_id((self.chunks[self.id_to_pos[cid]].get("nguon") or {}).get("tai_lieu", "")),
            )
            for r1, (cid, sc) in enumerate(fused[:k_final], start=1)
        ]
        ordered = reorder_lost_in_middle(ranked_items)
        llm_ordered = [
            RetrievedChunk(
                rank=it.rank, llm_position=pos, rrf_score=it.rrf_score, bm25_rank=it.bm25_rank,
                semantic_rank=it.semantic_rank, semantic_score=it.semantic_score,
                rapidfuzz_score=it.rapidfuzz_score, chunk=it.chunk, carepulse_source_id=it.carepulse_source_id,
            )
            for pos, it in enumerate(ordered, start=1)
        ]
        return {
            "query": query,
            "mode": "hybrid_bm25_dense_rrf",
            "eligible_count": len(eligible),
            "rapidfuzz_candidates": len(cand_ids),
            "rrf_k": rrf_k,
            "ranked": [r.to_dict() for r in ranked_items],
            "llm_ordered": [r.to_dict() for r in llm_ordered],
            "order_pattern": [r.rank for r in llm_ordered],
        }


class NursingCarePlanRetriever(BaseKnowledgeRetriever):
    """Adapter CP03 kết nối UnifiedQdrantStore (domain='nursing') và fallback in-memory HybridRRFStrategy."""

    retriever_id = "nursing.cp03_hybrid_rag"
    domain_scope = "nurse"

    def __init__(self, strategy: HybridRRFStrategy | None = None):
        self.strategy = strategy

    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> list[DomainRetrievedChunk]:
        try:
            from core.infrastructure.vector import get_unified_vector_store
            qdrant_res = get_unified_vector_store().retrieve(clean_query, top_k=top_k, domain="nursing")
            if qdrant_res:
                return qdrant_res
        except Exception as e:
            logger.debug("UnifiedQdrantStore retrieve failed in NursingCarePlanRetriever: %s", e)

        if self.strategy is None:
            self.strategy = HybridRRFStrategy(CP03KnowledgeRepository())

        res = self.strategy.retrieve(clean_query, top_k=top_k, **filters)
        return [
            DomainRetrievedChunk(
                chunk_id=str(d.get("id", "")),
                source_id=d.get("carepulse_source_id") or "src-nurse-cp03",
                title=d.get("tieu_de") or "Quy trình chăm sóc CP03",
                section=d.get("quy_trinh") or "",
                text=d.get("text") or d.get("noi_dung") or "",
                score=float(d.get("rrf_score", 1.0)),
                strategy="vector_hybrid",
                metadata=d,
            )
            for d in res.get("llm_ordered", [])
        ]
