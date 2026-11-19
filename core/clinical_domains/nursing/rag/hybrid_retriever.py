"""Hybrid Retriever cho module Dieu duong (CP03 -> CarePulse).

Pipeline 3 tang bat bien theo thiet ke CP03 + quy tac an toan CarePulse:
  Tang 1: RapidFuzz Top-50 (loc ung vien nhanh, co pure-Python fallback khong can sua pyproject.toml)
  Tang 2: BM25 (k1=1.2, b=0.75) + FAISS Semantic Search (BAAI/bge-m3, IDSelectorBatch)
  Tang 3: Reciprocal Rank Fusion (RRF k=40, w_bm25=0.8, w_sem=1.2) -> Top-5
  Tang 4: Sap xep dau vao LLM theo thu tu Lost-in-the-Middle: 1 -> 3 -> 5 -> 4 -> 2

Quy tac CarePulse (CAREPULSE_INTEGRATION.md):
  - Mac dinh include_ocr_draft=False (loai chunk 'nhap_ocr_chua_kiem' tru khi bat tuong minh).
  - Uu tien chunk cau truc (prefer_structured_over_ocr=True).
  - Gan kem carepulse_source_id (Bat bien 3) cho moi chunk tra ve.
"""
from __future__ import annotations

import logging
import math
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from core.clinical_domains.nursing.rag.bm25_index import BM25Index
from core.clinical_domains.nursing.rag.context_order import reorder_lost_in_middle
from core.clinical_domains.nursing.rag.embedder import BgeM3Embedder
from core.clinical_domains.nursing.rag.faiss_store import FaissVectorStore
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository, REPO_ROOT
from core.clinical_domains.nursing.rag.text_utils import expand_medical_query, normalize_vi
from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk as DomainRetrievedChunk

logger = logging.getLogger("NursingHybridRetriever")

try:
    from rapidfuzz import fuzz as _rf_fuzz
except ImportError:  # pragma: no cover - fallback khi chua cai rapidfuzz
    _rf_fuzz = None


DEFAULT_NURSE_INDEX_DIR = Path(
    os.getenv("NURSE_FAISS_INDEX_DIR", str(REPO_ROOT / "data" / "nurse" / "faiss_index"))
)


def _py_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio() * 100.0


def _py_token_set_ratio(a: str, b: str) -> float:
    ta = set(a.split())
    tb = set(b.split())
    if not ta or not tb:
        return 0.0
    inter = " ".join(sorted(ta & tb))
    diff_a = " ".join(sorted(ta - tb))
    diff_b = " ".join(sorted(tb - ta))
    comb_a = (inter + " " + diff_a).strip()
    comb_b = (inter + " " + diff_b).strip()
    if not inter:
        return _py_ratio(comb_a, comb_b)
    return max(
        _py_ratio(inter, comb_a),
        _py_ratio(inter, comb_b),
        _py_ratio(comb_a, comb_b),
    )


def _fuzzy_score(q_norm: str, doc_norm: str) -> float:
    """Tinh diem fuzzy ket hop WRatio (0.55) + token_set_ratio (0.45)."""
    if _rf_fuzz is not None:
        return 0.55 * _rf_fuzz.WRatio(q_norm, doc_norm) + 0.45 * _rf_fuzz.token_set_ratio(q_norm, doc_norm)
    return 0.55 * _py_ratio(q_norm, doc_norm) + 0.45 * _py_token_set_ratio(q_norm, doc_norm)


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
    include_ocr_draft: bool = False  # Mac dinh False theo CAREPULSE_INTEGRATION.md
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

    def to_dict(self) -> dict[str, Any]:
        c = self.chunk
        nguon = c.get("nguon") or {}
        text = _chunk_text(c)
        return {
            "id": c["id"],
            "rank": self.rank,
            "llm_position": self.llm_position,
            "rrf_score": round(self.rrf_score, 6),
            "bm25_rank": self.bm25_rank,
            "semantic_rank": self.semantic_rank,
            "rapidfuzz_score": round(self.rapidfuzz_score, 2),
            "module": c.get("module", ""),
            "loai": c.get("loai", ""),
            "quy_trinh": _chunk_qt(c),
            "tieu_de": _chunk_title(c),
            "text": text,
            "noi_dung": text,
            "trang_thai": c.get("trang_thai", ""),
            "nguon": nguon,
            "meta": c.get("meta") or {},
            "carepulse_source_id": self.carepulse_source_id,
        }


class BaseNursingRetriever(ABC):
    """Strategy Pattern ABC cho truy xuat tri thuc dieu duong."""

    @abstractmethod
    def retrieve(
        self,
        query: str,
        *,
        quy_trinh: str = "",
        include_m1_support: bool | None = None,
        include_ocr_draft: bool | None = None,
        top_k: int | None = None,
    ) -> dict[str, Any]:
        """Tra ve ket qua truy xuat (bao gom danh sach xep theo rank va thu tu 1->3->5->4->2)."""


class HybridRRFStrategy(BaseNursingRetriever):
    """RapidFuzz Top-50 -> BM25 + FAISS(bge-m3) -> RRF(k=40) -> Top-5 -> 1->3->5->4->2."""

    def __init__(
        self,
        repo: CP03KnowledgeRepository,
        *,
        index_dir: Path | None = None,
        embedder: BgeM3Embedder | None = None,
        config: RetrievalConfig | None = None,
    ):
        self.repo = repo
        self.index_dir = index_dir or DEFAULT_NURSE_INDEX_DIR
        self.config = config or RetrievalConfig()
        self._embedder = embedder
        self._embedder_failed = False

        self.chunks: list[dict[str, Any]] = repo.chunks
        self.id_to_pos: dict[str, int] = {c["id"]: i for i, c in enumerate(self.chunks)}
        self.structured_qts: set[str] = set(repo.structured_procedures.keys())

        # Chuan bi truong tim kiem 1 lan (enrich ten quy trinh tu muc_luc.csv)
        self._norm_search_texts: list[str] = [
            normalize_vi(BM25Index.searchable_text(c, repo.qt_titles)[:900])
            for c in self.chunks
        ]
        self.bm25 = BM25Index(
            self.chunks,
            k1=self.config.bm25_k1,
            b=self.config.bm25_b,
            qt_titles=repo.qt_titles,
        )

        # Tai FAISS index neu da build san (khong tu tai model khi khoi tao app)
        self.faiss_store = FaissVectorStore(self.index_dir)
        self.semantic_ready: bool = self.faiss_store.load()

    def _get_embedder(self) -> BgeM3Embedder | None:
        if not self.semantic_ready or self._embedder_failed:
            return None
        if self._embedder is None:
            try:
                self._embedder = BgeM3Embedder()
            except Exception as exc:  # pragma: no cover
                logger.warning("Khong the khoi tao BgeM3Embedder: %s. Chuyen sang BM25+RapidFuzz.", exc)
                self._embedder_failed = True
                return None
        return self._embedder

    def _eligible_positions(
        self,
        *,
        quy_trinh: str = "",
        include_m1_support: bool = True,
        include_ocr_draft: bool = False,
    ) -> list[int]:
        qt_filter = (quy_trinh or "").strip().lower().split("_")[0]
        positions: list[int] = []
        for idx, c in enumerate(self.chunks):
            mod = c.get("module", "")
            c_qt = _chunk_qt(c)
            if mod == "m1" and not include_m1_support:
                continue
            if not include_ocr_draft and c.get("trang_thai") == "nhap_ocr_chua_kiem":
                continue
            if (
                self.config.prefer_structured_over_ocr
                and c.get("loai") == "khoi_ocr"
                and c_qt in self.structured_qts
            ):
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

    def _stage2_semantic(self, query: str, candidate_ids: list[str]) -> list[tuple[str, float]]:
        embedder = self._get_embedder()
        if embedder is None or not self.semantic_ready:
            return []
        try:
            q_vec = embedder.encode_query(query)
            return self.faiss_store.search_candidates(q_vec, candidate_ids)
        except Exception as exc:  # pragma: no cover
            logger.warning("FAISS semantic search loi (%s), su dung BM25+RapidFuzz fallback.", exc)
            return []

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

        eligible = self._eligible_positions(
            quy_trinh=quy_trinh,
            include_m1_support=use_m1,
            include_ocr_draft=use_ocr,
        )
        if not eligible:
            return {
                "query": query,
                "mode": "empty",
                "semantic_ready": False,
                "eligible_count": 0,
                "rapidfuzz_candidates": 0,
                "rrf_k": self.config.rrf_k,
                "ranked": [],
                "llm_ordered": [],
                "order_pattern": [],
            }

        expanded_norm = expand_medical_query(query)

        # Stage 1: RapidFuzz Top-50
        rf_top = self._stage1_rapidfuzz(expanded_norm, eligible, self.config.rapidfuzz_top_n)
        rf_scores = {idx: score for idx, score in rf_top}
        cand_ids = [self.chunks[idx]["id"] for idx, _ in rf_top]

        # Stage 2A: BM25 tren tap ung vien Top-50
        bm25_ranked = self.bm25.score_candidates(query, cand_ids)
        bm25_rank_map: dict[str, int] = {cid: rank for rank, (cid, _) in enumerate(bm25_ranked, start=1)}

        # Stage 2B: Semantic Search (FAISS bge-m3) tren tap ung vien Top-50
        sem_ranked = self._stage2_semantic(query, cand_ids)
        sem_rank_map: dict[str, int] = {cid: rank for rank, (cid, _) in enumerate(sem_ranked, start=1)}

        # Stage 3: Reciprocal Rank Fusion (RRF k=40)
        rrf_k = self.config.rrf_k
        w_bm25 = self.config.w_bm25
        w_sem = self.config.w_semantic if sem_rank_map else 0.0
        fused: list[tuple[str, float]] = []
        for rank_rf, cid in enumerate(cand_ids, start=1):
            score = 0.0
            if cid in bm25_rank_map:
                score += w_bm25 / (rrf_k + bm25_rank_map[cid])
            if cid in sem_rank_map:
                score += w_sem / (rrf_k + sem_rank_map[cid])
            elif not sem_rank_map:
                score += 0.4 / (rrf_k + rank_rf)
            fused.append((cid, score))

        fused.sort(key=lambda x: (-x[1], bm25_rank_map.get(x[0], 999)))
        top_fused = fused[:k_final]

        ranked_items: list[RetrievedChunk] = []
        for rank_1, (cid, rrf_score) in enumerate(top_fused, start=1):
            idx = self.id_to_pos[cid]
            chunk = self.chunks[idx]
            tai_lieu = (chunk.get("nguon") or {}).get("tai_lieu", "")
            ranked_items.append(
                RetrievedChunk(
                    rank=rank_1,
                    llm_position=rank_1,
                    rrf_score=rrf_score,
                    bm25_rank=bm25_rank_map.get(cid),
                    semantic_rank=sem_rank_map.get(cid),
                    rapidfuzz_score=rf_scores.get(idx, 0.0),
                    chunk=chunk,
                    carepulse_source_id=self.repo.resolve_carepulse_source_id(tai_lieu),
                )
            )

        # Stage 4: Lost-in-the-Middle ordering (1 -> 3 -> 5 -> 4 -> 2)
        ordered_items = reorder_lost_in_middle(ranked_items)
        llm_ordered: list[RetrievedChunk] = []
        for pos, item in enumerate(ordered_items, start=1):
            llm_ordered.append(
                RetrievedChunk(
                    rank=item.rank,
                    llm_position=pos,
                    rrf_score=item.rrf_score,
                    bm25_rank=item.bm25_rank,
                    semantic_rank=item.semantic_rank,
                    rapidfuzz_score=item.rapidfuzz_score,
                    chunk=item.chunk,
                    carepulse_source_id=item.carepulse_source_id,
                )
            )

        return {
            "query": query,
            "mode": "hybrid_faiss_bm25_rrf" if sem_rank_map else "lexical_bm25_rapidfuzz_rrf",
            "semantic_ready": bool(sem_rank_map),
            "eligible_count": len(eligible),
            "rapidfuzz_candidates": len(cand_ids),
            "rrf_k": rrf_k,
            "ranked": [r.to_dict() for r in ranked_items],
            "llm_ordered": [r.to_dict() for r in llm_ordered],
            "order_pattern": [r.rank for r in llm_ordered],
        }

    def status(self) -> dict[str, Any]:
        bm25_backend = (
            "pure_python_okapi"
            if self.bm25._engine is not None and self.bm25._engine.__class__.__name__ == "_PureBM25Okapi"
            else "rank_bm25"
        )
        return {
            "rapidfuzz_backend": "rapidfuzz" if _rf_fuzz is not None else "python_fallback",
            "bm25_backend": bm25_backend,
            "semantic_ready": self.semantic_ready,
            "faiss_vectors": self.faiss_store.count,
            "index_dir": str(self.index_dir),
            "rrf_k": self.config.rrf_k,
            "rapidfuzz_top_n": self.config.rapidfuzz_top_n,
            "include_ocr_draft_default": self.config.include_ocr_draft,
            "repo_stats": self.repo.stats(),
        }


class NursingCarePlanRetriever(BaseKnowledgeRetriever):
    """
    Adapter kết nối HybridRRFStrategy với cổng chuẩn BaseKnowledgeRetriever (Hexagonal Architecture).
    Cho phép CompositeHybridRetriever gọi chung với KG và Pharma RAG.
    """

    retriever_id = "nursing.cp03_hybrid_rag"
    domain_scope = "nurse"

    def __init__(self, strategy: HybridRRFStrategy | None = None):
        self.strategy = strategy or HybridRRFStrategy(CP03KnowledgeRepository())

    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> list[DomainRetrievedChunk]:
        res = self.strategy.retrieve(clean_query, top_k=top_k, **filters)
        out: list[DomainRetrievedChunk] = []
        for d in res.get("llm_ordered", []):
            out.append(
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
            )
        return out

