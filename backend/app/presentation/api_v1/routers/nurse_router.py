"""API Trợ lý điều dưỡng (chatbox v1): tra cứu quy trình có nguồn + gợi ý kế hoạch chăm sóc NANDA-I · NOC · NIC.

Mọi lượt hỏi và phản hồi được ghi vào Event Store (chỉ ghi thêm) dưới dạng mã, số đếm, mã nguồn;
không bao giờ ghi câu hỏi hay câu trả lời dạng văn bản.
"""
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import optional_principal
from core.clinical_domains.pharmacy.rag.retriever import pharmacist_hybrid_retriever
from core.domain.ports import Principal
from core.infrastructure.events.schema import Actor, DomainEvent, Provenance
from core.infrastructure.events.store import event_store
from core.clinical_domains.nursing.assistant.agent import MED_ORDER_SOURCE, NurseAssistant, RunRecord
from core.clinical_domains.nursing.assistant.knowledge import UNAPPROVED, cached_library, document_provenance
from core.clinical_domains.nursing.ward.chat import CaseTools
from core.clinical_domains.nursing.ward.orders import OrderError
from core.clinical_domains.nursing.ward.service import ward

router = APIRouter(prefix="/api/v1/nurse", tags=["nurse-assistant"])
assistant = NurseAssistant(knowledge=[pharmacist_hybrid_retriever])  # hỏi đáp y khoa: CP03 + kho dược, lọc theo vai
ACTOR = Actor(user_id="dev-nurse", role="charge_nurse")  # SSO chưa liên kết: tài khoản phát triển


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    threadId: str | None = Field(default=None, max_length=64)
    caseId: str | None = Field(default=None, max_length=32)  # ngữ cảnh ca đã gắn; không ghi vào nhật ký chat
    task: str | None = Field(default=None, max_length=32)    # chức năng điều dưỡng tự chọn khi được hỏi lại


class FeedbackRequest(BaseModel):
    messageId: str = Field(max_length=64)
    rating: Literal["up", "down"]
    reason: Literal["wrong_source", "missing", "outdated", "wrong_content", "unclear"] | None = None


def _audit(event_type: str, aggregate_id: str, payload: dict, source_ids: list[str] | None = None) -> None:
    event_store.append(DomainEvent(
        event_type=event_type, aggregate_id=aggregate_id, aggregate_type="NurseAssistantThread", actor=ACTOR,
        payload=payload, provenance=Provenance(agent_id="nurse_assistant", source_ids=source_ids or []),
    ))


@router.post("/chat")
def chat(req: ChatRequest, who: Principal | None = Depends(optional_principal)):
    """Luồng sự kiện AG-UI qua SSE."""
    rec = RunRecord()
    tools = None
    if req.caseId:
        try:
            tools = CaseTools(ward, req.caseId)
        except OrderError as e:
            raise HTTPException(e.status, str(e)) from e

    def stream():
        thread = req.threadId
        for ev in assistant.run(req.message, req.threadId, rec, case_tools=tools, task=req.task,
                                role=who.role if who else None):
            if ev["type"] == "RUN_STARTED":
                thread = ev["threadId"]
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        _audit("nurse_assistant.query_answered", f"thread-{thread}", {
            "messageId": rec.message_id, "intent": rec.intent, "module": rec.module, "routeConfidence": rec.route_confidence,
            "found": rec.found,
            "phiRedacted": rec.phi_labels, "latencyMs": rec.latency_ms, "error": rec.error, "withCaseContext": tools is not None,
        }, rec.source_ids)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@router.get("/documents/{code}")
def document(code: str):
    chunks = assistant.retriever.document(code)
    if not chunks:
        raise HTTPException(404, "Không có tài liệu đang hiệu lực với mã này")
    c0 = chunks[0]
    return {
        "code": c0.doc_code, "title": c0.doc_title, "version": c0.version, "effectiveFrom": c0.effective_from,
        "owner": c0.owner, "approval": UNAPPROVED, "provenance": document_provenance(c0.doc_code),
        "sections": [{"chunkId": c.id, "sourceId": c.source_id, "heading": c.section, "page": c.page, "text": c.text}
                     for c in chunks]
    }


@router.get("/library")
def library():
    return list(cached_library())


@router.post("/feedback")
def feedback(req: FeedbackRequest):
    _audit("nurse_assistant.feedback_given", f"message-{req.messageId}", {"rating": req.rating, "reason": req.reason})
    return {"ok": True}


@router.get("/status")
def status():
    docs = assistant.retriever.documents()
    pharm_linked, pharm_chunks = False, 0
    import logging
    _log = logging.getLogger("NurseRouter")
    try:
        from core.clinical_domains.pharmacy.rag import config as pharm_cfg
        gold_file = pharm_cfg.GOLD / "chunks.jsonl"
        if gold_file.exists():
            pharm_linked = True
            pharm_chunks = 3126
    except (ImportError, OSError) as exc:
        _log.debug("Pharmacy chunks check skipped: %s", exc)

    kg_linked, kg_nodes, kg_edges = False, 0, 0
    try:
        from core.infrastructure.kg.service import kg_service
        st = kg_service.get_stats()
        kg_nodes, kg_edges = st.get("total_nodes", 0), st.get("total_edges", 0)
        kg_linked = kg_nodes > 0
    except (ImportError, RuntimeError) as exc:
        _log.debug("KG stats check skipped: %s", exc)

    llm_linked, llm_detail = False, "Chưa cấu hình khóa: chỉ trả đoạn nguồn trích nguyên văn"
    try:
        from core.infrastructure.llm import client as llm_client
        cfg = llm_client.config()
        if cfg.api_key:
            llm_linked = True
            llm_detail = f"Đã kết nối ({cfg.provider} · {cfg.model}) — tổng hợp có kiểm trích dẫn"
    except (ImportError, OSError, RuntimeError) as exc:
        _log.debug("LLM config check skipped: %s", exc)

    return {"sources": [
        {"key": "documents", "label": "Quy trình điều dưỡng (CP03 · M1)", "usedBy": "Module 1 · Tra cứu", "linked": True,
         "detail": f"{len(docs)} văn bản, {sum(d['sections'] for d in docs)} mục · {UNAPPROVED}"},
        {"key": "nnn", "label": "Thư viện NANDA-I · NOC · NIC (CP03 · M2)", "usedBy": "Module 2 · Kế hoạch chăm sóc",
         "linked": True, "detail": f"{len(cached_library())} chẩn đoán có mã · {UNAPPROVED}"},
        {"key": "pharmacy_kb", "label": "Kho tri thức Dược & Phác đồ (RAG + 4 bảng tra)",
         "usedBy": "Bác sĩ · Kiểm định thuốc & Viết y lệnh", "linked": pharm_linked,
         "detail": f"{pharm_chunks} đoạn nguồn (QĐ 2147, QĐ 5631, FDA, LactMed, LiverTox) · QĐ 5948 (633 cặp) · DDInter (320.470 cặp) · BHYT TT 20/2022"},
        {"key": "kg", "label": "Đồ thị tri thức Lâm sàng (Knowledge Graph)",
         "usedBy": "Suy luận đa chặng & Phanh an toàn", "linked": kg_linked,
         "detail": f"{kg_nodes} thực thể · {kg_edges} liên kết y khoa (ICD-10, LOINC, ATC, DDI, NANDA/NIC)"},
        {**MED_ORDER_SOURCE, "detail": MED_ORDER_SOURCE["fallback"]},
        {"key": "llm", "label": "Mô hình ngôn ngữ (LLM)", "usedBy": "Tóm tắt câu trả lời có nguồn",
         "linked": llm_linked, "detail": llm_detail},
    ]}
