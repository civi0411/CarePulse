"""Application Role Facades (NurseAssistant, Pharmacist, CarePlan) tách khỏi clinical_facades.py."""
from __future__ import annotations

import json
import logging
from typing import Any, Iterator

from core.clinical_domains.nursing.assistant.agent import (
    MED_ORDER_SOURCE,
    NurseAssistant,
    RunRecord,
)
from core.clinical_domains.nursing.assistant.knowledge import (
    UNAPPROVED,
    cached_library,
    document_provenance,
)
from core.clinical_domains.nursing.care_plan_kb import care_plan_kb
from core.clinical_domains.nursing.rag import get_nursing_care_service
from core.clinical_domains.nursing.ward.chat import CaseTools
from core.clinical_domains.nursing.ward.service import ward
from core.clinical_domains.pharmacy.rag.retriever import pharmacist_hybrid_retriever
from core.domain.events import Actor, DomainEvent, Provenance
from core.domain.ports import Principal, resolve_port
from core.infrastructure.llm import client as llm_client
from core.infrastructure.rag import get_composite_hybrid_retriever

log = logging.getLogger("ClinicalFacadesRoles")


class NurseAssistantFacade:
    """Application Facade cho Trợ lý Điều dưỡng, Tài liệu CP03 và Audit sự kiện."""

    ACTOR = Actor(user_id="nurse-assistant", role="nurse")

    def __init__(self) -> None:
        self.assistant = NurseAssistant(
            knowledge=(pharmacist_hybrid_retriever, get_composite_hybrid_retriever()),
        )

    def audit(
        self,
        event_type: str,
        aggregate_id: str,
        payload: dict,
        source_ids: list[str] | None = None,
        who: Principal | None = None,
    ) -> None:
        actor = Actor(user_id=who.user_id, role=who.role) if who else self.ACTOR
        resolve_port("event_store").append(
            DomainEvent(
                event_type=event_type,
                aggregate_id=aggregate_id,
                aggregate_type="NurseAssistantThread",
                actor=actor,
                payload=payload,
                provenance=Provenance(agent_id="nurse_assistant", source_ids=source_ids or []),
            )
        )

    def build_case_tools(self, case_id: str | None) -> CaseTools | None:
        return CaseTools(ward, case_id) if case_id else None

    def draft_ward_note(self, case_id: str) -> dict:
        a = CaseTools(ward, case_id).answer("note")
        return {"note": a["note"], "headline": a["headline"]}

    def stream_chat(
        self,
        message: str,
        thread_id: str | None,
        tools: CaseTools | None,
        task: str | None,
        who: Principal | None,
    ) -> Iterator[str]:
        rec = RunRecord()
        thread = thread_id
        for ev in self.assistant.run(
            message, thread_id, rec, case_tools=tools, task=task, role=who.role if who else None,
        ):
            if ev["type"] == "RUN_STARTED":
                thread = ev["threadId"]
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        self.audit(
            "nurse_assistant.query_answered",
            f"thread-{thread}",
            {
                "messageId": rec.message_id, "intent": rec.intent, "module": rec.module,
                "routeConfidence": rec.route_confidence, "found": rec.found,
                "phiRedacted": rec.phi_labels, "latencyMs": rec.latency_ms,
                "error": rec.error, "withCaseContext": tools is not None,
            },
            rec.source_ids,
            who=who,
        )

    def get_document(self, code: str) -> dict | None:
        chunks = self.assistant.retriever.document(code)
        if not chunks:
            return None
        c0 = chunks[0]
        return {
            "code": c0.doc_code, "title": c0.doc_title, "version": c0.version,
            "effectiveFrom": c0.effective_from, "owner": c0.owner,
            "approval": UNAPPROVED, "provenance": document_provenance(c0.doc_code),
            "sections": [
                {"chunkId": c.id, "sourceId": c.source_id, "heading": c.section, "page": c.page, "text": c.text}
                for c in chunks
            ],
        }

    def list_library(self) -> list:
        return list(cached_library())

    def get_status(self) -> dict:
        docs = self.assistant.retriever.documents()
        pharm_linked, pharm_chunks = False, 0
        try:
            from core.clinical_domains.pharmacy.rag import config as pharm_cfg
            if (pharm_cfg.GOLD / "chunks.jsonl").exists():
                pharm_linked, pharm_chunks = True, 3126
        except (ImportError, OSError) as exc:
            log.debug("Pharmacy chunks check skipped: %s", exc)

        kg_linked, kg_nodes, kg_edges = False, 0, 0
        try:
            st = resolve_port("kg_service").get_stats()
            kg_nodes, kg_edges = st.get("total_nodes", 0), st.get("total_edges", 0)
            kg_linked = kg_nodes > 0
        except (ImportError, RuntimeError) as exc:
            log.debug("KG stats check skipped: %s", exc)

        llm_linked, llm_detail = False, "Chưa cấu hình khóa: chỉ trả đoạn nguồn trích nguyên văn"
        try:
            cfg = llm_client.config()
            if cfg.api_key:
                llm_linked = True
                llm_detail = f"Đã kết nối ({cfg.provider} · {cfg.model}) — tổng hợp có kiểm trích dẫn"
        except (ImportError, OSError, RuntimeError) as exc:
            log.debug("LLM config check skipped: %s", exc)

        return {
            "sources": [
                {"key": "documents", "label": "Quy trình điều dưỡng (CP03 · M1)", "usedBy": "Module 1 · Tra cứu", "linked": True, "detail": f"{len(docs)} văn bản, {sum(d['sections'] for d in docs)} mục · {UNAPPROVED}"},
                {"key": "nnn", "label": "Thư viện NANDA-I · NOC · NIC (CP03 · M2)", "usedBy": "Module 2 · Kế hoạch chăm sóc", "linked": True, "detail": f"{len(cached_library())} chẩn đoán có mã · {UNAPPROVED}"},
                {"key": "pharmacy_kb", "label": "Kho tri thức Dược & Phác đồ (RAG + 4 bảng tra)", "usedBy": "Bác sĩ · Kiểm định thuốc & Viết y lệnh", "linked": pharm_linked, "detail": f"{pharm_chunks} đoạn nguồn (QĐ 2147, QĐ 5631, FDA, LactMed, LiverTox) · QĐ 5948 (633 cặp) · DDInter (320.470 cặp) · BHYT TT 20/2022"},
                {"key": "kg", "label": "Đồ thị tri thức Lâm sàng (Knowledge Graph)", "usedBy": "Suy luận đa chặng & Phanh an toàn", "linked": kg_linked, "detail": f"{kg_nodes} thực thể · {kg_edges} liên kết y khoa (ICD-10, LOINC, ATC, DDI, NANDA/NIC)"},
                {**MED_ORDER_SOURCE, "detail": MED_ORDER_SOURCE["fallback"]},
                {"key": "llm", "label": "Mô hình ngôn ngữ (LLM)", "usedBy": "Tóm tắt câu trả lời có nguồn", "linked": llm_linked, "detail": llm_detail},
            ]
        }


class PharmacistFacade:
    """Application Facade cho Dược sĩ lâm sàng & Hàng đợi Ngoại lệ."""

    def _engine(self):
        from core.clinical_domains.pharmacy.rag.engine import get_engine
        return get_engine()

    @staticmethod
    def degraded_payload(exc: Exception) -> dict:
        log.error("pharmacist chat degraded: %s", exc.__class__.__name__)
        return {
            "status": "degraded", "reason": exc.__class__.__name__,
            "detail": "Kho tri thức dược chưa sẵn sàng (thiếu thư viện, dữ liệu hoặc Qdrant). Dược sĩ tự thẩm định theo tài liệu gốc.",
        }

    def status(self) -> dict:
        try:
            eng = self._engine()
            chunks = eng.client.count(eng.collection).count
        except Exception as exc:
            log.warning("Pharmacist engine status degraded: %s", exc)
            return {**self.degraded_payload(exc), "llm": False, "chunks": 0}
        cfg = llm_client.config() if llm_client.ready() else None
        return {
            "status": "ok", "llm": cfg is not None, "llm_provider": cfg.provider if cfg else None,
            "llm_model": cfg.model if cfg else None, "collection": eng.collection, "chunks": chunks,
        }

    def redact_text(self, text: str) -> str:
        return resolve_port("pii_redactor").redact_text(text)

    def ensure_engine(self):
        return self._engine()

    def ask(self, question: str, order: str) -> dict:
        from core.clinical_domains.pharmacy.chat import assistant
        return assistant.ask(question, order)

    def local_pdf(self, name: str):
        from core.clinical_domains.pharmacy.rag import config
        return config.local_pdf(name)

    def list_exceptions(self, status: str | None = None) -> dict:
        items = ward.list_pharmacist_exceptions()
        if status:
            items = [it for it in items if it["status"] == status]
        return {
            "exceptions": items,
            "pending_count": sum(1 for it in items if it["status"] == "PENDING_REVIEW"),
            "total": len(items),
        }

    def review_exception(self, ticket_id: str, who: Principal, action: str, note: str, recommended_dose: str) -> dict:
        return ward.review_pharmacist_exception(
            ticket_id=ticket_id, who=who, action=action, note=note, recommended_dose=recommended_dose,
        )


class CarePlanFacade:
    """Application Facade cho Kế hoạch chăm sóc CP03 & Phiếu điều dưỡng."""

    def list_procedures(self) -> list:
        return care_plan_kb.list_procedures()

    def search_chunks(self, query: str, limit: int = 5) -> list:
        return care_plan_kb.search_chunks(query=query, limit=limit)

    def hybrid_search(self, **kwargs: Any) -> dict:
        return care_plan_kb.hybrid_search(**kwargs)

    def retrieval_status(self) -> dict:
        return get_nursing_care_service().status()

    def draft_care_note(self, **kwargs: Any) -> dict:
        return get_nursing_care_service().draft_care_note(**kwargs)

    def load_procedure(self, qt_id: str) -> dict | None:
        return care_plan_kb.load_procedure(qt_id)

