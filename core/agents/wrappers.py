"""
Agent Adapters for Cross-Domain Roles (Nurse & Pharmacist).
Bọc các dịch vụ Trợ lý Điều dưỡng (NurseAssistant) và Dược sĩ Lâm sàng (Pharmacist)
vào giao diện chuẩn `ClinicalAgent`, giúp Orchestrator và Workstation gọi đồng nhất.
"""
from __future__ import annotations

from typing import Optional

from core.agents.base import ClinicalAgent
from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult
from core.nurse_assistant.agent import NurseAssistant
from core.nurse_assistant.router import classify
from core.safety.deterministic_grid import safety_grid


class NurseAssistantAgent(ClinicalAgent):
    """Agent Trợ lý Điều dưỡng chuẩn hóa theo giao diện ClinicalAgent."""

    agent_id = "nurse.procedure_assistant"
    display_name = "Nurse Procedure Assistant Agent"
    risk_tier = "low"

    def __init__(self, nurse_assistant: Optional[NurseAssistant] = None):
        self.assistant = nurse_assistant or NurseAssistant()

    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        query = blackboard.chief_complaint or "vệ sinh tay"
        intent = classify(query, self.assistant.retriever)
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


class PharmacistConsultantAgent(ClinicalAgent):
    """Agent Cố vấn Dược lâm sàng chuẩn hóa theo giao diện ClinicalAgent."""

    agent_id = "pharmacist.safety_consultant"
    display_name = "Clinical Pharmacist Safety Consultant Agent"
    risk_tier = "high"

    def __init__(self, grid=None):
        self.grid = grid or safety_grid

    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        hard_blocks = []
        warnings = []
        source_ids = ["src-pharmacist-safety-grid"]

        # Thẩm định an toàn toàn bộ y lệnh thuốc trên bảng đen
        orders = blackboard.proposed_orders
        active_meds = blackboard.active_medications
        egfr = blackboard.lab_results.get("egfr", 60.0)

        for order in orders:
            drug_name = order.get("thuoc") or order.get("drug_name") or ""
            if not drug_name:
                continue

            safety_check = self.grid.check_drug_safety(
                proposed_drug=drug_name,
                active_meds=active_meds,
                egfr=egfr
            )
            for hb in safety_check.get("hard_blocks", []):
                hard_blocks.append(f"Chống chỉ định DDI: {hb.get('drug_pair')} - {hb.get('mechanism')}")
            for w in safety_check.get("warnings", []):
                warnings.append(f"Cảnh báo dược lý: {w.get('type')} - {w.get('action', w.get('mechanism', ''))}")

            allergy_check = self.grid.check_allergy(drug=drug_name, allergies=blackboard.allergies)
            for b in allergy_check.get("blocks", []):
                hard_blocks.append(f"Dị ứng trực tiếp: {b.get('drug')} trùng tiền sử dị ứng {b.get('allergy')}")
            for w in allergy_check.get("warnings", []):
                warnings.append(f"Cảnh báo dị ứng chéo: {w.get('drug')} với {w.get('allergy')}")

        status = "blocked" if hard_blocks else ("warning" if warnings else "ok")
        return AgentResult(
            agent_id=self.agent_id,
            status=status,
            data={"evaluated_orders_count": len(orders), "safe": len(hard_blocks) == 0},
            provenance={"source_ids": source_ids},
            warnings=warnings,
            hard_blocks=hard_blocks,
            human_review_required=len(hard_blocks) > 0 or len(warnings) > 0
        )

