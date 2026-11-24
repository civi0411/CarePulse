"""Trợ lý điều dưỡng: lọc định danh → định tuyến (mô hình ra quyết định) → module → hậu kiểm → luồng sự kiện AG-UI.

Agent CHỈ CÓ CÔNG CỤ ĐỌC: tìm tài liệu, đối chiếu thư viện. Không ghi y lệnh, không gọi EMR, không gọi LLM ngoài.
Câu hỏi gốc chưa lọc KHÔNG xuất hiện trong sự kiện, nhật ký hay trạng thái dùng chung (Bất biến 4).
"""
import logging
import re
import time
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field

from core.infrastructure.routing import CASE, GENERAL, TaskRouter
from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.governance.rbac import knowledge_scopes

from . import careplan
from .guards import grounded, sanitize_output
from .retrieval import Retriever

MODULES = {1: "Tra cứu quy trình", 2: "Kế hoạch chăm sóc", 3: "Kiểm tra y lệnh thuốc", 4: "Hỏi đáp y khoa"}
INTENT_MODULE = {"lookup": 1, "care_plan": 2, "med_order": 3, "general_question": 4}
EXCERPT_CHARS = 400
log = logging.getLogger("nurse_assistant")
CLARIFY = "clarify"   # mô hình không chắc chắn hoặc không khả dụng: hỏi lại điều dưỡng chọn chức năng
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
    route_confidence: float | None = None
    source_ids: list[str] = field(default_factory=list)
    found: bool | None = None
    latency_ms: int = 0
    error: str | None = None


class NurseAssistant:
    def __init__(self, retriever: Retriever | None = None, library: list[dict] | None = None,
                 router: TaskRouter | None = None, knowledge: Sequence[BaseKnowledgeRetriever] = ()):
        """knowledge: kho tri thức ngoài CP03 cho hỏi đáp y khoa, lọc theo domain_scope và vai (RBAC)."""
        self.retriever = retriever or Retriever()
        self.library = library
        self.router = router or TaskRouter.from_config()
        self.knowledge = tuple(knowledge)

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
            clean_sec = re.sub(r'^[0-9.]+\s*', '', c.section)
            fq = f"{clean_sec}?"
            got = r.search(fq)
            if r.confident(got) and got[0].chunk.id == c.id:
                follow.append(fq)
        return {"kind": "lookup", "found": True, "mode": "extractive", "groups": groups, "citations": citations,
                "followUps": follow[:3]}

    def medical_qa(self, q: str, role: str | None) -> dict:
        """Hỏi đáp y khoa: trích nguyên văn đoạn tri thức có source_id, chỉ từ các kho vai được đọc. Không gọi LLM."""
        scopes = knowledge_scopes(role)
        if not scopes:
            return {"kind": "forbidden"}
        groups, citations, follow = [], [], []
        if self.retriever.domain_scope in scopes:
            base = self.lookup(q)
            if base["found"]:
                groups, citations, follow = base["groups"], base["citations"], base["followUps"]
        for r in self.knowledge:
            if r.domain_scope not in scopes:
                continue
            try:
                chunks = r.retrieve(q, top_k=2)
            except Exception as e:  # noqa: BLE001 — kho chưa sẵn sàng (Qdrant, model): bỏ qua kho đó, không đoán
                log.warning("knowledge %s unavailable: %s", r.retriever_id, type(e).__name__)
                continue
            for c in chunks:
                n = len(citations) + 1
                citations.append(self._kb_citation(n, c))
                groups.append({"cite": n, "points": [c.text[:EXCERPT_CHARS] + ("…" if len(c.text) > EXCERPT_CHARS else "")]})
        if not citations:
            return {"kind": "lookup", "found": False, "documentCount": len(self.retriever.documents())}
        return {"kind": "lookup", "found": True, "mode": "extractive", "groups": groups, "citations": citations,
                "followUps": follow}

    @staticmethod
    def _kb_citation(n: int, c: RetrievedChunk) -> dict:
        return {"n": n, "chunkId": c.chunk_id, "sourceId": c.source_id, "docCode": c.source_id, "docTitle": c.title,
                "version": "", "effectiveFrom": "", "section": c.section, "page": c.page or 0, "url": c.url}

    def care_plan(self, q: str) -> dict:
        s = careplan.suggest(q, self.library)
        related = [x for x in careplan.RELATED_LOOKUPS if self.retriever.confident(self.retriever.search(x))]
        return {"kind": "care_plan", "facts": s["facts"], "diagnoses": s["diagnoses"], "related": related if s["diagnoses"] else []}

    def run(self, message: str, thread_id: str | None = None, record: RunRecord | None = None, case_tools=None,
            task: str | None = None, role: str | None = None) -> Iterator[dict]:
        """case_tools: ngữ cảnh ca bệnh đã gắn (core.clinical_domains.nursing.ward.chat.CaseTools) hoặc None khi hỏi kiến thức chung.
        task: chức năng điều dưỡng tự chọn sau khi được hỏi lại (bỏ qua mô hình nếu hợp lệ trong ngữ cảnh).
        role: vai lấy từ token đã ký (None = chưa đăng nhập), quyết định kho tri thức được đọc khi hỏi đáp y khoa."""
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
            route = self.router.route(q, CASE if case_tools is not None else GENERAL, chosen=task)
            intent = route.task.id if route.task else CLARIFY
            view = route.task.view if route.task else None
            module = INTENT_MODULE.get(intent)
            rec.intent, rec.module, rec.route_confidence = intent, module, route.confidence
            yield _ev("STEP_FINISHED", stepName="classify", intent=intent, module=module, confidence=route.confidence,
                      durationMs=int((time.perf_counter() - ts) * 1000))
            msg = uuid.uuid4().hex
            rec.message_id = msg

            if route.task is None:
                answer = {"kind": CLARIFY, "question": q, "options": [{"task": t.id, "label": t.label} for t in route.options]}
            elif view:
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
            elif intent == "general_question":
                tc = uuid.uuid4().hex[:12]
                yield _ev("TOOL_CALL_START", toolCallId=tc, toolCallName="search_knowledge_base")
                answer = self.medical_qa(q, role)
                yield _ev("TOOL_CALL_END", toolCallId=tc)
                rec.found = answer.get("found", False)
                rec.source_ids = [c["sourceId"] for c in answer.get("citations", [])]
            elif intent == "med_order":
                answer = {"kind": "not_linked", "source": MED_ORDER_SOURCE}
            elif intent == "drug_interaction_check":
                answer = {"kind": "not_linked", "source": {"key": "drug_interaction", "label": "Tra cứu an toàn dược và tương tác thuốc", "usedBy": "Module Dược lâm sàng", "linked": True, "fallback": "Đã tích hợp Safety Grid"}}
            elif intent == "greeting":
                answer = {"kind": "intro"}
            elif intent == "out_of_scope":
                answer = {"kind": "out_of_scope"}
            else:
                raise ValueError(f"Chức năng '{intent}' trong config/nurse_routing.yaml chưa có xử lý")

            # MultiStagePostLLMVerifier verification hook for synthesized output
            if answer.get("note") or answer.get("answer"):
                try:
                    from core.infrastructure.llm.verifier import post_llm_verifier
                    target_text = str(answer.get("note") or answer.get("answer") or "")
                    rep = post_llm_verifier.verify(target_text, fact_catalog={})
                    if not rep.passed and rep.v0_phi_violations:
                        if "note" in answer:
                            answer["note"] = rep.final_text or "[NỘI DUNG ĐÃ ĐƯỢC BẢO VỆ PHI]"
                        if "answer" in answer:
                            answer["answer"] = rep.final_text or "[NỘI DUNG ĐÃ ĐƯỢC BẢO VỆ PHI]"
                except Exception as e:
                    log.debug("Verifier check failed in NurseAssistantAgent: %s", e)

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
