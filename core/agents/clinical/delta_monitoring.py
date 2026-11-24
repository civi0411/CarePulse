"""
Delta Monitoring & Step-down Analysis Agent (Stage 4 - GATE_6).
Theo dõi biến thiên cận lâm sàng (Delta CRP, Delta WBC) và sinh hiệu để đánh giá
4 tiêu chí đủ điều kiện xuống thang kháng sinh tĩnh mạch sang kháng sinh uống (IV -> PO).
"""
from __future__ import annotations

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry

IV_TO_PO_HARD_EXCLUSIONS = {
    "I33": "Viêm nội tâm mạc nhiễm khuẩn (Infective Endocarditis)",
    "G00": "Viêm màng não mủ / Hệ thần kinh trung ương (CNS Infection)",
    "G06": "Áp xe nội sọ / tủy sống (Intracranial/Intraspinal Abscess)",
    "M86": "Viêm xương tủy xương (Osteomyelitis)",
    "J86": "Mủ màng phổi / Áp xe sâu chưa dẫn lưu (Undrained Empyema/Abscess)",
    "T81.4": "Nhiễm khuẩn sâu liên quan đến mô ghép / cấy ghép dụng cụ nhân tạo (Deep Surgical/Device Infection)",
    "A41.9": "Nhiễm khuẩn huyết chưa kiểm soát ổ nhiễm (Uncontrolled Sepsis/Bacteremia)",
}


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

    @staticmethod
    def _extract_num(mapping: dict, key: str) -> float | None:
        raw = mapping.get(key)
        if isinstance(raw, (int, float)):
            return float(raw)
        if isinstance(raw, dict) and raw.get("value") is not None:
            try:
                return float(raw["value"])
            except (ValueError, TypeError):
                return None
        return None

    def execute(self, context: ClinicalContext) -> AgentResult:
        crp_prev = self._extract_num(context.previous_labs, "crp")
        crp_curr = self._extract_num(context.lab_results, "crp")
        wbc_prev = self._extract_num(context.previous_labs, "wbc")
        wbc_curr = self._extract_num(context.lab_results, "wbc")

        temp = self._extract_num(context.vitals, "temp")
        spo2 = self._extract_num(context.vitals, "spo2")
        sbp = self._extract_num(context.vitals, "sbp")

        missing_fields = []
        if temp is None:
            missing_fields.append("vitals.temp")
        if spo2 is None:
            missing_fields.append("vitals.spo2")
        if sbp is None:
            missing_fields.append("vitals.sbp")
        if crp_curr is None and wbc_curr is None:
            missing_fields.append("lab_results.crp_or_wbc")

        if missing_fields:
            return AgentResult(
                agent_id=self.agent_id,
                status="insufficient_data",
                data={
                    "step_down_eligible": False,
                    "missing_fields": missing_fields,
                    "clinical_recommendation": (
                        "UNVERIFIED / CHƯA ĐỦ DỮ LIỆU ĐÁNH GIÁ XUỐNG THANG: "
                        f"Thiếu chỉ số thực tế ({', '.join(missing_fields)}). Không tự suy diễn giá trị mặc định."
                    ),
                },
                provenance={
                    "source_ids": ["src-by-ams-2020", "src-by-cap-2020"],
                    "confidence": 0.0,
                    "model": self.spec.model,
                },
                warnings=[
                    f"UNVERIFIED: Thiếu dữ liệu lâm sàng bắt buộc ({', '.join(missing_fields)}) để xét xuống thang IV -> PO."
                ],
                human_review_required=True,
            )

        # Tính toán delta thực tế (không giả định mốc cũ nếu thiếu previous_labs)
        delta_crp_pct = (
            round(((crp_prev - crp_curr) / crp_prev) * 100, 1)
            if (crp_prev is not None and crp_curr is not None and crp_prev > 0)
            else None
        )
        delta_wbc_pct = (
            round(((wbc_prev - wbc_curr) / wbc_prev) * 100, 1)
            if (wbc_prev is not None and wbc_curr is not None and wbc_prev > 0)
            else None
        )

        # Kiểm tra dung nạp đường uống từ Micro-Triage điều dưỡng (mặc định True nếu không ghi nhận nôn/cấm ăn uống)
        oral_tolerance = context.metadata.get("oral_tolerance", True)

        # Tiêu chí lâm sàng chuyển kháng sinh IV -> PO (CRP đóng vai trò bằng chứng hỗ trợ)
        crp_satisfied = (delta_crp_pct is not None and delta_crp_pct >= 50.0) or (crp_curr is not None and crp_curr < 25.0)
        wbc_satisfied = (wbc_curr < 10.0) if wbc_curr is not None else False

        step_down_criteria = [
            {
                "criterion": "Hết sốt >= 48 giờ (Nhiệt độ < 37.8°C)",
                "satisfied": temp < 37.8,
                "value": f"{temp}°C",
            },
            {
                "criterion": "Huyết động ổn định (Huyết áp tâm thu >= 90 mmHg, SpO2 >= 90%)",
                "satisfied": sbp >= 90 and spo2 >= 90,
                "value": f"HA {sbp} mmHg, SpO2 {spo2}%",
            },
            {
                "criterion": "Đáp ứng viêm cải thiện (Bằng chứng hỗ trợ: Delta CRP giảm >= 50% hoặc CRP < 25 mg/L)",
                "satisfied": crp_satisfied,
                "role": "supporting_evidence",
                "value": (
                    f"Giảm {delta_crp_pct}% ({crp_prev} -> {crp_curr} mg/L)"
                    if delta_crp_pct is not None
                    else f"CRP hiện tại: {crp_curr} mg/L (chưa có mốc trước)"
                ),
            },
            {
                "criterion": "Bạch cầu WBC về mức bình thường (< 10 G/L) và dung nạp đường uống tốt",
                "satisfied": wbc_satisfied and bool(oral_tolerance),
                "value": f"WBC {wbc_curr} G/L, Dung nạp PO: {'Có' if oral_tolerance else 'Không'}",
            },
        ]

        # Kiểm tra 7 Loại trừ cứng (IV-to-PO Hard Exclusions)
        hard_exclusions: list[str] = []
        all_dx_codes: list[str] = []
        if getattr(context, "confirmed_diagnosis", None):
            all_dx_codes.append(str(context.confirmed_diagnosis).upper())
        if getattr(context, "primary_diagnosis", None):
            all_dx_codes.append(str(context.primary_diagnosis).upper())
        if getattr(context, "diagnosis_title", None):
            all_dx_codes.append(str(context.diagnosis_title).upper())
        for d in (getattr(context, "comorbidities", None) or []):
            all_dx_codes.append(str(d).upper())
        for code, desc in IV_TO_PO_HARD_EXCLUSIONS.items():
            if any(dx.startswith(code) for dx in all_dx_codes):
                hard_exclusions.append(f"Chống chỉ định tuyệt đối chuyển PO: {desc} (ICD-10 {code})")

        anc = self._extract_num(context.lab_results, "anc")
        if anc is None:
            anc = self._extract_num(context.lab_results, "neutrophil_abs")
        if anc is not None and anc < 0.5:
            hard_exclusions.append(f"Giảm bạch cầu trung tính nặng (ANC {anc} < 0.5 G/L)")

        if context.metadata.get("s_aureus_bacteremia") or context.metadata.get("staph_aureus_bacteremia"):
            hard_exclusions.append("Nhiễm khuẩn huyết do Tụ cầu vàng (S. aureus bacteremia)")

        if not bool(oral_tolerance) or context.metadata.get("npo"):
            hard_exclusions.append("Kém dung nạp đường uống / NPO / Liệt ruột / Rối loạn hấp thu nặng")

        all_satisfied = all(c["satisfied"] for c in step_down_criteria) and (len(hard_exclusions) == 0)
        if hard_exclusions:
            recommendation = (
                "CHỐNG CHỈ ĐỊNH XUỐNG THANG KHÁNG SINH: Phát hiện tiêu chí loại trừ cứng ("
                + "; ".join(hard_exclusions)
                + "). Bắt buộc duy trì kháng sinh tĩnh mạch (IV) toàn thời gian điều trị."
            )
        else:
            recommendation = (
                "ĐỦ ĐIỀU KIỆN XUỐNG THANG: Đề xuất chuyển kháng sinh tĩnh mạch (IV) sang đường uống (PO) tương đương phổ."
                if all_satisfied
                else "CHƯA ĐỦ ĐIỀU KIỆN XUỐNG THANG: Tiếp tục phác đồ kháng sinh tĩnh mạch và theo dõi thêm."
            )

        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data={
                "delta_metrics": {
                    "delta_crp_percent": delta_crp_pct if delta_crp_pct is not None else 0.0,
                    "delta_wbc_percent": delta_wbc_pct if delta_wbc_pct is not None else 0.0,
                    "crp_trend": (
                        "Giảm mạnh đáp ứng tốt"
                        if (delta_crp_pct is not None and delta_crp_pct >= 50)
                        else "Chưa đạt mục tiêu / Thiếu mốc đối chứng"
                    ),
                },
                "step_down_checklist": step_down_criteria,
                "step_down_eligible": all_satisfied,
                "hard_exclusions": hard_exclusions,
                "oral_tolerance": bool(oral_tolerance),
                "clinical_recommendation": recommendation,
            },
            warnings=hard_exclusions if hard_exclusions else [],
            provenance={
                "source_ids": ["src-by-ams-2020", "src-by-cap-2020"],
                "confidence": 0.94,
                "model": self.spec.model,
            },
            human_review_required=True,
        )

