"""
Clinical Pharmacist Safety Consultant Agent.
Bọc động cơ thẩm định an toàn dược lâm sàng (DDI, eGFR, Dị ứng chéo)
vào giao diện chuẩn `ClinicalAgent`.
"""
from __future__ import annotations

from core.agents.base import ClinicalAgent
from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult
from core.clinical_domains.pharmacy.safety_grid import safety_grid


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

