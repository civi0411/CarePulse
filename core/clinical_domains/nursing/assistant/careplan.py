"""Module 2: gợi ý chẩn đoán điều dưỡng từ mô tả bằng lời thường, bằng truy xuất RAG trên CP03 M2.

Mô tả → Hybrid RAG (RapidFuzz Top-50 → BM25 + FAISS embedding → RRF) trên các nhóm can thiệp có cấu trúc
→ mã chẩn đoán (meta.chan_doan_id) theo thứ tự xếp hạng → mã, tên, NOC, NIC lấy từ thư viện CP03 M2.
Không có luật nối dấu hiệu hay regex trích dấu hiệu. Thiếu chỉ mục BM25/FAISS trong data/nurse/ → RuntimeError.

Từ chối khi không có căn cứ: chỉ nhận nhóm can thiệp có cosine (truy vấn ↔ đoạn, FAISS) ≥ MIN_SEMANTIC_SCORE.
RRF chỉ xếp hạng tương đối nên không dùng làm ngưỡng; không nhóm nào đạt → không gợi ý chẩn đoán nào.
"""
from .knowledge import cached_library

MAX_DIAGNOSES = 6
RETRIEVE_TOP_K = 20  # số nhóm can thiệp lấy về; nhiều nhóm có thể cùng một chẩn đoán
# Hiệu chỉnh 21/11/2026 trên model bge-m3-medical-vn-lora-v2-merged (đổi model hoặc kho CP03 → đo lại):
#   14 câu ngoài lĩnh vực (thuế, thời tiết, email…): cosine cao nhất 0.2297
#   15 mô tả ca bệnh (gồm 5 ca ward): 0.2513 (ca ổn định chờ xuất viện) rồi cụm từ 0.3065 tới 0.5897
# Ngưỡng nằm giữa câu ngoài lĩnh vực cao nhất và cụm mô tả có vấn đề điều dưỡng thấp nhất.
MIN_SEMANTIC_SCORE = 0.27


def suggest(text: str, library: list[dict] | tuple[dict, ...] | None = None) -> dict:
    from core.clinical_domains.nursing.rag import get_nursing_care_service  # nạp lười: rag → ward.nursing → đây

    by_id = {d["id"]: d for d in (library if library is not None else cached_library())}
    res = get_nursing_care_service().search(text, top_k=RETRIEVE_TOP_K, include_m1_support=False)
    out: list[dict] = []
    for hit in res["ranked"]:
        score = hit["semantic_score"]
        if score is None or score < MIN_SEMANTIC_SCORE:
            continue
        d = by_id.get((hit.get("meta") or {}).get("chan_doan_id", ""))
        if d is None or any(x["code"] == d["code"] for x in out):  # mỗi mã một chẩn đoán, giữ hạng cao nhất
            continue
        out.append({**d, "evidence": f"Truy xuất CP03 · {hit['id']} · cosine {score:.2f}",
                    "retrievalRank": hit["rank"], "semanticScore": score})
        if len(out) == MAX_DIAGNOSES:
            break
    ctx = list(dict.fromkeys(d["process"] for d in out))
    titles = {d["process"]: d["processTitle"] for d in out}
    return {"facts": [{"label": titles[p], "risk": False} for p in ctx], "diagnoses": out, "contexts": ctx}


# Ba module nối với nhau: kế hoạch dẫn tới quy trình liên quan (Module 1). Chỉ giữ câu tra cứu được.
RELATED_LOOKUPS = ["5 thời điểm vệ sinh tay là gì?", "Khi nào phải cách ly giọt bắn?"]
