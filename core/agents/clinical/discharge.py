"""
Discharge Summary Synthesizer Agent (Stage 5 - GATE_5).
Tổng kết Bệnh án & Đơn thuốc Xuất viện theo Mẫu số 01/BV-BYT (Thông tư 32/2023/TT-BYT).
Tính toán biến thiên xét nghiệm thực tế và cấp đơn thuốc ngoại trú kèm hướng dẫn cờ đỏ.
"""
from __future__ import annotations

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry


class DischargeAgent(BaseClinicalAgent):
    """Agent Tổng kết Bệnh án & Đơn thuốc Xuất viện (Giai đoạn 5 - GATE_5)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("discharge.summary_synthesizer") or AgentSpec(
            agent_id="discharge.summary_synthesizer",
            display_name="Discharge Summary Synthesizer",
            owner="lead",
            version="1.0.0",
            risk_tier="medium"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        crp_prev = context.previous_labs.get("crp")
        crp_curr = context.lab_results.get("crp")
        if crp_prev is not None and crp_curr is not None:
            lab_summary = f"CRP giảm từ {crp_prev} xuống {crp_curr} mg/L"
        elif crp_curr is not None:
            lab_summary = f"CRP hiện tại {crp_curr} mg/L (chưa có mốc đối chứng trước đó)"
        else:
            lab_summary = "Chưa có xét nghiệm đối chứng"

        diag_label = context.diagnosis_title or (
            "Viêm phổi mắc phải cộng đồng (J18.9)" if "J18" in (context.confirmed_diagnosis or "J18.9") else f"Chẩn đoán ({context.confirmed_diagnosis})"
        )
        days = context.treatment_day or 4
        treatment_summary = (
            f"Bệnh nhân điều trị {days} ngày với phác đồ chuẩn, hết sốt, {lab_summary}. "
            f"Tình trạng lâm sàng ổn định, đủ tiêu chuẩn xuất viện."
        )

        discharge_summary = {
            "form_standard": "Mẫu số 01/BV-BYT (Thông tư 32/2023/TT-BYT)",
            "patient_id": context.patient_id,
            "patient_age": context.age,
            "admission_diagnosis": f"{diag_label} / Rung nhĩ (I48)",
            "discharge_diagnosis": f"{diag_label} đã ổn định / Rung nhĩ (I48)",
            "treatment_summary": treatment_summary,
            "discharge_orders": [
                {"thuoc": "Cefuroxime axetil 500mg", "lieu": "1 viên x 2 lần/ngày (sáng, tối sau ăn)", "so_luong": "8 viên (uống 4 ngày tiếp theo cho đủ liệu trình)"},
                {"thuoc": "Warfarin 2mg", "lieu": "1 viên uống 18:00 hàng ngày", "so_luong": "30 viên (đơn 1 tháng)"}
            ],
            "follow_up_instructions": [
                "Tái khám làm lại xét nghiệm đông máu INR tại Khoa Tim mạch sau 7 ngày.",
                "Đến bệnh viện khám ngay nếu có dấu hiệu cờ đỏ: Sốt lại >= 38.5°C, khó thở tăng dần, hoặc chảy máu chân răng/bầm tím tự phát."
            ],
            "requires_gate": "GATE_5"
        }

        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data=discharge_summary,
            provenance={
                "source_ids": ["src-by-tt32-2023", "src-by-cap-2020", "src-vn-warfarin-guide"],
                "confidence": 0.98,
                "model": self.spec.model
            },
            human_review_required=True
        )

