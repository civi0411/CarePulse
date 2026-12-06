"""
Clinical Pharmacist Safety Consultant Agent.
Bọc động cơ thẩm định an toàn dược lâm sàng (DeterministicSafetyGrid + PharmacistAssistant:
QĐ 5948/QĐ-BYT, DDInter 2.0, QĐ 2147 Clcr, BHYT TT 20/2022) vào giao diện chuẩn `ClinicalAgent`.
"""
from __future__ import annotations

from typing import Optional

from core.agents.base import ClinicalAgent
from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult
from core.clinical_domains.pharmacy.chat.assistant import PharmacistAssistant, pharmacist_assistant
from core.clinical_domains.pharmacy.safety_grid import safety_grid


class PharmacistConsultantAgent(ClinicalAgent):
    """Agent Cố vấn Dược lâm sàng chuẩn hóa theo giao diện ClinicalAgent."""

    agent_id = "pharmacist.safety_consultant"
    display_name = "Clinical Pharmacist Safety Consultant Agent"
    risk_tier = "high"

    def __init__(self, grid=None, assistant: Optional[PharmacistAssistant] = None):
        self.grid = grid or safety_grid
        self.assistant = assistant or pharmacist_assistant

    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        hard_blocks: list[str] = []
        warnings: list[str] = []
        source_ids: list[str] = ["src-pharmacist-safety-grid"]

        orders = blackboard.proposed_orders
        active_meds = blackboard.active_medications
        raw_egfr = blackboard.lab_results.get("egfr")
        egfr = float(raw_egfr) if isinstance(raw_egfr, (int, float)) else None
        if egfr is None and orders:
            warnings.append("UNVERIFIED_RENAL: Chưa có chỉ số eGFR trong hồ sơ — cần kiểm tra Creatinine/eGFR trước khi chốt liều thuốc thải trừ qua thận.")

        order_drugs: list[str] = []
        for order in orders:
            drug_name = order.get("thuoc") or order.get("drug_name") or ""
            if not drug_name:
                continue
            order_drugs.append(drug_name)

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

        # Tra cứu 4 bảng dữ liệu dược chuẩn hóa (QĐ 5948, DDInter 2.0, QĐ 2147 Clcr, BHYT TT 20/2022)
        combined_order_lines = [*active_meds, *order_drugs]
        if "egfr" in blackboard.lab_results:
            combined_order_lines.append(f"eGFR {egfr}")
        table_review = self.assistant.review_tables(
            question=blackboard.chief_complaint or "",
            order_text="\n".join(combined_order_lines),
        )

        contra = table_review.get("contraindications")
        if contra:
            for p in contra.get("pairs", []):
                hard_blocks.append(
                    f"Chống chỉ định QĐ 5948/QĐ-BYT: {p['a']} + {p['b']} - {p['consequence']}"
                )
        for r in table_review.get("interactions", []):
            warnings.append(
                f"Tương tác DDInter ({r['level_vi']}): {r['part_a']} + {r['part_b']}"
            )
        for sid in table_review.get("source_ids", []):
            if sid not in source_ids:
                source_ids.append(sid)

        status = "blocked" if hard_blocks else ("warning" if warnings else "ok")
        return AgentResult(
            agent_id=self.agent_id,
            status=status,
            data={
                "evaluated_orders_count": len(orders),
                "safe": len(hard_blocks) == 0,
                "drugs": table_review.get("drugs", []),
                "contraindications": contra,
                "interactions": table_review.get("interactions", []),
                "renal": table_review.get("renal"),
                "bhyt": table_review.get("bhyt"),
            },
            provenance={"source_ids": source_ids},
            warnings=warnings,
            hard_blocks=hard_blocks,
            human_review_required=len(hard_blocks) > 0 or len(warnings) > 0
        )

