"""Truy xuất đoạn quy trình bằng chấm điểm từ khóa trong bộ nhớ (port từ gp1).

Giữ nguyên giao diện `search()` để sau này thay bằng tìm kiếm lai (vector + từ khóa) trong `core/rag/`.
"""
from dataclasses import dataclass
import logging
from typing import Any, List

from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk
from .knowledge import Chunk, cached_chunks
from .textnorm import fold

logger = logging.getLogger(__name__)

# Cách gọi thường ngày → từ khóa trong tài liệu (đã bỏ dấu)
SYNONYMS: dict[str, str] = {
    "thu tu": "trinh tu", "may buoc": "6 buoc", "bao nhieu buoc": "6 buoc", "cac buoc": "6 buoc",
    "te nga": "nga", "bi te": "bi nga", "loet ep": "loet ty de", "kim luon": "catheter",
    "xoay tro": "thay doi tu the", "kt cheo": "kiem tra cheo",
    "cach ly": "cach ly khong khi cach ly tiep xuc cach ly giot ban",
}
STOP = {"la", "gi", "cua", "cho", "khi", "thi", "co", "can", "phai", "nao", "the", "nhu", "va", "voi", "cac",
        "nhung", "mot", "toi", "ban", "duoc", "khong", "hay"}
MIN_SCORE = 3.0


@dataclass
class Hit:
    chunk: Chunk
    score: float
    doc_score: float
    section_score: float


def _expand(q: str) -> str:
    padded = f" {fold(q)} "
    for k, v in SYNONYMS.items():
        if f" {k} " in padded:
            padded += f"{v} "
    return padded


class Retriever(BaseKnowledgeRetriever):
    """
    Bộ truy xuất quy trình kỹ thuật điều dưỡng (CP03 SOP).
    Kế thừa chuẩn OOP từ `BaseKnowledgeRetriever`.
    """

    retriever_id = "nursing.cp03_retriever"
    domain_scope = "nurse"

    def __init__(self, chunks: list[Chunk] | tuple[Chunk, ...] | None = None):
        self.chunks = list(chunks if chunks is not None else cached_chunks())
        self._text = {c.id: f" {fold(c.section + ' ' + c.text)} " for c in self.chunks}

    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> List[RetrievedChunk]:
        # 1. Ưu tiên truy xuất từ UnifiedQdrantStore (collection carepulse_clinical_v1, domain="nursing")
        try:
            from core.infrastructure.vector import get_unified_vector_store
            q_store = get_unified_vector_store()
            qdrant_res = q_store.retrieve(clean_query, top_k=top_k, domain="nursing")
            if qdrant_res:
                return qdrant_res
        except Exception as e:
            logger.debug("UnifiedQdrantStore retrieve failed in NurseProcedureRetriever: %s", e)

        # 2. Fallback sang lexical text matching
        hits = self.search(clean_query, top_k=top_k)
        if not self.confident(hits):
            return []
        return [
            RetrievedChunk(
                chunk_id=h.chunk.id,
                source_id=h.chunk.source_id,
                title=h.chunk.doc_title,
                section=h.chunk.section,
                text=h.chunk.text,
                score=float(h.score),
                strategy="lexical_sop",
                page=h.chunk.page,
                metadata={"doc_code": h.chunk.doc_code, "version": h.chunk.version},
            )
            for h in hits
        ]

    def search(self, query: str, top_k: int = 5) -> list[Hit]:
        q = _expand(query)
        tokens = {t for t in q.split() if t not in STOP and len(t) > 1}
        hits: list[Hit] = []
        for c in self.chunks:
            ds = sum(2 * len(k.split()) for k in c.doc_keywords_folded if f" {k} " in q)
            ss = sum(len(k.split()) for k in c.keywords_folded if f" {k} " in q)
            overlap = sum(1 for t in tokens if f" {t} " in self._text[c.id])
            score = ss + ds + 0.25 * overlap if ss > 0 else 0.5 * ds + 0.25 * overlap
            if ds or ss:
                hits.append(Hit(c, score, ds, ss))
        per_doc: dict[str, int] = {}
        for h in hits:  # nhiều mục của cùng tài liệu cùng khớp → tài liệu đó đúng chủ đề hơn
            if h.section_score > 0:
                per_doc[h.chunk.doc_code] = per_doc.get(h.chunk.doc_code, 0) + 1
        for h in hits:
            h.score += 0.5 * max(0, per_doc.get(h.chunk.doc_code, 0) - 1)
        hits.sort(key=lambda h: (-h.score, h.chunk.id))
        return hits[:top_k]

    def confident(self, hits: list[Hit]) -> bool:
        if not hits:
            return False
        top = hits[0]
        return top.score >= MIN_SCORE and (top.doc_score > 0 or top.section_score >= 2)

    def document(self, code: str) -> list[Chunk]:
        return [c for c in self.chunks if c.doc_code == code]

    def documents(self) -> list[dict]:
        seen: dict[str, dict] = {}
        for c in self.chunks:
            d = seen.setdefault(c.doc_code, {"code": c.doc_code, "title": c.doc_title, "version": c.version,
                                             "effectiveFrom": c.effective_from, "owner": c.owner, "sections": 0})
            d["sections"] += 1
        return list(seen.values())


NurseProcedureRetriever = Retriever
