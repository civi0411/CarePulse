"""Dịch vụ Trợ lý Dược lâm sàng (OOP PharmacistAssistant) & lượt hỏi đáp soát y lệnh.
THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Các bước gọi tuần tự (không dùng tool calling):
  nhận diện thuốc -> tra bảng (chống chỉ định QĐ 5948, tương tác DDInter, liều theo Clcr; luật cố định)
  -> truy xuất + rerank -> LLM soạn câu trả lời có trích nguồn -> kiểm trích dẫn và số liệu.
Không lưu câu hỏi, y lệnh hay câu trả lời ở bất cứ đâu (docs/PRIVACY.md).
"""
from __future__ import annotations

import logging

from core.infrastructure.llm import client as llm
from ..rag import bhyt, contraindicated, engine as _engine_mod, interactions, renal
from ..rag.drugs import BY_KEY, detect
from ..rag.retrieve import retrieve_for_order
from . import answer, evidence

logger = logging.getLogger(__name__)


class PharmacistAssistant:
    """Trợ lý Dược lâm sàng hướng đối tượng (Deterministic Lookup Tables + Hybrid RAG)."""

    def __init__(self, engine_provider=None):
        self._engine_provider = engine_provider
        self._contra_table: dict | None = None
        self._renal_table: dict | None = None
        self._bhyt_table: dict | None = None
        self._tables_loaded = False

    def _ensure_tables(self) -> None:
        if not self._tables_loaded:
            self._contra_table = contraindicated.load()
            self._renal_table = renal.load()
            self._bhyt_table = bhyt.load()
            self._tables_loaded = True

    def review_tables(self, question: str = "", order_text: str = "") -> dict:
        """Tra cứu 4 bảng luật cố định (QĐ 5948, DDInter 2.0, QĐ 2147 Clcr, BHYT TT 20/2022) độc lập với GPU/Qdrant."""
        self._ensure_tables()
        text = f"{order_text}\n{question}".strip()
        found = detect(text)
        ddi = interactions.check(found)
        contra = contraindicated.lookup(found, text, self._contra_table) if self._contra_table else None
        dosing = (
            renal.lookup(found, text, self._renal_table)
            if self._renal_table and renal.wants_renal(text)
            else None
        )
        insured = (
            bhyt.lookup(found, text, self._bhyt_table)
            if self._bhyt_table and bhyt.wants_bhyt(text)
            else None
        )
        source_ids: list[str] = []
        if contra and contra.get("source_id"):
            source_ids.append(contra["source_id"])
        if ddi:
            source_ids.append("S-DDINTER")
        if dosing and dosing.get("source_id"):
            source_ids.append(dosing["source_id"])
        if insured and insured.get("source_id"):
            source_ids.append(insured["source_id"])
        kg_facts: list[dict] = []
        try:
            from core.infrastructure.kg.service import kg_service
            kg_facts = kg_service.retrieve_drug_graph_facts(found)
            if kg_facts and "src-pharmacist-safety-grid" not in source_ids:
                source_ids.append("src-pharmacist-safety-grid")
        except Exception:
            kg_facts = []
        return {
            "drugs": [{"key": k, "vi": BY_KEY[k].vi} for k in found],
            "contraindications": contra,
            "interactions": ddi,
            "renal": dosing,
            "bhyt": insured,
            "kg_facts": kg_facts,
            "source_ids": source_ids,
        }

    def ask(self, question: str, order_text: str = "", use_llm: bool | None = None) -> dict:
        try:
            eng = (self._engine_provider or _engine_mod.get_engine)()
            with eng.lock:
                found, hits = retrieve_for_order(
                    eng.client, eng.embedder, order_text, question, eng.reranker, name=eng.collection
                )
            ddi = interactions.check(found)
            text = f"{order_text}\n{question}"
            contra = contraindicated.lookup(found, text, eng.contra_table) if eng.contra_table else None
            dosing = renal.lookup(found, text, eng.renal_table) if eng.renal_table and renal.wants_renal(text) else None
            insured = bhyt.lookup(found, text, eng.bhyt_table) if eng.bhyt_table and bhyt.wants_bhyt(text) else None
        except Exception as e:
            tbl_res = self.review_tables(question=question, order_text=order_text)
            return {
                **tbl_res,
                "verify_with": [],
                "llm_used": False,
                "passages": [],
                "unverified": [],
                "answer": None,
                "sources": [{"source_id": sid, "title": sid} for sid in tbl_res.get("source_ids", [])],
                "mode": "deterministic_lookup",
                "ok": True,
                "warning": f"Kho vector RAG tạm thời không khả dụng ({e.__class__.__name__}). Đã kích hoạt chế độ tra cứu luật cố định 4 bảng an toàn (QĐ 5948, DDInter, QĐ 2147, TT 20/2022)."
            }
        facts = (
            ([_contra_fact(contra, p) for p in contra["pairs"]] if contra else [])
            + [_ddi_fact(r) for r in ddi]
            + ([_renal_fact(dosing, r) for r in dosing["rows"]] if dosing else [])
            + (_bhyt_facts(insured) if insured else [])
        )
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
        if res["ok"] and res.get("answer"):
            from core.infrastructure.llm.verifier import post_llm_verifier
            fact_cat: dict[str, str] = {}
            crit_facts: dict[str, list[str]] = {}
            for i, f in enumerate(facts, 1):
                fid = f.get("fact_id") or f"{f.get('source_id', 'FACT')}-{i}"
                fact_cat[fid] = f.get("text", "")
                if "chống chỉ định" in f.get("text", "").lower() or "chặn" in f.get("text", "").lower():
                    crit_facts[fid] = ["chống chỉ định"]
            for j, h in enumerate(hits, 1):
                fact_cat[f"FACT-PASSAGE-{j}"] = str(h.get("text") or "")
            try:
                from core.infrastructure.kg.service import kg_service
                for k_idx, kf in enumerate(kg_service.retrieve_drug_graph_facts(found), 1):
                    fact_cat[f"FACT-KG-{k_idx}"] = str(kf.get("text") or "")
            except Exception as exc:
                logger.debug("KG facts enrichment skipped in PharmacistAssistant.ask: %s", exc)
            report = post_llm_verifier.verify_or_fallback(
                res["answer"],
                fact_catalog=fact_cat,
                critical_safety_facts=crit_facts or None,
            )
            res["answer"] = report.final_text
            res["post_llm_report"] = report.model_dump()
        if res["ok"] and res["sources"]:
            with eng.lock:   # reranker dùng chung GPU
                res["citations"] = evidence.cite(res["answer"], hits, facts, eng.reranker)
            evidence.attach(res["sources"], hits, res["answer"], citations=res["citations"])
        return {**out, **res, "llm_used": True}


pharmacist_assistant = PharmacistAssistant()


def ask(question: str, order_text: str = "", use_llm: bool | None = None) -> dict:
    return pharmacist_assistant.ask(question, order_text, use_llm)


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
