"""
Nurse Procedure Assistant Clinical Agent.
Bọc dịch vụ Trợ lý Điều dưỡng tra cứu quy trình lâm sàng (CP03)
vào giao diện chuẩn `ClinicalAgent`.
"""
from __future__ import annotations

from typing import Optional

from core.agents.base import ClinicalAgent
from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult
from core.clinical_domains.nursing.assistant.agent import NurseAssistant
from core.clinical_domains.nursing.routing import GENERAL


class NurseAssistantAgent(ClinicalAgent):
    """Agent Trợ lý Điều dưỡng chuẩn hóa theo giao diện ClinicalAgent."""

    agent_id = "nurse.procedure_assistant"
    display_name = "Nurse Procedure Assistant Agent"
    risk_tier = "low"

    def __init__(self, nurse_assistant: Optional[NurseAssistant] = None):
        self.assistant = nurse_assistant or NurseAssistant()

    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        query = blackboard.chief_complaint or "vệ sinh tay"
        route = self.assistant.router.route(query, GENERAL)
        if route.task is None:
            return AgentResult(
                agent_id=self.agent_id,
                status="warning",
                data={"intent": None, "options": [t.id for t in route.options],
                      "message": "Chưa xác định được chức năng yêu cầu: cần điều dưỡng chọn."},
                provenance={"source_ids": ["cp03_scope_rule"]},
                human_review_required=True
            )
        intent = route.task.id
        if intent == "lookup":
            lookup_res = self.assistant.lookup(query)
            source_ids = [c["sourceId"] for c in lookup_res.get("citations", [])]
            return AgentResult(
                agent_id=self.agent_id,
                status="ok" if lookup_res.get("found") else "warning",
                data=lookup_res,
                provenance={"source_ids": source_ids or ["cp03_quy_trinh_dieu_duong"]},
                human_review_required=False
            )
        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data={"intent": intent, "message": "Yêu cầu nằm ngoài phạm vi tra cứu quy trình."},
            provenance={"source_ids": ["cp03_scope_rule"]},
            human_review_required=False
        )
