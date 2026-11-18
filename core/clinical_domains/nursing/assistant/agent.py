"""Trợ lý điều dưỡng: lọc định danh → phân loại → module → hậu kiểm → luồng sự kiện AG-UI (port từ gp1).

Agent CHỈ CÓ CÔNG CỤ ĐỌC: tìm tài liệu, đối chiếu thư viện. Không ghi y lệnh, không gọi EMR, không gọi LLM ngoài.
Câu hỏi gốc chưa lọc KHÔNG xuất hiện trong sự kiện, nhật ký hay trạng thái dùng chung (Bất biến 4).
"""
import re
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

from core.infrastructure.governance.pii_redactor import pii_redactor

from . import careplan
from .guards import grounded, sanitize_output
from .retrieval import Retriever
from .router import classify

MODULES = {1: "Tra cứu quy trình", 2: "Kế hoạch chăm sóc", 3: "Kiểm tra y lệnh thuốc"}
INTENT_MODULE = {"lookup": 1, "care_plan": 2, "med_order": 3}
MED_ORDER_SOURCE = {
    "key": "drug_criteria", "label": "Bộ tiêu chí kiểm tra y lệnh do Khoa Dược duyệt",
    "usedBy": "Module 3 · Kiểm tra y lệnh", "linked": False,
    "fallback": "Module tắt: không kiểm tra y lệnh khi chưa có bộ tiêu chí được duyệt",
}


def _ev(type_: str, **data) -> dict:
    return {"type": type_, **data}


@dataclass
class RunRecord:
    """Tóm tắt một lượt để ghi nhật ký kiểm toán (không chứa câu hỏi)."""
    message_id: str = ""
    phi_labels: list[str] = field(default_factory=list)
    intent: str = ""
    module: int | None = None
    source_ids: list[str] = field(default_factory=list)
    found: bool | None = None
    latency_ms: int = 0
    error: str | None = None


class NurseAssistant:
    def __init__(self, retriever: Retriever | None = None, library: list[dict] | None = None):
        self.retriever = retriever or Retriever()
        self.library = library

    def _citation(self, n: int, c) -> dict:
        return {"n": n, "chunkId": c.id, "sourceId": c.source_id, "docCode": c.doc_code, "docTitle": c.doc_title,
                "version": c.version, "effectiveFrom": c.effective_from, "section": c.section, "page": c.page}

    def lookup(self, q: str) -> dict:
        r = self.retriever
        hits = r.search(q)
        if not r.confident(hits):
            return {"kind": "lookup", "found": False, "documentCount": len(r.documents())}
        top = hits[0]
        srcs = [top]
        second = next((h for h in hits[1:] if h.section_score > 0 and h.score >= top.score * 0.6), None)
        if second:
            srcs.append(second)
        groups, citations = [], []
        for h in srcs:
            c = h.chunk
            points = [p for p in c.answer_points if grounded(p, [c.text])]  # chỉ giữ ý khớp đoạn nguồn
            if not points:
                continue
            n = len(citations) + 1
            citations.append(self._citation(n, c))
            groups.append({"cite": n, "points": points})
        if not citations:
            return {"kind": "lookup", "found": False, "documentCount": len(r.documents())}
        used = {c["chunkId"] for c in citations}
        follow = []
        for c in r.document(top.chunk.doc_code):  # gợi ý hỏi tiếp: mục khác cùng tài liệu, chỉ khi tra được đúng mục đó
            if c.id in used:
                continue
            fq = f"{re.sub(r'^[0-9.]+\s*', '', c.section)}?"
            got = r.search(fq)
            if r.confident(got) and got[0].chunk.id == c.id:
                follow.append(fq)
        return {"kind": "lookup", "found": True, "mode": "extractive", "groups": groups, "citations": citations,
                "followUps": follow[:3]}

    def care_plan(self, q: str) -> dict:
        s = careplan.suggest(q, self.library)
        related = [x for x in careplan.RELATED_LOOKUPS if self.retriever.confident(self.retriever.search(x))]
        return {"kind": "care_plan", "facts": s["facts"], "diagnoses": s["diagnoses"], "related": related if s["diagnoses"] else []}

    def run(self, message: str, thread_id: str | None = None, record: RunRecord | None = None, case_tools=None) -> Iterator[dict]:
        """case_tools: ngữ cảnh ca bệnh đã gắn (core.clinical_domains.nursing.ward.chat.CaseTools) hoặc None khi hỏi kiến thức chung."""
        rec = record if record is not None else RunRecord()
        t0 = time.perf_counter()
        thread_id = thread_id or uuid.uuid4().hex
        run_id = uuid.uuid4().hex
        yield _ev("RUN_STARTED", threadId=thread_id, runId=run_id)
        try:
            yield _ev("STEP_STARTED", stepName="redact_identifiers")
            ts = time.perf_counter()
            scrubbed = pii_redactor.scrub(message.strip())
            rec.phi_labels = scrubbed.found
            yield _ev("STEP_FINISHED", stepName="redact_identifiers", durationMs=int((time.perf_counter() - ts) * 1000))
            q = scrubbed.text
            yield _ev("CUSTOM", name="user_message", value={"text": q, "redacted": scrubbed.found})

            yield _ev("STEP_STARTED", stepName="classify")
            ts = time.perf_counter()
            intent = classify(q, self.retriever) if q else "out_of_scope"
            module = INTENT_MODULE.get(intent)
            view = case_tools.route(q) if case_tools is not None and q else None
            if case_tools is not None and not view and intent == "care_plan":
                view = "plan"  # đã gắn ca: kế hoạch dựng từ hồ sơ ca, không cần mô tả lại bằng lời
            if view:
                intent = f"case_{view}"
                module = None
            rec.intent, rec.module = intent, module
            yield _ev("STEP_FINISHED", stepName="classify", intent=intent, module=module,
                      durationMs=int((time.perf_counter() - ts) * 1000))
            msg = uuid.uuid4().hex
            rec.message_id = msg

            if view:
                tc = uuid.uuid4().hex[:12]
                yield _ev("TOOL_CALL_START", toolCallId=tc, toolCallName=f"case.{view}")
                answer = case_tools.answer(view)
                yield _ev("TOOL_CALL_END", toolCallId=tc)
                module = answer["module"]
                rec.found = True
                rec.source_ids = sorted(answer.get("sources", {}))
            elif intent == "lookup":
                tc = uuid.uuid4().hex[:12]
                yield _ev("TOOL_CALL_START", toolCallId=tc, toolCallName="search_approved_documents")
                answer = self.lookup(q)
                yield _ev("TOOL_CALL_END", toolCallId=tc)
                rec.found = answer["found"]
                rec.source_ids = [c["sourceId"] for c in answer.get("citations", [])]
            elif intent == "care_plan":
                tc = uuid.uuid4().hex[:12]
                yield _ev("TOOL_CALL_START", toolCallId=tc, toolCallName="match_nanda_library")
                answer = self.care_plan(q)
                yield _ev("TOOL_CALL_END", toolCallId=tc)
                rec.found = bool(answer["diagnoses"])
                rec.source_ids = [d["id"] for d in answer["diagnoses"]]
            elif intent == "med_order":
                answer = {"kind": "not_linked", "source": MED_ORDER_SOURCE}
            elif intent == "greeting":
                answer = {"kind": "intro"}
            else:
                answer = {"kind": "out_of_scope"}

            answer = sanitize_output({**answer, "module": module, "moduleName": answer.get("moduleName") or MODULES.get(module)})
            yield _ev("TEXT_MESSAGE_START", messageId=msg, role="assistant")
            yield _ev("CUSTOM", name="answer", value={"messageId": msg, **answer})
            yield _ev("TEXT_MESSAGE_END", messageId=msg)
            yield _ev("RUN_FINISHED", threadId=thread_id, runId=run_id)
        except Exception as e:  # noqa: BLE001 — không để lộ chi tiết nội bộ ra giao diện
            rec.error = type(e).__name__
            yield _ev("RUN_ERROR", message="Trợ lý gặp lỗi khi xử lý yêu cầu.", code=type(e).__name__)
        finally:
            rec.latency_ms = int((time.perf_counter() - t0) * 1000)
