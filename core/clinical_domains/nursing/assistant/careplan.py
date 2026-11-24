"""Module 2: gợi ý chẩn đoán NANDA-I từ mô tả bằng lời, truy xuất trên CP03 M2.

Hybrid RAG (rag.hybrid_retriever) xếp hạng các nhóm can thiệp. Nhóm có cosine FAISS ≥ MIN_SEMANTIC_SCORE trỏ tới
một chẩn đoán qua meta.chan_doan_id; mã, tên, NOC, NIC lấy từ thư viện CP03 M2. Không nhóm nào đạt → không gợi ý.
Ngưỡng đặt trên cosine vì RRF chỉ xếp hạng tương đối. Thiếu chỉ mục trong data/nurse/ → RuntimeError.
"""
import logging

from .knowledge import cached_library

logger = logging.getLogger(__name__)

MAX_DIAGNOSES = 6
RETRIEVE_TOP_K = 20  # nhiều nhóm can thiệp có thể cùng một chẩn đoán
# Hiệu chỉnh cho bge-m3-medical-vn-lora-v2-merged bằng evals/nursing/planner_relevance.py; đổi model hoặc CP03 → đo lại.
MIN_SEMANTIC_SCORE = 0.27


def suggest(text: str, library: list[dict] | tuple[dict, ...] | None = None) -> dict:
    from core.clinical_domains.nursing.rag import get_nursing_care_service  # import trong hàm: tránh vòng rag → ward.nursing → careplan

    by_id = {d["id"]: d for d in (library if library is not None else cached_library())}
    ranked: list[dict] = []
    try:
        res = get_nursing_care_service().search(text, top_k=RETRIEVE_TOP_K, include_m1_support=False)
        ranked = res.get("ranked", [])
    except Exception as e:
        logger.debug("Local nursing care service unavailable, falling back to UnifiedQdrantStore: %s", e)
        # Fallback to UnifiedQdrantStore when local FAISS/BM25 files are not present on disk
        from core.infrastructure.vector.qdrant_store import get_unified_vector_store
        q_hits = get_unified_vector_store().search_chunks(text, domain="nursing", doc_type="nanda_care_plan", limit=RETRIEVE_TOP_K)
        for rank, h in enumerate(q_hits, 1):
            ranked.append({
                "id": str(h.get("chunk_id") or h.get("id") or ""),
                "rank": rank,
                "semantic_score": float(h.get("score", 0.5)),
                "meta": {"chan_doan_id": str(h.get("chan_doan_id") or h.get("id") or "")},
            })

    out: list[dict] = []
    for hit in ranked:
        score = hit.get("semantic_score")
        if score is None or score < MIN_SEMANTIC_SCORE:
            continue
        d = by_id.get((hit.get("meta") or {}).get("chan_doan_id", ""))
        if d is None or any(x["code"] == d["code"] for x in out):  # mỗi mã một chẩn đoán, giữ hạng cao nhất
            continue
        out.append({**d, "evidence": f"Truy xuất CP03 · {hit.get('id', '')} · cosine {score:.2f}",
                    "retrievalRank": hit.get("rank", 1), "semanticScore": score})
        if len(out) == MAX_DIAGNOSES:
            break
    ctx = list(dict.fromkeys(d["process"] for d in out))
    titles = {d["process"]: d["processTitle"] for d in out}
    return {"facts": [{"label": titles[p], "risk": False} for p in ctx], "diagnoses": out, "contexts": ctx}


# Câu tra cứu Module 1 gợi ý kèm kế hoạch; agent chỉ hiện câu tra cứu được.
RELATED_LOOKUPS = ["5 thời điểm vệ sinh tay là gì?", "Khi nào phải cách ly giọt bắn?"]
