"""
Diagnostic & Risk Stratification Agent (Stage 2 - GATE_3).
Thực hiện chẩn đoán sơ bộ, xếp hạng chẩn đoán phân biệt (DDx),
tính toán các thang điểm phân tầng nguy cơ (CURB-65, PSI, SMART-COP, qSOFA)
và đính kèm bằng chứng y văn chính thống (Strict Provenance).
"""
from __future__ import annotations

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.clinical_domains.doctor.nlp import clinical_nlp_extractor
from core.clinical_domains.doctor.hybrid_pipeline import FilterContext, get_hybrid_pipeline
from core.clinical_domains.doctor.scoring import calculate_curb65, check_red_flags


class DiagnosticAgent(BaseClinicalAgent):
    """Agent Chẩn đoán & Phân tầng Nguy cơ (Giai đoạn 2 - GATE_3)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("diagnostic.ddx") or AgentSpec(
            agent_id="diagnostic.ddx",
            display_name="Differential Diagnosis Agent",
            owner="lead",
            version="1.0.0",
            risk_tier="high"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        vitals = context.vitals
        raw_symps = list(context.symptoms)

        # 1. Bóc tách triệu chứng bổ sung từ Clinical NLP nếu có chief_complaint
        if context.chief_complaint:
            nlp_res = clinical_nlp_extractor.extract(context.chief_complaint)
            for s in nlp_res.positive_symptoms:
                if s not in raw_symps:
                    raw_symps.append(s)

        # 2. Xây dựng FilterContext và kích hoạt Hybrid RAG Pipeline F0 -> F7
        filter_ctx = FilterContext(
            patient_id=context.patient_id,
            age=context.age,
            sex="M" if context.gender.lower() in ["m", "male", "nam"] else ("F" if context.gender.lower() in ["f", "female", "nu"] else "ALL"),
            symptoms=raw_symps,
            vitals=vitals,
            lab_results={k: float(v) for k, v in context.lab_results.items() if isinstance(v, (int, float))},
            active_meds=context.active_medications,
            allergies=context.allergies
        )

        pipeline = get_hybrid_pipeline()
        pipeline_res = pipeline.execute_diagnostic_pipeline(filter_ctx)

        # 3. Tính toán thang điểm CURB-65, PSI, SMART-COP, qSOFA & Cờ đỏ nguy kịch tính mạng
        curb_res = pipeline_res.get("curb65")
        psi_res = pipeline_res.get("psi")
        smart_cop_res = pipeline_res.get("smart_cop")
        qsofa_res = pipeline_res.get("qsofa")

        if not curb_res:
            bun = context.lab_results.get("bun", context.lab_results.get("urea", 5.0))
            curb_res = calculate_curb65(
                confusion=False,
                urea_high=bun > 7.0,
                rr_high=vitals.get("rr", 20) >= 30,
                bp_low=(vitals.get("sbp", 120) < 90 or vitals.get("dbp", 80) <= 60),
                age=context.age
            )

        red_flags = pipeline_res.get("red_flags") or check_red_flags(context.symptoms, vitals, labs=context.lab_results)

        # 4. Trích xuất ứng viên DDx và Đề xuất Workup từ Knowledge Graph
        primary_diag = pipeline_res.get("primary_diagnosis", {})
        ddx_candidates = pipeline_res.get("differential_diagnoses", [])
        if not ddx_candidates and primary_diag:
            ddx_candidates = [primary_diag]

        workup_orders = pipeline_res.get("suggested_workup", [])
        if not workup_orders:
            workup_orders = [
                {"test_name": "Công thức máu tổng quát (CBC)", "reason": "Đánh giá số lượng bạch cầu và thiếu máu"},
                {"test_name": "Định lượng CRP", "reason": "Dấu ấn phản ứng viêm cấp tính theo dõi kháng sinh"},
                {"test_name": "eGFR & Điện giải đồ", "reason": "Đánh giá chức năng thận trước khi dùng kháng sinh"},
                {"test_name": "X-quang ngực thẳng", "reason": "Xác định tổn thương thâm nhiễm nhu mô phổi"}
            ]

        # 5. Đính kèm Provenance bắt buộc (Bất biến số 3)
        guideline = pipeline_res.get("guideline", {})
        source_id = guideline.get("source_id", "src-by-cap-2020")
        source_ids = [source_id]
        if source_id == "src-by-cap-2020":
            source_ids.append("src-idsa-cap-2019")

        warnings = [rf["message"] for rf in red_flags]
        for anomaly in pipeline_res.get("f0_anomalies", []):
            warnings.append(f"Cảnh báo sinh lý: {anomaly}")

        return AgentResult(
            agent_id=self.agent_id,
            status="warning" if (red_flags or warnings) else "ok",
            data={
                "curb65": curb_res,
                "psi": psi_res,
                "smart_cop": smart_cop_res,
                "qsofa": qsofa_res,
                "red_flags": red_flags,
                "primary_diagnosis": primary_diag,
                "differential_diagnoses": ddx_candidates,
                "active_questions": pipeline_res.get("active_questions", []),
                "workup_panel": pipeline_res.get("workup_panel", {}),
                "suggested_workup": workup_orders,
                "disposition": pipeline_res.get("disposition"),
                "prerequisite_orders": pipeline_res.get("prerequisite_orders"),
                "requires_gate": "GATE_3"
            },
            provenance={
                "source_ids": source_ids,
                "confidence": primary_diag.get("probability", 0.88),
                "model": self.spec.model
            },
            warnings=warnings,
            human_review_required=True
        )

