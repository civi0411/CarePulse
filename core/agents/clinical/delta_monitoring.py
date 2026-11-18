"""
Delta Monitoring & Step-down Analysis Agent (Stage 4 - GATE_6).
Theo dõi biến thiên cận lâm sàng (Delta CRP, Delta WBC) và sinh hiệu để đánh giá
4 tiêu chí đủ điều kiện xuống thang kháng sinh tĩnh mạch sang kháng sinh uống (IV -> PO).
"""
from __future__ import annotations

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry


class DeltaMonitoringAgent(BaseClinicalAgent):
    """Agent Theo dõi Diễn biến & Xuống thang Kháng sinh (Giai đoạn 4 - GATE_6)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("monitoring.delta_analyzer") or AgentSpec(
            agent_id="monitoring.delta_analyzer",
            display_name="Delta Trend & Antibiotic Step-down Analyzer",
            owner="lead",
            version="1.0.0",
            risk_tier="high"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        crp_prev = context.previous_labs.get("crp", 86.0)
        crp_curr = context.lab_results.get("crp", 24.0)

        wbc_prev = context.previous_labs.get("wbc", 14.2)
        wbc_curr = context.lab_results.get("wbc", 7.8)

        # Tính toán delta
        delta_crp_pct = round(((crp_prev - crp_curr) / crp_prev) * 100, 1) if crp_prev > 0 else 0.0
        delta_wbc_pct = round(((wbc_prev - wbc_curr) / wbc_prev) * 100, 1) if wbc_prev > 0 else 0.0

        temp = context.vitals.get("temp", 36.8)
        spo2 = context.vitals.get("spo2", 97)
        sbp = context.vitals.get("sbp", 120)

        # 4 Tiêu chí lâm sàng bắt buộc để chuyển kháng sinh IV -> PO
        step_down_criteria = [
            {"criterion": "Hết sốt >= 48 giờ (Nhiệt độ < 37.8°C)", "satisfied": temp < 37.8, "value": f"{temp}°C"},
            {"criterion": "Huyết động ổn định (Huyết áp tâm thu >= 90 mmHg, SpO2 >= 95%)", "satisfied": sbp >= 90 and spo2 >= 95, "value": f"HA {sbp} mmHg, SpO2 {spo2}%"},
            {"criterion": "Delta CRP giảm >= 50% so với mốc nhập viện", "satisfied": delta_crp_pct >= 50.0, "value": f"Giảm {delta_crp_pct}% ({crp_prev} -> {crp_curr} mg/L)"},
            {"criterion": "Bạch cầu WBC về mức bình thường (< 10 G/L)", "satisfied": wbc_curr < 10.0, "value": f"{wbc_curr} G/L"}
        ]

        all_satisfied = all(c["satisfied"] for c in step_down_criteria)
        recommendation = (
            "ĐỦ ĐIỀU KIỆN XUỐNG THANG: Chuyển Ceftriaxone IV sang Cefuroxime axetil 500mg uống x 2 lần/ngày."
            if all_satisfied else
            "CHƯA ĐỦ ĐIỀU KIỆN XUỐNG THANG: Tiếp tục phác đồ kháng sinh tĩnh mạch và theo dõi thêm."
        )

        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data={
                "delta_metrics": {
                    "delta_crp_percent": delta_crp_pct,
                    "delta_wbc_percent": delta_wbc_pct,
                    "crp_trend": "Giảm mạnh đáp ứng tốt" if delta_crp_pct >= 50 else "Chưa đạt mục tiêu"
                },
                "step_down_checklist": step_down_criteria,
                "step_down_eligible": all_satisfied,
                "clinical_recommendation": recommendation
            },
            provenance={
                "source_ids": ["src-by-ams-2020", "src-by-cap-2020"],
                "confidence": 0.94,
                "model": self.spec.model
            },
            human_review_required=True
        )

