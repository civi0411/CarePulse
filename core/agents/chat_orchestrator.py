"""
Unified Chat Orchestrator — Điều phối hội thoại lâm sàng cho Bác sĩ và Dược sĩ.

Tách toàn bộ logic định tuyến TaskRouter, fallback ngoại tuyến, CaseTools,
PharmacistConsultantAgent và DiagnosticAgent ra khỏi tầng trình diễn FastAPI (`chat_api.py`).
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional, Tuple

from core.agents.blackboard import EncounterBlackboard
from core.agents.pipeline import default_pipeline
from core.agents.wrappers import PharmacistConsultantAgent
from core.clinical_domains.nursing.ward.chat import CaseTools
from core.clinical_domains.nursing.ward.service import ward
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.governance.prompt_guard import prompt_guard
from core.infrastructure.repositories import encounter_repository
from core.infrastructure.routing.router import Route, TaskRouter

logger = logging.getLogger("UnifiedChatOrchestrator")

_FALLBACK_PATTERNS: Tuple[Tuple[str, str], ...] = (
    (r"^(xin )?chào|hello|hi\b|bạn là ai", "greeting"),
    (r"thời tiết|chứng khoán|bóng đá", "out_of_scope"),
    (r"soát (an toàn|thuốc)|an toàn thuốc", "case_safety"),
    (r"tóm tắt|tổng quan|tình trạng", "case_summary"),
    (r"tương tác|dị ứng|chỉnh liều|\bddi\b", "drug_interaction_check"),
    (r"phiếu y lệnh|kê đơn|đơn thuốc", "case_orders"),
    (r"cận lâm sàng|\bcls\b|x-?quang|xét nghiệm|vi sinh", "case_paraclinical"),
)


class UnifiedChatOrchestrator:
    """Điều phối xử lý hội thoại lâm sàng cho Bác sĩ và Dược sĩ."""

    def __init__(self, task_router: Optional[TaskRouter] = None) -> None:
        self.task_router = task_router or TaskRouter.from_config()

    def check_prompt_safety(self, message: str, role: str) -> Optional[Tuple[int, Dict[str, Any]]]:
        guard_res = prompt_guard.inspect(message)
        if guard_res.is_safe:
            return None
        logger.warning("Prompt injection attempt blocked at /api/v1/chat: %s", guard_res.detected_patterns)
        return (
            400,
            {
                "status": "blocked",
                "role": role,
                "agent_id": "prompt_guard",
                "message": "Yêu cầu bị từ chối do chứa mẫu lệnh vi phạm an toàn hệ thống y tế (Prompt Injection / Vượt quyền).",
                "detected_patterns": guard_res.detected_patterns,
            },
        )

    def handle_clinical_turn(
        self,
        *,
        message: str,
        role: str,
        order: str = "",
        encounter_id: Optional[str] = "enc-V2611-0042-01",
        patient_id: Optional[str] = "V2611-0042",
        case_id: Optional[str] = None,
        task: Optional[str] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        norm_role = "doctor_order" if role == "doctor" else "doctor_drug"
        clean_text = pii_redactor.scrub(message.strip()).text
        cid = case_id or encounter_id or "ca-01"
        ctx = "case" if cid else "general"

        route = self.task_router.route(clean_text, context=ctx, chosen=task, role=norm_role)
        if route.task is None and not task:
            route = self._offline_fallback_route(clean_text, role, order, ctx, norm_role) or route

        if route.task is None:
            return (
                200,
                {
                    "status": "clarify",
                    "role": role,
                    "agent_id": "global_task_router",
                    "message": "CarePulse cần bạn xác nhận chức năng lâm sàng mong muốn:",
                    "options": [
                        {"id": o.id, "label": o.label, "description": o.description, "view": o.view}
                        for o in route.options
                    ],
                    "confidence": route.confidence,
                },
            )

        if route.task.view in ("summary", "safety", "orders", "paraclinical", "diagnosis") and route.task.id != "case_diagnosis":
            try:
                answer_data = CaseTools(ward, cid).answer(route.task.view)
                return (
                    200,
                    {
                        "status": "success",
                        "role": role,
                        "agent_id": f"case_tools.{route.task.view}",
                        "task": route.task.id,
                        "view": route.task.view,
                        "data": answer_data,
                        "confidence": route.confidence,
                    },
                )
            except Exception as e:
                logger.warning("CaseTools answer error: %s", e)

        if route.task.id == "greeting":
            return (200, self._greeting_response(role))

        if route.task.id == "out_of_scope":
            return (
                200,
                {
                    "status": "out_of_scope",
                    "role": role,
                    "agent_id": "global_task_router",
                    "task": "out_of_scope",
                    "data": {
                        "message": "Yêu cầu nằm ngoài phạm vi hỗ trợ quyết định lâm sàng và an toàn dược của CarePulse.",
                    },
                },
            )

        if role == "pharmacist" or route.task.id in ("drug_interaction_check", "med_order", "case_safety"):
            return (
                200,
                self._run_pharmacist_agent(
                    clean_text=clean_text,
                    order=order,
                    encounter_id=encounter_id,
                    patient_id=patient_id,
                    task_id=route.task.id if route.task else "drug_interaction_check",
                ),
            )

        if role == "doctor" or route.task.id == "case_diagnosis":
            return (
                200,
                self._run_doctor_agent(
                    clean_text=clean_text,
                    encounter_id=encounter_id,
                    patient_id=patient_id,
                    task_id=route.task.id if route.task else "case_diagnosis",
                ),
            )

        raise ValueError(f"Vai trò '{role}' không được hỗ trợ.")

    def _offline_fallback_route(
        self,
        clean_text: str,
        role: str,
        order: str,
        ctx: str,
        norm_role: str,
    ) -> Optional[Route]:
        lower_txt = clean_text.lower()
        chosen_task_id: Optional[str] = None

        if chosen_task_id := next(
            (task_id for pattern, task_id in _FALLBACK_PATTERNS[:4] if re.search(pattern, lower_txt)),
            None,
        ):
            pass
        elif order or re.search(_FALLBACK_PATTERNS[4][0], lower_txt):
            chosen_task_id = "drug_interaction_check"
        elif chosen_task_id := next(
            (task_id for pattern, task_id in _FALLBACK_PATTERNS[5:] if re.search(pattern, lower_txt)),
            None,
        ):
            pass
        elif re.search(r"chẩn đoán|phân luồng|phân tầng|sốt|\bho\b|khó thở|\bcurb\b|triệu chứng", lower_txt):
            chosen_task_id = "case_diagnosis" if role == "doctor" else "case_summary"
        elif role == "doctor":
            chosen_task_id = "case_diagnosis"
        elif role == "pharmacist":
            chosen_task_id = "drug_interaction_check"

        if not chosen_task_id:
            return None
        task_obj = next(
            (t for t in self.task_router.config.tasks_for(ctx, role=norm_role) if t.id == chosen_task_id),
            None,
        )
        return Route(task=task_obj, confidence=0.85) if task_obj else None

    @staticmethod
    def _greeting_response(role: str) -> Dict[str, Any]:
        return {
            "status": "success",
            "role": role,
            "agent_id": "hospital_assistant",
            "task": "greeting",
            "data": {
                "headline": "CarePulse Clinical Co-Pilot sẵn sàng hỗ trợ",
                "message": (
                    "Xin chào Bác sĩ! Tôi là CarePulse Clinical Co-Pilot, sẵn sàng hỗ trợ đánh giá chẩn đoán, phân tầng nguy cơ và phác đồ điều trị an toàn."
                    if role == "doctor"
                    else "Xin chào Dược sĩ! Tôi là CarePulse Clinical Co-Pilot, sẵn sàng hỗ trợ tra cứu tương tác thuốc DDI, chỉnh liều eGFR và danh mục BHYT."
                ),
            },
        }

    @staticmethod
    def _build_blackboard(
        encounter_id: Optional[str],
        patient_id: Optional[str],
        clean_text: str,
    ) -> Tuple[Any, EncounterBlackboard]:
        enc = encounter_repository.get_by_id(encounter_id) if encounter_id else None
        if enc:
            bb = EncounterBlackboard.from_encounter(enc, chief_complaint_override=clean_text)
        else:
            bb = EncounterBlackboard(
                encounter_id=encounter_id or "enc-default",
                patient_id=patient_id or "patient-default",
                chief_complaint=clean_text,
            )
        return enc, bb

    def _run_pharmacist_agent(
        self,
        *,
        clean_text: str,
        order: str,
        encounter_id: Optional[str],
        patient_id: Optional[str],
        task_id: str,
    ) -> Dict[str, Any]:
        enc, bb = self._build_blackboard(encounter_id, patient_id, clean_text)
        bb.proposed_orders = [{"thuoc": order or clean_text}]
        result = default_pipeline.execute_agent(PharmacistConsultantAgent(), bb)
        resp_data = dict(result.data or {})
        if enc:
            from core.agents.orchestrator import orchestrator

            brief = orchestrator.build_clinical_brief(enc)
            resp_data["role_directive"] = brief["role_directives"].get("doctor_drug")
            resp_data["product_flow_steps"] = brief["product_flow_steps"]

        return {
            "status": result.status,
            "role": "pharmacist",
            "agent_id": result.agent_id,
            "task": task_id,
            "data": resp_data,
            "warnings": result.warnings,
            "hard_blocks": result.hard_blocks,
            "provenance": result.provenance,
        }

    def _run_doctor_agent(
        self,
        *,
        clean_text: str,
        encounter_id: Optional[str],
        patient_id: Optional[str],
        task_id: str,
    ) -> Dict[str, Any]:
        from core.agents.implementations import DiagnosticAgent

        enc, bb = self._build_blackboard(encounter_id, patient_id, clean_text)
        result = default_pipeline.execute_agent(DiagnosticAgent(), bb)
        resp_data = dict(result.data or {})
        if enc:
            from core.agents.orchestrator import orchestrator

            brief = orchestrator.build_clinical_brief(enc)
            resp_data["role_directive"] = brief["role_directives"].get("doctor_order")
            resp_data["product_flow_steps"] = brief["product_flow_steps"]
            resp_data["regimen_options"] = brief["regimen_options"]
            resp_data["service_requests"] = [sr.model_dump() if hasattr(sr, "model_dump") else sr for sr in enc.service_requests]
            resp_data["diagnostic_reports"] = [dr.model_dump() if hasattr(dr, "model_dump") else dr for dr in enc.diagnostic_reports]
            resp_data["microbiology_ast"] = [ast.model_dump() if hasattr(ast, "model_dump") else ast for ast in enc.microbiology_ast]
            resp_data["urinalysis_labs"] = enc.get_urinalysis_labs()

        return {
            "status": result.status,
            "role": "doctor",
            "agent_id": result.agent_id,
            "task": task_id,
            "data": resp_data,
            "warnings": result.warnings,
            "hard_blocks": result.hard_blocks,
            "provenance": result.provenance,
        }


unified_chat_orchestrator = UnifiedChatOrchestrator()
