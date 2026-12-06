"""Truy xuất: nhận diện tên thuốc -> hybrid search -> rerank -> top K."""
from __future__ import annotations

import re

from . import config, drugs, store
from .store import Embedder


def detect_drugs(query: str) -> list[str]:
    """Tên tiếng Việt, biệt dược -> hoạt chất (generic name tiếng Anh). Xem drugs.py."""
    return drugs.detect(query)


class Reranker:
    """Cross-encoder chấm điểm từng cặp (câu hỏi, đoạn). Cần tải model."""

    def __init__(self, model_name: str = config.RERANK_MODEL) -> None:
        from FlagEmbedding import FlagReranker

        try:
            self.model = FlagReranker(model_name, use_fp16=True)
        except OSError as e:
            raise RuntimeError(
                f"RERANK_MODEL='{model_name}' không nạp được ({e.__class__.__name__}). Reranker chạy cục bộ; "
                "xoá dòng RERANK_MODEL trong .env để dùng mặc định BAAI/bge-reranker-v2-m3.") from None

    def score(self, query: str, passages: list[str]) -> list[float]:
        scores = self.model.compute_score([[query, p] for p in passages], normalize=True)
        return [scores] if isinstance(scores, float) else list(scores)


def retrieve(client, embedder: Embedder, query: str, reranker: Reranker | None = None,
             top_k: int = config.TOP_K, name: str = config.COLLECTION,
             drug_filter: list[str] | None = None, doc_types: list[str] | None = None) -> list[dict]:
    """Trả về tối đa top_k đoạn, mỗi đoạn kèm đủ metadata nguồn và link.

    Không truyền drug_filter thì tự nhận diện thuốc trong câu hỏi.
    Có reranker: đoạn tốt nhất dưới MIN_RERANK_SCORE thì trả rỗng; các đoạn khác giữ khi đạt
    KEEP_RERANK_SCORE hoặc RERANK_RELATIVE lần điểm đoạn tốt nhất (xem config.py). Kết quả rỗng nghĩa là
    "không tìm thấy nguồn", bên gọi không được tự trả lời.
    """
    found = detect_drugs(query) if drug_filter is None else drug_filter
    hits = store.hybrid_search(client, embedder, query, drugs=found or None,
                               doc_types=doc_types, name=name)
    if not hits:
        return []
    if reranker is None:
        return hits[:top_k]
    scores = reranker.score(query, [h["text"] for h in hits])
    for h, s in zip(hits, scores):
        h["rerank_score"] = float(s)
    hits.sort(key=lambda h: h["rerank_score"], reverse=True)
    best = hits[0]["rerank_score"]
    if best < config.MIN_RERANK_SCORE:
        return []
    cut = min(config.KEEP_RERANK_SCORE, config.RERANK_RELATIVE * best)
    return [h for h in hits if h["rerank_score"] >= cut][:top_k]


# Ý định trong câu hỏi -> cụm từ khoá tiếng Anh thêm vào truy vấn. Nhãn thuốc, LiverTox, LactMed là tiếng Anh;
# câu hỏi tiếng Việt dài, gộp nhiều ý cho điểm rerank thấp. Đây là luật cố định, không dùng LLM.
_INTENTS = [
    (re.compile(r"tương tác|dùng chung|phối hợp|interact", re.I), "drug interactions{others}"),
    (re.compile(r"egfr|clcr|thanh thải|suy thận|chức năng thận", re.I), "dosage adjustment in renal impairment"),
    (re.compile(r"dị ứng|phản vệ|allerg", re.I), "hypersensitivity allergic reactions cross-reactivity"),
    (re.compile(r"\bliều\b|tối đa|\bdose", re.I), "dosage and administration"),
    (re.compile(r"có thai|mang thai|thai kỳ|pregnan", re.I), "use in pregnancy"),
    (re.compile(r"cho con bú|bú mẹ|lactat", re.I), "lactation breastfeeding"),
    (re.compile(r"\bgan\b|men gan|hepat", re.I), "hepatotoxicity liver injury"),
    (re.compile(r"\bqt\b|loạn nhịp", re.I), "QT prolongation"),
]
_ITEM = re.compile(r"^\s*(\d+[.)]|[-•*+])\s*")   # dòng thuốc đánh số hoặc gạch đầu dòng


def aspects(question: str, others: list[str]) -> str:
    with_others = f" with {', '.join(others)}" if others else ""
    return "; ".join(text.format(others=with_others) for pat, text in _INTENTS if pat.search(question))


def retrieve_for_order(client, embedder: Embedder, order_text: str, question: str,
                       reranker: Reranker | None = None, name: str = config.COLLECTION
                       ) -> tuple[list[str], list[dict]]:
    """Truy xuất cho một y lệnh nhiều dòng thuốc kèm câu hỏi của dược sĩ.

    Mỗi thuốc tìm riêng: tên hoạt chất + ý định của câu hỏi (tiếng Anh) + câu hỏi + dòng y lệnh của
    thuốc đó + bối cảnh (chẩn đoán, eGFR, dị ứng). Cộng thêm đoạn hướng dẫn điều trị.
    Mỗi thuốc có ít nhất đoạn tốt nhất của nó, phần còn lại lấy theo điểm rerank, tổng không quá MAX_SOURCES.
    Trả về (danh sách hoạt chất nhận diện được, các đoạn nguồn).
    """
    found = detect_drugs(f"{order_text}\n{question}")
    lines = [ln.strip() for ln in order_text.splitlines() if ln.strip()]
    context = " ".join(ln for ln in lines if not _ITEM.match(ln))[:300]
    if len(found) <= 1:
        focus = f"{found[0]}: {aspects(question, [])}\n" if found else ""
        query = f"{focus}{question}\n{order_text}".strip()
        return found, retrieve(client, embedder, query, reranker, name=name, drug_filter=found)

    candidates: dict[str, dict] = {}
    picked: dict[str, dict] = {}
    for key in found:
        line = next((ln for ln in lines if _ITEM.match(ln) and key in detect_drugs(ln)), "")
        others = [k for k in found if k != key]
        query = f"{key}: {aspects(question, others)}\n{question}\n{line}\n{context}".strip()
        hits = retrieve(client, embedder, query, reranker, top_k=3, name=name, drug_filter=[key])
        if hits:
            picked.setdefault(hits[0]["chunk_id"], hits[0])
        for h in hits:
            candidates.setdefault(h["chunk_id"], h)
    names_vi = " ".join(drugs.BY_KEY[k].vi for k in found)
    for h in retrieve(client, embedder, f"{question}\n{context}\n{names_vi}".strip(), reranker, top_k=2,
                      name=name, drug_filter=[], doc_types=["guideline"]):
        candidates.setdefault(h["chunk_id"], h)
    for h in sorted(candidates.values(), key=lambda h: h.get("rerank_score", h.get("score", 0.0)), reverse=True):
        if len(picked) >= config.MAX_SOURCES:
            break
        picked.setdefault(h["chunk_id"], h)
    return found, list(picked.values())[:config.MAX_SOURCES]
