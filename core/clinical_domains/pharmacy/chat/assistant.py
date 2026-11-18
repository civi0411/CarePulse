"""Một lượt hỏi đáp của chatbox soát y lệnh. THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Các bước gọi tuần tự (không dùng tool calling):
  nhận diện thuốc -> tra bảng (chống chỉ định QĐ 5948, tương tác DDInter, liều theo Clcr; luật cố định)
  -> truy xuất + rerank -> LLM soạn câu trả lời có trích nguồn -> kiểm trích dẫn và số liệu.
Không lưu câu hỏi, y lệnh hay câu trả lời ở bất cứ đâu (docs/PRIVACY.md).
"""
from __future__ import annotations

from core.infrastructure.llm import client as llm
from ..rag import bhyt, contraindicated, interactions, renal
from ..rag.drugs import BY_KEY
from ..rag.engine import get_engine
from ..rag.retrieve import retrieve_for_order
from . import answer, evidence


def ask(question: str, order_text: str = "", use_llm: bool | None = None) -> dict:
    eng = get_engine()
    with eng.lock:
        found, hits = retrieve_for_order(eng.client, eng.embedder, order_text, question,
                                         eng.reranker, name=eng.collection)
    ddi = interactions.check(found)
    text = f"{order_text}\n{question}"
    contra = contraindicated.lookup(found, text, eng.contra_table) if eng.contra_table else None
    dosing = renal.lookup(found, text, eng.renal_table) if eng.renal_table and renal.wants_renal(text) else None
    insured = bhyt.lookup(found, text, eng.bhyt_table) if eng.bhyt_table and bhyt.wants_bhyt(text) else None
    facts = (([_contra_fact(contra, p) for p in contra["pairs"]] if contra else [])
             + [_ddi_fact(r) for r in ddi]
             + ([_renal_fact(dosing, r) for r in dosing["rows"]] if dosing else [])
             + (_bhyt_facts(insured) if insured else []))
    out = {
        "drugs": [{"key": k, "vi": BY_KEY[k].vi} for k in found],
        "contraindications": contra,
        "interactions": ddi,
        "renal": dosing,
        "bhyt": insured,
        "verify_with": answer.verify_with(hits),
        "llm_used": False,
        "passages": [_passage(h, i) for i, h in enumerate(hits, 1)],
        "unverified": [],
    }
    if not hits and not facts:
        return {**out, "answer": answer.NOT_FOUND, "sources": [], "ok": True}
    if not (llm.ready() if use_llm is None else use_llm):
        return {**out, "answer": None, "sources": [], "ok": True}
    res = answer.generate(question, hits, order_text, facts)
    if res["ok"] and res["sources"]:
        with eng.lock:   # reranker dùng chung GPU
            res["citations"] = evidence.cite(res["answer"], hits, facts, eng.reranker)
        evidence.attach(res["sources"], hits, res["answer"], citations=res["citations"])
    return {**out, **res, "llm_used": True}


def _contra_fact(contra: dict, p: dict) -> dict:
    return {"source_id": contra["source_id"],
            "title": "Danh mục tương tác thuốc chống chỉ định (QĐ 5948/QĐ-BYT, tra bảng)",
            "section": f"STT {p['stt']}: {p['a']} + {p['b']}",
            "text": (f"Cặp thuộc danh mục tương tác thuốc chống chỉ định. Cơ chế: {p['mechanism']} "
                     f"Hậu quả: {p['consequence']} Xử trí: {p['management']}").replace("\n", " "),
            "url": contra["url"], "published_date": contra["published_date"], "license": contra["license"]}


def _ddi_fact(r: dict) -> dict:
    return {"source_id": "S-DDINTER", "title": "DDInter 2.0 (tra bảng)", "section": f"{r['part_a']} + {r['part_b']}",
            "text": f"Mức {r['level']} ({r['level_vi']}). Bảng chỉ cho mức độ, không có cơ chế hay cách xử trí.",
            "url": r["url"], "retrieved_at": r["retrieved_at"], "license": r["license"]}


def _bhyt_facts(insured: dict) -> list[dict]:
    """Có/không trong danh mục, đường dùng, có điều kiện hay không. Không đưa câu điều kiện (không có trong bảng)."""
    base = {"source_id": insured["source_id"], "title": "Danh mục thuốc BHYT (Phụ lục I, TT 20/2022/TT-BYT, tra bảng)",
            "url": insured["pdf_url"], "license": insured["license"]}   # chưa có bản lưu: tải PDF gốc, xem trang ghi kèm
    view = insured.get("view_url")
    facts = []
    for r in insured["rows"]:
        routes = "; ".join(x["route"] for x in r["routes"])
        cond = (f"có điều kiện thanh toán riêng (xem bản gốc, trang {r['page']})" if r["has_condition"]
                else "không ghi điều kiện thanh toán riêng")
        url = f"{view}#page={r['page']}" if view else base["url"]   # bấm nguồn: mở đúng trang của dòng này
        facts.append({**base, "url": url, "section": f"STT {r['stt']} – {r['name']}", "page": r["page"],
                      "text": f"Có trong danh mục BHYT. Đường dùng: {routes}. {cond}."})
    for d in insured["not_found"]:
        facts.append({**base, "section": d["vi"],
                      "text": "Không thấy trong Phụ lục I khi đối chiếu theo tên hoạt chất (cần dược sĩ xác nhận)."})
    return facts


def _cell(value: str, page: int) -> str:
    """Ô trống có thể do bảng gốc bỏ trống hoặc do tách PDF sai: báo thiếu dữ liệu, không để LLM suy ra."""
    return value or f"ô trống (thiếu dữ liệu, dược sĩ đối chiếu trang {page})"


def _renal_fact(dosing: dict, row: dict) -> dict:
    p = row["page"]
    return {"source_id": dosing["source_id"], "title": "Bảng liều theo Clcr (Phụ lục 1, QĐ 2147/QĐ-BYT)",
            "section": f"{row['name']} – {row['route']}",
            "text": (f"Liều thường dùng: {_cell(row['usual'], p)}. Clcr >50-90 ml/ph: {_cell(row['clcr_50_90'], p)}. "
                     f"Clcr 10-50 ml/ph: {_cell(row['clcr_10_50'], p)}. Clcr <10 ml/ph: {_cell(row['clcr_lt10'], p)}."),
            "url": f"{dosing['url'].split('#')[0]}#page={row['page']}", "page": row["page"],
            "retrieved_at": dosing["retrieved_at"], "license": dosing["license"]}


def _passage(h: dict, n: int) -> dict:
    """Đoạn nguồn trả cho giao diện. Văn bản rút gọn, kèm link và giấy phép."""
    return {
        "n": n, "source_id": h["source_id"], "title": h["doc_title"], "section": h["section_title"],
        "page": h.get("page"), "url": h["url"], "doc_type": h["doc_type"], "lang": h["lang"],
        "license": h.get("license"), "published_date": h.get("published_date"), "retrieved_at": h.get("retrieved_at"),
        "score": round(h.get("rerank_score", h.get("score", 0.0)), 3),
        "excerpt": h["text"][:400] + ("…" if len(h["text"]) > 400 else ""),
    }
