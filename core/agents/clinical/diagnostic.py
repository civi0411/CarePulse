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
from core.clinical_domains.doctor.nlp import clinical_nlp_extractor, narrative_clinical_intake_engine
from core.clinical_domains.doctor.hybrid_pipeline import FilterContext, get_hybrid_pipeline
from core.clinical_domains.scoring import calculate_curb65, check_red_flags
from core.clinical_domains.scoring import scoring_registry
from core.domain.intake import ClinicalIntakeNormalizer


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
        intake = ClinicalIntakeNormalizer.normalize(
            context,
            nlp_extractor=clinical_nlp_extractor,
            narrative_extractor=narrative_clinical_intake_engine,
        )
        vitals = intake.vitals
        raw_symps = list(intake.positive_symptoms)
        parsed_labs = dict(intake.numeric_labs)

        filter_ctx = FilterContext(
            patient_id=intake.patient_id,
            age=intake.age,
            sex=intake.sex,
            is_pregnant=intake.is_pregnant,
            trimester=intake.trimester,
            is_lactating=intake.is_lactating,
            comorbidities=intake.comorbidities,
            allergy_details=intake.allergy_details,
            genetic_traits=intake.genetic_traits,
            symptoms=raw_symps,
            negated_symptoms=intake.negated_symptoms,
            vitals=vitals,
            lab_results=parsed_labs,
            qualitative_labs=intake.qualitative_labs,
            imaging_findings=intake.imaging_findings,
            active_meds=intake.active_medications,
            allergies=intake.allergies,
        )

        pipeline = get_hybrid_pipeline()
        pipeline_res = pipeline.execute_diagnostic_pipeline(filter_ctx)

        # 3. Tính toán thang điểm CURB-65, PSI, SMART-COP, qSOFA & Cờ đỏ nguy kịch tính mạng
        curb_res = pipeline_res.get("curb65")
        psi_res = pipeline_res.get("psi")
        smart_cop_res = pipeline_res.get("smart_cop")
        qsofa_res = pipeline_res.get("qsofa")

        # 4. Trích xuất ứng viên DDx và Đề xuất Workup từ Knowledge Graph
        primary_diag = pipeline_res.get("primary_diagnosis", {})
        ddx_candidates = pipeline_res.get("differential_diagnoses", [])
        if not ddx_candidates and primary_diag:
            ddx_candidates = [primary_diag]

        prim_icd = primary_diag.get("icd10", "")
        prim_title = primary_diag.get("condition_name_vi", "").upper()
        is_pulmonary = (
            prim_icd.startswith("J")
            or "PHỔI" in prim_title
            or "HÔ HẤP" in prim_title
            or any(s in str(raw_symps).lower() for s in ("cough", "đờm", "khó thở", "ho ", "sputum", "phổi"))
        )

        # 3b. Phân tầng nguy cơ chuyên biệt: CURB-65 chỉ áp dụng cho bệnh lý hô hấp / viêm phổi
        if not curb_res and is_pulmonary:
            bun_val = parsed_labs.get("bun", parsed_labs.get("urea"))
            rr_val = vitals.get("rr")
            sbp_val = vitals.get("sbp")
            dbp_val = vitals.get("dbp")
            curb_res = calculate_curb65(
                confusion=bool(vitals.get("avpu") in ("V", "P", "U") or (vitals.get("gcs") is not None and vitals.get("gcs", 15) < 15)),
                urea_high=(bun_val > 7.0) if bun_val is not None else False,
                rr_high=(rr_val >= 30) if rr_val is not None else False,
                bp_low=((sbp_val is not None and sbp_val < 90) or (dbp_val is not None and dbp_val <= 60)),
                age=context.age
            )

        # 3c. Đánh giá Thang điểm Lâm sàng Đa chuyên khoa (Unified Scoring Registry: NEWS2, HEART, Wells, ...)
        clinical_scores = scoring_registry.evaluate_all(
            vitals=vitals,
            labs=parsed_labs,
            context={
                "age": context.age,
                "gender": context.gender,
                "is_male": context.gender.lower() in ["m", "male", "nam"],
                "is_pregnant": context.is_pregnant,
                "active_meds": context.active_medications,
                "comorbidities": context.comorbidities,
                "symptoms": raw_symps,
            },
            icd10=prim_icd,
            role="doctor",
        )
        scores_dict = {s.score_id: s.model_dump() for s in clinical_scores}
        news2_score = scores_dict.get("NEWS2")

        red_flags = pipeline_res.get("red_flags") or check_red_flags(
            context.symptoms, vitals, labs=parsed_labs, is_pregnant=context.is_pregnant
        )

        from core.domain.ports import resolve_port
        kg_service = resolve_port("kg_service")

        workup_orders = pipeline_res.get("suggested_workup", [])
        if not workup_orders:
            tier_c = kg_service.get_tier_c_chapter_fallback(prim_icd)
            workup_orders = [
                {"test_name": w.get("name", ""), "loinc": w.get("code", ""), "reason": w.get("rationale", "")}
                for w in tier_c.get("baseline_workup", [])
            ]

        # 5. Đính kèm Provenance bắt buộc (Bất biến số 3) qua KG động
        guideline = pipeline_res.get("guideline", {})
        source_id = guideline.get("source_id") or kg_service.get_guideline_source_for_icd(prim_icd)
        source_ids = [source_id]
        if source_id == "src-by-cap-2020":
            source_ids.append("src-idsa-cap-2019")

        # 5b. Truy xuất bằng chứng ngữ nghĩa 4D từ Dual-Vector Qdrant v3
        retrieved_evidence: list[dict] = []
        retrieval_trace: dict | None = None
        try:
            clusters = kg_service.resolve_syndrome_clusters(raw_symps, icd10_hint=prim_icd)
            top_cluster = clusters[0]["cluster_id"] if clusters else None
            q_text = f"{context.chief_complaint or ''} {prim_title} {' '.join(raw_symps[:5])}".strip() or "chẩn đoán phân biệt"
            chunks, trace = resolve_port("vector_store").retrieve_with_filter_engine(
                query=q_text,
                role="doctor",
                task="ddx",
                runtime_overrides={"icd10": prim_icd, "syndrome_cluster": top_cluster, "limit": 3},
            )
            retrieved_evidence = [
                {
                    "chunk_id": c.get("chunk_id"),
                    "source_id": c.get("source_id"),
                    "title": c.get("title"),
                    "score": c.get("score"),
                    "text": str(c.get("text") or "")[:360],
                }
                for c in chunks[:3]
            ]
            retrieval_trace = trace.model_dump()
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            import logging
            logging.getLogger("DiagnosticAgent").debug("Vector retrieval skipped: %s", exc)

        warnings = [rf["message"] for rf in red_flags]
        for anomaly in pipeline_res.get("f0_anomalies", []):
            warnings.append(f"Cảnh báo sinh lý: {anomaly}")

        # 4b. Phân tích tính liên tục điều trị đa đợt khám (Longitudinal Continuity Engine)
        continuity_insights = None
        prior_encs = context.metadata.get("prior_encounters", [])
        if prior_encs:
            from core.clinical_domains.doctor.continuity import ContinuityEngine
            from core.domain.encounter import Encounter
            curr_enc = Encounter(
                encounter_id=context.encounter_id or "curr-enc",
                patient_id=context.patient_id,
                patient_name=context.patient_name or "Bệnh nhân",
                age=context.age or 50,
                vitals=vitals,
                labs=parsed_labs,
            )
            continuity_insights = ContinuityEngine.analyze_longitudinal_continuity(curr_enc, prior_encs)
            if continuity_insights.is_30d_readmission:
                warnings.append("Cảnh báo tái nhập viện trong 30 ngày (30-day readmission risk).")
            if continuity_insights.prior_antibiotics_90d:
                warnings.append(
                    f"Tiền sử dùng kháng sinh trong 90 ngày: {', '.join(continuity_insights.prior_antibiotics_90d)} "
                    f"(cân nhắc nguy cơ vi khuẩn đa kháng theo QĐ 5631/QĐ-BYT)."
                )
            if continuity_insights.inherited_baseline_creatinine:
                warnings.append(
                    f"Kế thừa Creatinine nền: {continuity_insights.inherited_baseline_creatinine} umol/L từ đợt khám trước."
                )

        return AgentResult(
            agent_id=self.agent_id,
            status="warning" if (red_flags or warnings) else "ok",
            data={
                "curb65": curb_res,
                "psi": psi_res,
                "smart_cop": smart_cop_res,
                "qsofa": qsofa_res,
                "news2": news2_score,
                "clinical_scores": scores_dict,
                "bayesian_belief_state": pipeline_res.get("bayesian_belief_state"),
                "system_entropy": pipeline_res.get("system_entropy", 0.0),
                "red_flags": red_flags,
                "primary_diagnosis": primary_diag,
                "differential_diagnoses": ddx_candidates,
                "falsifications": pipeline_res.get("falsifications", []),
                "active_questions": pipeline_res.get("active_questions", []),
                "workup_panel": pipeline_res.get("workup_panel", {}),
                "suggested_workup": workup_orders,
                "disposition": pipeline_res.get("disposition"),
                "prerequisite_orders": pipeline_res.get("prerequisite_orders"),
                "continuity_insights": continuity_insights.model_dump() if continuity_insights else None,
                "retrieved_evidence_chunks": retrieved_evidence,
                "retrieval_trace": retrieval_trace,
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

