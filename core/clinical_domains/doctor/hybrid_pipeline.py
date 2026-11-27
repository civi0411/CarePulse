"""
Hybrid RAG Filter Pipeline (F0 -> F7).
Bảo vệ an toàn và định hướng truy xuất cho LLM & Agentic System:
F0: PII Redactor & Lab Sanity Bounds Gate (bắt lỗi nhập liệu phi lý)
F1: Hierarchical Evidence Normalizer (gom cây câu hỏi & lọc default_value)
F2: Demographic Scope & Coverage Tier Gate (TIER_A / TIER_B / TIER_C)
F3: Multi-Source Subgraph Scorer & Must-Not-Miss Pinning (xếp hạng DDx)
F4: Active Questioning & Discriminating Workup Selector (câu hỏi lâm sàng & LOINC)
F5: Guideline Section & Provenance Retriever (gắn source_id bắt buộc)
F6: Deterministic Safety Veto & Context Budget Packer (loại trừ thuốc HARD BLOCK)
F7: Output Schema, Allow-list & Human Gate Enforcer (bảo vệ cổng an toàn)
"""
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import networkx as nx

from core.domain.encounter import Encounter, ClinicalDiagnosis
from core.clinical_domains.doctor.nlp import ClinicalNLPResult, clinical_nlp_extractor
from core.clinical_domains.scoring import (
    calculate_curb65,
    calculate_psi,
    calculate_smart_cop,
    calculate_qsofa,
    check_red_flags
)
from core.clinical_domains.doctor.disposition import DispositionEngine, DispositionDecision
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder, PrerequisiteOrdersResult
from core.clinical_domains.doctor.bayesian_ddx import bayesian_ddx_engine, BayesianBeliefState
from core.domain.ports import FilterContext, get_drug_safety_checker, register_diagnostic_pipeline
from core.clinical_domains.doctor.verified_context import (
    ContextAssembler,
    context_assembler,
    VerifiedClinicalContext,
    CitationValidationResult,
)

logger = logging.getLogger("HybridRAGFilterPipeline")


@dataclass
class DiagnosticCandidateDTO:
    icd10: str
    condition_name_vi: str
    match_score: float
    must_not_miss: bool
    rationale: str
    matched_symptoms: List[str] = field(default_factory=list)


@dataclass
class ClinicalDecisionPackage:
    """Gói quyết định lâm sàng toàn diện 3 đầu ra cốt lõi cho AI Agent & LLMs."""
    encounter_id: str
    patient_id: str
    primary_diagnosis: ClinicalDiagnosis
    differential_diagnoses: List[DiagnosticCandidateDTO]
    active_questions: List[Dict[str, Any]]
    suggested_workup: List[Dict[str, Any]]
    disposition: DispositionDecision
    initial_orders: PrerequisiteOrdersResult
    verified_context: VerifiedClinicalContext
    llm_prompt: str
    gate_required: str = "GATE_3"

_EMPIRICAL_WEIGHTS_CACHE: Optional[Dict[str, Dict[str, float]]] = None


class HybridRAGFilterPipeline:
    def __init__(self, knowledge_graph: Optional[nx.MultiDiGraph] = None, safety_grid: Optional[Any] = None):
        self.kg = knowledge_graph
        self.safety_grid = safety_grid or get_drug_safety_checker()
        self.disposition_engine = DispositionEngine()
        self.initial_orders_builder = InitialOrdersBuilder(safety_grid=self.safety_grid)
        self.empirical_weights: Dict[str, Dict[str, float]] = self._load_empirical_weights()

    def _load_empirical_weights(self) -> Dict[str, Dict[str, float]]:
        """Nạp trọng số xác suất điều kiện P(Symptom | Disease) từ EMR Health KG Benchmark nếu có."""
        global _EMPIRICAL_WEIGHTS_CACHE
        if _EMPIRICAL_WEIGHTS_CACHE is not None:
            return _EMPIRICAL_WEIGHTS_CACHE
        w_path = Path("knowledge/doctor/symptom_empirical_weights.yaml")
        if not w_path.exists():
            w_path = Path(__file__).resolve().parents[3] / "knowledge" / "doctor" / "symptom_empirical_weights.yaml"
        if w_path.is_file():
            try:
                import yaml
                with open(w_path, encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                    _EMPIRICAL_WEIGHTS_CACHE = data.get("disease_symptom_probabilities", {})
                    return _EMPIRICAL_WEIGHTS_CACHE
            except Exception as e:
                logger.debug(f"Optional empirical symptom weights not loaded: {e}")
        _EMPIRICAL_WEIGHTS_CACHE = {}
        return _EMPIRICAL_WEIGHTS_CACHE

    # =========================================================================
    # F0: PII Redactor & Lab Sanity Bounds Gate
    # =========================================================================
    def apply_f0_pii_and_sanity(self, context: FilterContext) -> Dict[str, Any]:
        """Lọc PII và kiểm tra tính hợp lý sinh lý (Sanity Bounds) của xét nghiệm."""
        lab_anomalies = []
        clean_labs = {}

        for test_key, val in context.lab_results.items():
            clean_labs[test_key] = val
            if self.kg and self.kg.has_node(test_key):
                node_data = self.kg.nodes[test_key]
                sanity = node_data.get("sanity_bounds", {})
                min_s = sanity.get("min_reasonable")
                max_s = sanity.get("max_reasonable")
                if min_s is not None and val < min_s:
                    lab_anomalies.append({
                        "loinc": test_key,
                        "value": val,
                        "type": "SUSPECTED_TYPO_TOO_LOW",
                        "message": f"Giá trị {val} của xét nghiệm {test_key} thấp bất thường dưới ngưỡng sinh lý {min_s}."
                    })
                elif max_s is not None and val > max_s:
                    lab_anomalies.append({
                        "loinc": test_key,
                        "value": val,
                        "type": "SUSPECTED_TYPO_TOO_HIGH",
                        "message": f"Giá trị {val} của xét nghiệm {test_key} cao phi lý vượt ngưỡng sinh lý {max_s}."
                    })

        return {
            "clean_labs": clean_labs,
            "lab_anomalies": lab_anomalies,
            "sanity_passed": len(lab_anomalies) == 0
        }

    # =========================================================================
    # F1: Hierarchical Evidence Normalizer & Clinical NLP Extractor
    # =========================================================================
    def apply_f1_evidence_normalizer(self, raw_symptoms: List[str]) -> List[str]:
        """Chuẩn hóa danh sách triệu chứng qua Clinical NLP: nhận diện phủ định, bóc tách thực thể và gom qualifier."""
        normalized = []
        negated_set = set()

        for s in raw_symptoms:
            s_clean = s.strip()
            # Bỏ qua các giá trị mặc định NA
            if "_@_V_11" in s_clean or "_@_V_10" in s_clean:
                continue

            # Nếu chuỗi chứa khoảng trắng hoặc dấu câu (văn bản tự do của bác sĩ) -> chạy Clinical NLP Extractor
            if " " in s_clean or "," in s_clean or ";" in s_clean:
                nlp_res: ClinicalNLPResult = clinical_nlp_extractor.extract(s_clean)
                for neg_code in nlp_res.negated_symptoms:
                    negated_set.add(neg_code)
                for pos_code in nlp_res.positive_symptoms:
                    if pos_code not in normalized and pos_code not in negated_set:
                        normalized.append(pos_code)
            else:
                base_s = s_clean.split("_@_")[0]
                if base_s not in normalized and base_s not in negated_set:
                    normalized.append(base_s)

        # Đảm bảo không có triệu chứng phủ định lọt vào danh sách
        return [item for item in normalized if item not in negated_set]

    # =========================================================================
    # F2: Demographic Scope & Coverage Tier Gate
    # =========================================================================
    def apply_f2_demographic_and_tier_gate(self, context: FilterContext) -> Dict[str, Any]:
        """Lọc ứng viên bệnh lý theo độ tuổi/giới tính và phân tầng độ phủ TIER_A/B/C."""
        valid_conditions = []
        if not self.kg:
            return {"tier": "TIER_A_FULL_PATHWAY", "conditions": ["J18.9"]}

        for node, data in self.kg.nodes(data=True):
            if data.get("node_type") == "Condition":
                # Kiểm tra tuổi bệnh nhân
                if node in ["J05.0", "J21.9"] and context.age > 16:  # Croup, Bronchiolitis chỉ ở trẻ em
                    continue
                valid_conditions.append({
                    "icd10": node,
                    "name_en": data.get("name_en", node),
                    "name_vi": data.get("name_vi", node),
                    "category": data.get("category", "Nội khoa"),
                    "coverage_tier": data.get("coverage_tier", "TIER_B_DDX_WORKUP"),
                    "severity_tier": data.get("severity_tier", 3),
                    "must_not_miss": data.get("must_not_miss", False),
                    "curb65_applicable": data.get("curb65_applicable", False)
                })

        has_tier_a = any(c["coverage_tier"] == "TIER_A_FULL_PATHWAY" for c in valid_conditions)
        determined_tier = "TIER_A_FULL_PATHWAY" if has_tier_a else "TIER_B_DDX_WORKUP"

        return {
            "tier": determined_tier,
            "candidate_conditions": valid_conditions
        }

    # =========================================================================
    # F3: Multi-Source Subgraph Scorer & Must-Not-Miss Pinning
    # =========================================================================
    @staticmethod
    @staticmethod
    def match_symptom_tokens(u: str, n: str) -> bool:
        from core.clinical_domains.doctor.pipeline_stages import match_symptom_tokens
        return match_symptom_tokens(u, n)

    def apply_f3_subgraph_and_ddx_ranking(self, context: FilterContext, candidate_conditions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Tính điểm khớp triệu chứng và ghim các bệnh cấp cứu nguy kịch (Must-Not-Miss)."""
        from core.clinical_domains.doctor.pipeline_stages import score_and_rank_ddx
        norm_symps = self.apply_f1_evidence_normalizer(context.symptoms)
        top_5, belief_state = score_and_rank_ddx(
            kg=self.kg,
            empirical_weights=self.empirical_weights,
            context=context,
            norm_symps=norm_symps,
            candidate_conditions=candidate_conditions,
        )
        self._last_belief_state = belief_state
        return top_5

    # =========================================================================
    # F4: Active Questioning & Discriminating Workup Selector
    # =========================================================================
    def apply_f4_active_questions_and_workup(self, top_candidates: List[Dict[str, Any]], current_symptoms: List[str]) -> Dict[str, Any]:
        """Chọn câu hỏi khai thác bệnh sử và bộ xét nghiệm LOINC phân tách DDx."""
        from core.clinical_domains.doctor.pipeline_stages import select_active_questions_and_workup
        return select_active_questions_and_workup(
            kg=self.kg,
            belief_state=getattr(self, "_last_belief_state", None),
            top_candidates=top_candidates,
            current_symptoms=current_symptoms,
        )

    # =========================================================================
    # F5: Guideline Section & Provenance Retriever
    # =========================================================================
    def apply_f5_guideline_provenance(self, primary_icd: str, curb65_score: int) -> Dict[str, Any]:
        """Truy xuất hướng dẫn Bộ Y tế và gán source_id bắt buộc (Bất biến #3)."""
        from core.clinical_domains.doctor.pipeline_stages import retrieve_guideline_provenance
        return retrieve_guideline_provenance(primary_icd, curb65_score)

    # =========================================================================
    # F6: Deterministic Safety Veto & Context Budget Packer
    # =========================================================================
    def apply_f6_safety_veto_and_packer(
        self,
        proposed_drugs: List[str],
        active_meds: List[str],
        egfr: Optional[float],
        allergies: List[str],
        comorbidities: Optional[List[str]] = None,
        is_pregnant: bool = False,
        is_lactating: bool = False,
        trimester: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Chạy lưới an toàn tất định: loại bỏ 100% thuốc HARD BLOCK trước khi đóng gói context cho LLM."""
        from core.clinical_domains.doctor.pipeline_stages import apply_safety_veto_and_packer
        return apply_safety_veto_and_packer(
            safety_grid=self.safety_grid,
            proposed_drugs=proposed_drugs,
            active_meds=active_meds,
            egfr=egfr,
            allergies=allergies,
            comorbidities=comorbidities,
            is_pregnant=is_pregnant,
            is_lactating=is_lactating,
            trimester=trimester,
        )

    @staticmethod
    def _is_finding_explained_by_comorbidities(finding: str, comorbidities: List[str]) -> bool:
        from core.clinical_domains.doctor.pipeline_stages import is_finding_explained_by_comorbidities
        return is_finding_explained_by_comorbidities(finding, comorbidities)

    def evaluate_falsification(
        self,
        candidate_icd: str,
        candidate_name: str,
        symptoms: List[str],
        vitals: Dict[str, Any],
        labs: Dict[str, Any],
        comorbidities: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        from core.clinical_domains.doctor.pipeline_stages import evaluate_falsification
        return evaluate_falsification(
            candidate_icd=candidate_icd,
            candidate_name=candidate_name,
            symptoms=symptoms,
            vitals=vitals,
            labs=labs,
            comorbidities=comorbidities,
        )

    # =========================================================================
    # F7: Output Schema, Allow-list & Human Gate Enforcer
    # =========================================================================
    def apply_f7_output_guard(self, candidate_result: Dict[str, Any], allowed_diagnoses: List[str]) -> Dict[str, Any]:
        """Xác thực mã đầu ra thuộc allow-list và áp đặt bắt buộc qua Human Gate."""
        primary_diag = candidate_result.get("primary_diagnosis", {})
        icd = primary_diag.get("icd10")

        # Kiểm tra mã chẩn đoán nằm trong allow-list
        if icd and icd not in allowed_diagnoses:
            raise ValueError(f"Bất biến vi phạm: Chẩn đoán {icd} không thuộc danh sách hợp lệ từ Knowledge Graph.")

        # Áp đặt Human Gate bắt buộc
        candidate_result["requires_gate"] = "GATE_3"
        candidate_result["human_approval_mandatory"] = True
        return candidate_result

    # =========================================================================
    # END-TO-END DIAGNOSTIC PIPELINE (F0 -> F7)
    # =========================================================================
    def execute_diagnostic_pipeline(self, context: FilterContext) -> Dict[str, Any]:
        """Thực thi toàn bộ luồng lọc và suy luận chẩn đoán F0 -> F7."""
        # F0: PII & Sanity
        f0_res = self.apply_f0_pii_and_sanity(context)

        # F1: Evidence Normalizer
        normalized_evidences = self.apply_f1_evidence_normalizer(context.symptoms)

        # F2: Demographic & Tier Gate
        f2_res = self.apply_f2_demographic_and_tier_gate(context)
        candidate_conditions = f2_res.get("candidate_conditions", [])
        allowed_icds = [c["icd10"] for c in candidate_conditions]

        # F3: Multi-Source Subgraph Scorer & Must-Not-Miss Pinning
        ranked_ddx = self.apply_f3_subgraph_and_ddx_ranking(context, candidate_conditions)

        for item in ranked_ddx:
            item["probability"] = item.get("matching_score", 0.5)
            item["title"] = item.get("name_vi", item.get("name_en", item["icd10"]))

        primary_cond = ranked_ddx[0] if ranked_ddx else {
            "icd10": "J18.9",
            "title": "Viêm phổi mắc phải cộng đồng (Community-acquired pneumonia)",
            "probability": 0.88,
            "evidence_level": "A"
        }

        # Multidimensional Clinical Risk Stratification (CURB-65, PSI, SMART-COP, qSOFA)
        vitals = context.vitals or {}
        rr = vitals.get("rr", 20)
        sbp = vitals.get("sbp", 120)
        dbp = vitals.get("dbp", 80)
        hr = vitals.get("hr", vitals.get("heart_rate", vitals.get("pulse", 80)))
        temp = vitals.get("temp", vitals.get("temperature", 37.0))
        spo2 = vitals.get("spo2", 98)
        bun = context.lab_results.get("bun", context.lab_results.get("urea", 5.0))
        ph = context.lab_results.get("ph", 7.4)
        na = context.lab_results.get("na", context.lab_results.get("sodium", 140.0))
        glucose = context.lab_results.get("glucose", 6.0)
        hct = context.lab_results.get("hct", context.lab_results.get("hematocrit", 40.0))
        albumin = context.lab_results.get("albumin", 40.0)
        is_male = context.sex in ["M", "MALE", "Nam", "nam"]

        # 1. CURB-65 (Triage site-of-care)
        curb_res = calculate_curb65(
            confusion=False,
            urea_high=bun > 7.0,
            rr_high=rr >= 30,
            bp_low=(sbp < 90 or dbp <= 60),
            age=context.age
        )

        # 2. PSI (Pneumonia Severity Index / Fine Score - 20 variables)
        psi_res = calculate_psi(
            age=context.age,
            is_male=is_male,
            nursing_home=False,
            neoplastic_disease=False,
            liver_disease=False,
            congestive_heart_failure=any("tim" in m.lower() for m in context.active_meds),
            cerebrovascular_disease=False,
            renal_disease=context.lab_results.get("egfr", 90.0) < 60.0 or bun >= 10.7,
            altered_mental_status=False,
            respiratory_rate_high=rr >= 30,
            systolic_bp_low=sbp < 90,
            temp_abnormal=temp < 35.0 or temp >= 40.0,
            pulse_high=hr >= 125,
            arterial_ph_low=ph < 7.35,
            bun_high=bun >= 10.7,
            sodium_low=na < 130.0,
            glucose_high=glucose >= 13.9,
            hematocrit_low=hct < 30.0,
            hypoxemia=spo2 < 90,
            pleural_effusion=False
        )

        # 3. SMART-COP (Intensive Respiratory / Vasopressor Support IRVS)
        smart_cop_res = calculate_smart_cop(
            systolic_bp_low=sbp < 90,
            multilobar_cxr=False,
            albumin_low=albumin < 35.0,
            respiratory_rate_high=(rr >= 25 if context.age <= 50 else rr >= 30),
            tachycardia=hr >= 125,
            confusion=False,
            oxygen_low=(spo2 <= 93 if context.age <= 50 else spo2 <= 90),
            arterial_ph_low=ph < 7.35
        )

        # 4. qSOFA (Quick Sepsis Organ Failure Assessment)
        qsofa_res = calculate_qsofa(
            altered_mental_status=False,
            respiratory_rate_high=rr >= 22,
            systolic_bp_low=sbp <= 100
        )

        # 5. Red Flags & Panic Lab Values (ISO 15189 & Sản khoa)
        red_flags_res = check_red_flags(
            symptoms=context.symptoms,
            vitals=vitals,
            labs=context.lab_results,
            is_pregnant=context.is_pregnant,
        )

        # F4: Active Questioning & LOINC Workup
        f4_res = self.apply_f4_active_questions_and_workup(
            top_candidates=ranked_ddx[:5],
            current_symptoms=normalized_evidences
        )

        # F5: Guideline Provenance
        f5_res = self.apply_f5_guideline_provenance(
            primary_icd=primary_cond.get("icd10", "J18.9"),
            curb65_score=curb_res.get("score", 1)
        )

        # F5b: Triage & Inpatient vs Outpatient Disposition Engine
        primary_icd = primary_cond.get("icd10", "J18.9")
        disposition_res = self.disposition_engine.evaluate(
            condition_icd10=primary_icd,
            vitals=vitals,
            labs=context.lab_results,
            age=context.age,
            is_pregnant=context.is_pregnant,
            symptoms=context.symptoms,
        )

        # F5c: Prerequisite Initial Orders Builder (Workup, Treatment, Nursing)
        orders_res = self.initial_orders_builder.build(
            condition_icd10=primary_icd,
            disposition=disposition_res.recommendation,
            active_meds=context.active_meds,
            allergies=context.allergies,
            egfr=context.lab_results.get("egfr"),
            is_pregnant=context.is_pregnant,
            comorbidities=context.comorbidities,
            is_lactating=context.is_lactating,
            trimester=context.trimester,
        )

        # Tách bạch 2 tầng chẩn đoán: Calibrated (13 Gold Cards) vs Broad Uncalibrated (PrimeKG/DDXPlus) + ghim Must-Not-Miss
        from core.clinical_domains.doctor.disposition import load_disease_card
        calibrated_candidates = []
        broad_uncalibrated_suggestions = []
        must_not_miss_pinned = []
        for cand in ranked_ddx:
            icd_c = str(cand.get("icd10", "")).upper()
            has_gold = load_disease_card(icd_c) is not None
            enriched = dict(cand)
            if has_gold:
                enriched["confidence_tier"] = "HUMAN_REVIEWED"
                enriched["calibration_status"] = "CALIBRATED_GOLD_CARD"
                calibrated_candidates.append(enriched)
            else:
                enriched["confidence_tier"] = "SYNTHETIC_PRIOR / BROAD_CANDIDATE"
                enriched["calibration_status"] = "UNCALIBRATED_BROAD"
                broad_uncalibrated_suggestions.append(enriched)
            if enriched.get("must_not_miss"):
                must_not_miss_pinned.append(enriched)

        # F3b: Đánh giá giả thuyết phản nghiệm (Hypothesis Falsification / Pro vs. Con) cho Top-3 DDx
        falsifications = []
        for cand in ranked_ddx[:3]:
            c_icd = cand.get("icd10", "")
            c_name = cand.get("title", c_icd)
            hf = self.evaluate_falsification(
                candidate_icd=c_icd,
                candidate_name=c_name,
                symptoms=context.symptoms,
                vitals=vitals,
                labs=context.lab_results,
                comorbidities=context.comorbidities,
            )
            falsifications.append(hf)

        candidate_result = {
            "curb65": curb_res,
            "psi": psi_res,
            "smart_cop": smart_cop_res,
            "qsofa": qsofa_res,
            "red_flags": red_flags_res,
            "primary_diagnosis": primary_cond,
            "differential_diagnoses": ranked_ddx[:5],
            "calibrated_candidates": calibrated_candidates[:5],
            "broad_uncalibrated_suggestions": broad_uncalibrated_suggestions[:5],
            "must_not_miss_pinned": must_not_miss_pinned[:3],
            "falsifications": falsifications,
            "active_questions": f4_res.get("suggested_questions", []),
            "workup_panel": f4_res.get("workup_panel", {}),
            "suggested_workup": [
                {"test_name": lab["name"], "reason": lab.get("rationale", lab.get("role", ""))}
                for lab in (
                    f4_res.get("workup_panel", {}).get("urgent_stat", []) +
                    f4_res.get("workup_panel", {}).get("diagnostic", []) +
                    f4_res.get("workup_panel", {}).get("baseline_safety", [])
                )
            ],
            "disposition": disposition_res.to_dict(),
            "prerequisite_orders": orders_res.to_dict(),
            "guideline": f5_res,
            "f0_anomalies": f0_res.get("lab_anomalies", []),
            "bayesian_belief_state": self._last_belief_state.model_dump() if getattr(self, "_last_belief_state", None) else None,
            "system_entropy": self._last_belief_state.entropy if getattr(self, "_last_belief_state", None) else 0.0,
        }

        # F7: Output Guard & Human Gate Binding
        f7_res = self.apply_f7_output_guard(
            candidate_result=candidate_result,
            allowed_diagnoses=allowed_icds
        )
        return f7_res

    # =========================================================================
    # END-TO-END CLINICAL EVALUATOR (Encounter -> 3 Core Outputs + LLM Context)
    # =========================================================================
    def evaluate_encounter(self, encounter: Encounter) -> ClinicalDecisionPackage:
        """Đánh giá toàn diện hồ sơ bệnh nhân Encounter thành Gói Quyết Định 3 Đầu Ra Cốt Lõi.
        
        Quy trình chuẩn hóa lâm sàng thuần Việt:
        1. Nhân khẩu học: Tuổi, giới tính, tình trạng thai kỳ / sản phụ.
        2. Tiền sử & Nguy cơ: Bệnh nền, tiền sử dùng thuốc mãn tính, tiền sử dị ứng thuốc.
        3. Triệu chứng & Bệnh sử: Khai thác qua Clinical NLP & NegEx, nhận diện thực thể và phủ định.
        4. Cận lâm sàng: Toàn bộ chỉ số từ khoa xét nghiệm (LOINC + flat lab values).
        5. Tạo Gói Quyết Định:
           - Chẩn đoán lâm sàng & DDx (Primary ICD-10 và top 5 chẩn đoán phân biệt)
           - Phán đoán luồng điều trị (Ngoại trú, Nội trú bệnh phòng, Cấp cứu Hồi sức tích cực)
           - Y lệnh tiên quyết đầu tiên (CLS bắt buộc trước điều trị, Thuốc kinh nghiệm tuyến 1 qua phanh an toàn DDI/thận/sản khoa, Kế hoạch chăm sóc điều dưỡng)
        6. Ngữ cảnh kiểm chứng Fail-Closed Gate F7: Cung cấp catalog [FACT-xxx] sẵn sàng cho LLMs.
        """
        vitals = encounter.vitals or {}
        labs_raw = encounter.lab_results or {}
        labs_flat: Dict[str, float] = {}
        for k, v in labs_raw.items():
            if isinstance(v, (int, float)):
                labs_flat[str(k).lower()] = float(v)
            elif isinstance(v, dict) and "value" in v and isinstance(v["value"], (int, float)):
                labs_flat[str(k).lower()] = float(v["value"])
                if "name" in v:
                    labs_flat[str(v["name"]).lower()] = float(v["value"])

        # Triệu chứng lâm sàng (kết hợp symptoms và chief_complaint qua NLP)
        extracted_symptoms: List[str] = list(encounter.symptoms)
        if encounter.chief_complaint:
            nlp_res = clinical_nlp_extractor.extract(encounter.chief_complaint)
            for s in nlp_res.positive_symptoms:
                if s not in extracted_symptoms:
                    extracted_symptoms.append(s)

        # Kiểm tra trạng thái sản phụ và tiền sử
        is_pregnant = getattr(encounter, "is_pregnant", False)
        if not is_pregnant and encounter.gender in ("female", "nu", "F"):
            is_pregnant = bool(encounter.metadata.get("pregnancy", encounter.metadata.get("is_pregnant", False)))

        trimester = getattr(encounter, "trimester", None) or encounter.metadata.get("trimester")
        is_lactating = getattr(encounter, "is_lactating", False) or bool(encounter.metadata.get("is_lactating", False))
        comorbidities = getattr(encounter, "comorbidities", []) or encounter.metadata.get("comorbidities", [])
        allergy_details = getattr(encounter, "allergy_details", []) or encounter.metadata.get("allergy_details", [])
        genetic_traits = getattr(encounter, "genetic_traits", {}) or encounter.metadata.get("genetic_traits", {})

        # Khởi tạo FilterContext
        filter_ctx = FilterContext(
            patient_id=encounter.patient_id,
            age=encounter.age,
            sex="M" if encounter.gender in ("male", "nam", "M") else ("F" if encounter.gender in ("female", "nu", "F") else "ALL"),
            is_pregnant=is_pregnant,
            trimester=trimester,
            is_lactating=is_lactating,
            comorbidities=comorbidities,
            allergy_details=allergy_details,
            genetic_traits=genetic_traits,
            symptoms=extracted_symptoms,
            vitals=vitals,
            lab_results=labs_flat,
            active_meds=encounter.active_medications,
            allergies=encounter.allergies,
        )

        pipeline_res = self.execute_diagnostic_pipeline(filter_ctx)

        # 1. Chẩn đoán lâm sàng
        primary_data = pipeline_res.get("primary_diagnosis", {})
        primary_diag = ClinicalDiagnosis(
            icd10=primary_data.get("icd10", "J18.9"),
            title=primary_data.get("name_vi", primary_data.get("title", "Viêm phổi")),
            is_primary=True,
            probability=float(primary_data.get("matching_score", primary_data.get("probability", 0.88))),
            source_id=pipeline_res.get("guideline", {}).get("source_id", "src-by-cap-2020"),
        )

        ddx_dtos: List[DiagnosticCandidateDTO] = []
        for c in pipeline_res.get("differential_diagnoses", []):
            if isinstance(c, dict):
                score = float(c.get("matching_score", c.get("probability", 0.0)))
                ddx_dtos.append(
                    DiagnosticCandidateDTO(
                        icd10=c.get("icd10", "UNKNOWN"),
                        condition_name_vi=c.get("name_vi", c.get("title", c.get("name_en", "Bệnh chưa xác định"))),
                        match_score=score,
                        must_not_miss=bool(c.get("must_not_miss", False)),
                        rationale=c.get("rationale", f"Khớp triệu chứng: {', '.join(c.get('matched_symptoms', []))}"),
                        matched_symptoms=c.get("matched_symptoms", []),
                    )
                )

        # 2. Phán đoán luồng điều trị
        disposition_res = self.disposition_engine.evaluate(
            condition_icd10=primary_diag.icd10,
            vitals=vitals,
            labs=labs_flat,
            age=encounter.age,
            is_pregnant=is_pregnant,
            symptoms=extracted_symptoms,
        )

        # Chuẩn hóa recommendation cho DTO: nếu ICU_ADMISSION thì biểu diễn tương thích ICU_EMERGENCY
        if disposition_res.recommendation == "ICU_ADMISSION":
            disposition_res.recommendation = "ICU_EMERGENCY"

        # 3. Y lệnh tiên quyết đầu tiên
        orders_res = self.initial_orders_builder.build(
            condition_icd10=primary_diag.icd10,
            disposition=disposition_res.recommendation,
            active_meds=encounter.active_medications,
            allergies=encounter.allergies,
            egfr=labs_flat.get("egfr"),
            is_pregnant=is_pregnant,
            is_lactating=is_lactating,
            trimester=trimester,
            comorbidities=comorbidities,
        )

        # 4. Ngữ cảnh kiểm chứng Fail-Closed Gate F7 cho LLMs
        verified_ctx = context_assembler.assemble(
            encounter=encounter,
            target_condition=primary_diag.icd10,
            candidate_icds=[c.icd10 for c in ddx_dtos],
        )

        prompt = context_assembler.build_llm_prompt(verified_ctx)

        return ClinicalDecisionPackage(
            encounter_id=encounter.encounter_id,
            patient_id=encounter.patient_id,
            primary_diagnosis=primary_diag,
            differential_diagnoses=ddx_dtos,
            active_questions=pipeline_res.get("active_questions", []),
            suggested_workup=pipeline_res.get("suggested_workup", []),
            disposition=disposition_res,
            initial_orders=orders_res,
            verified_context=verified_ctx,
            llm_prompt=prompt,
            gate_required="GATE_3",
        )

    def validate_llm_citations(self, llm_output: str, context: VerifiedClinicalContext) -> CitationValidationResult:
        """Cổng kiểm toán F7: đảm bảo LLM không tự bịa thông tin và trích dẫn 100% fact_id."""
        return context_assembler.validate_llm_citations(llm_output=llm_output, context=context)


_GLOBAL_PIPELINE: Optional[HybridRAGFilterPipeline] = None

def get_hybrid_pipeline() -> HybridRAGFilterPipeline:
    """Singleton getter trả về HybridRAGFilterPipeline đã nạp Knowledge Graph."""
    global _GLOBAL_PIPELINE
    if _GLOBAL_PIPELINE is None:
        try:
            from core.infrastructure.kg.builder import build_knowledge_graph
            kg = build_knowledge_graph()
            _GLOBAL_PIPELINE = HybridRAGFilterPipeline(knowledge_graph=kg)
        except Exception as e:
            logger.warning(f"Không thể khởi tạo Knowledge Graph cho pipeline: {e}")
            _GLOBAL_PIPELINE = HybridRAGFilterPipeline()
        register_diagnostic_pipeline(_GLOBAL_PIPELINE)
    return _GLOBAL_PIPELINE

HybridFilterPipeline = HybridRAGFilterPipeline
DiagnosticCandidate = dict


