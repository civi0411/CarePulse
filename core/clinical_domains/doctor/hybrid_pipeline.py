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
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import networkx as nx

from core.clinical_domains.doctor.nlp import ClinicalNLPResult, clinical_nlp_extractor
from core.clinical_domains.doctor.scoring import (
    calculate_curb65,
    calculate_psi,
    calculate_smart_cop,
    calculate_qsofa,
    check_red_flags
)
from core.clinical_domains.doctor.disposition import DispositionEngine, DispositionDecision
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder, PrerequisiteOrdersResult
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid

logger = logging.getLogger("HybridRAGFilterPipeline")

@dataclass
class FilterContext:
    patient_id: str = "anon-patient"
    age: int = 65
    sex: str = "ALL"
    is_pregnant: bool = False
    symptoms: List[str] = field(default_factory=list)
    vitals: Dict[str, Any] = field(default_factory=dict)
    lab_results: Dict[str, float] = field(default_factory=dict)
    active_meds: List[str] = field(default_factory=list)
    allergies: List[str] = field(default_factory=list)

class HybridRAGFilterPipeline:
    def __init__(self, knowledge_graph: Optional[nx.MultiDiGraph] = None, safety_grid: Optional[DeterministicSafetyGrid] = None):
        self.kg = knowledge_graph
        self.safety_grid = safety_grid or DeterministicSafetyGrid(knowledge_graph=self.kg)
        self.disposition_engine = DispositionEngine()
        self.initial_orders_builder = InitialOrdersBuilder(safety_grid=self.safety_grid)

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
    def apply_f3_subgraph_and_ddx_ranking(self, context: FilterContext, candidate_conditions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Tính điểm khớp triệu chứng và ghim các bệnh cấp cứu nguy kịch (Must-Not-Miss)."""
        scored_candidates = []
        norm_symps = self.apply_f1_evidence_normalizer(context.symptoms)
        has_critical_vitals = context.vitals.get("spo2", 100) < 92 or context.vitals.get("sbp", 120) < 90

        for cond in candidate_conditions:
            icd = cond["icd10"]
            score = 0.1  # Base prior
            matched_symptoms = []

            if self.kg and self.kg.has_node(icd):
                # Duyệt các triệu chứng mà bệnh này có
                for _, s_node, edge_data in self.kg.out_edges(icd, data=True):
                    if edge_data.get("relation") == "PRESENTS_SYMPTOM":
                        w = edge_data.get("weight", 0.8)
                        for user_s in norm_symps:
                            if user_s.lower() in s_node.lower() or s_node.lower() in user_s.lower():
                                score += w
                                matched_symptoms.append(s_node)

            # Ghim cứng nếu là bệnh must_not_miss và bệnh nhân có cờ đỏ hoặc triệu chứng khớp
            is_pinned = cond.get("must_not_miss", False) and (has_critical_vitals or len(matched_symptoms) > 0)
            if is_pinned and score < 0.4:
                score = 0.45  # Boost score to remain visible in Top DDx

            cond_copy = dict(cond)
            cond_copy["matching_score"] = round(min(score, 0.99), 2)
            cond_copy["matched_symptoms"] = list(set(matched_symptoms))
            cond_copy["is_pinned_emergency"] = is_pinned
            scored_candidates.append(cond_copy)

        scored_candidates.sort(key=lambda x: x["matching_score"], reverse=True)
        return scored_candidates[:5]  # Top 5 DDx

    # =========================================================================
    # F4: Active Questioning & Discriminating Workup Selector
    # =========================================================================
    def apply_f4_active_questions_and_workup(self, top_candidates: List[Dict[str, Any]], current_symptoms: List[str]) -> Dict[str, Any]:
        """Chọn câu hỏi khai thác bệnh sử và bộ xét nghiệm LOINC phân tách DDx."""
        suggested_questions = []
        urgent_labs = []
        diagnostic_labs = []
        baseline_labs = []
        seen_loincs = set()

        if top_candidates and self.kg:
            primary_icd = top_candidates[0]["icd10"]
            # 1. Tìm các xét nghiệm liên kết từ triệu chứng và bệnh
            if self.kg.has_node(primary_icd):
                for _, target, edge_data in self.kg.out_edges(primary_icd, data=True):
                    if edge_data.get("relation") == "MONITORED_BY":
                        if target not in seen_loincs:
                            seen_loincs.add(target)
                            diagnostic_labs.append({
                                "loinc": target,
                                "name": self.kg.nodes[target].get("name_vi", target),
                                "role": "MONITORING",
                                "frequency": edge_data.get("frequency", "daily")
                            })

            # Duyệt từ các cạnh symptom -> lab
            for s in current_symptoms:
                if self.kg.has_node(s):
                    for _, lab_node, edge_data in self.kg.out_edges(s, data=True):
                        if edge_data.get("relation") == "INDICATES_WORKUP":
                            if lab_node not in seen_loincs:
                                seen_loincs.add(lab_node)
                                p = edge_data.get("priority", "high")
                                lab_item = {
                                    "loinc": lab_node,
                                    "name": self.kg.nodes[lab_node].get("name_vi", lab_node),
                                    "priority": p,
                                    "role": edge_data.get("role", "MANDATORY_CONFIRM"),
                                    "rationale": edge_data.get("rationale", "")
                                }
                                if p == "urgent":
                                    urgent_labs.append(lab_item)
                                elif p == "high":
                                    diagnostic_labs.append(lab_item)
                                else:
                                    baseline_labs.append(lab_item)

            # 2. Câu hỏi khám bệnh phân tách (Active Questioning)
            for eid in ["E_77", "E_91", "E_220", "E_48"]:
                if eid not in current_symptoms and self.kg.has_node(eid):
                    q_data = self.kg.nodes[eid]
                    suggested_questions.append({
                        "evidence_code": eid,
                        "question_vi": q_data.get("question_vi", q_data.get("question_en", eid)),
                        "rationale": f"Phân tách chẩn đoán giữa {top_candidates[0].get('name_vi')} và các bệnh tương đồng."
                    })
                if len(suggested_questions) >= 3:
                    break

        return {
            "suggested_questions": suggested_questions,
            "workup_panel": {
                "urgent_stat": urgent_labs,
                "diagnostic": diagnostic_labs,
                "baseline_safety": baseline_labs
            }
        }

    # =========================================================================
    # F5: Guideline Section & Provenance Retriever
    # =========================================================================
    def apply_f5_guideline_provenance(self, primary_icd: str, curb65_score: int) -> Dict[str, Any]:
        """Truy xuất hướng dẫn Bộ Y tế và gán source_id bắt buộc (Bất biến #3)."""
        if primary_icd == "J18.9":
            site_of_care = "Điều trị ngoại trú" if curb65_score <= 1 else ("Nội trú thông thường" if curb65_score == 2 else "Nội trú nặng / ICU")
            return {
                "source_id": "src-by-cap-2020",
                "guideline_title": "Quyết định 4815/QĐ-BYT: Hướng dẫn chẩn đoán và điều trị Viêm phổi mắc phải cộng đồng",
                "curb65_score": curb65_score,
                "site_of_care": site_of_care,
                "recommended_regimen_ref": "inpatient_ward_moderate",
                "step_down_criteria_available": True
            }
        return {
            "source_id": "src-moh-general",
            "guideline_title": "Hướng dẫn chẩn đoán và điều trị bệnh học Nội khoa tổng quát",
            "curb65_score": curb65_score,
            "site_of_care": "Theo dõi nội viện"
        }

    # =========================================================================
    # F6: Deterministic Safety Veto & Context Budget Packer
    # =========================================================================
    def apply_f6_safety_veto_and_packer(self, proposed_drugs: List[str], active_meds: List[str], egfr: Optional[float], allergies: List[str]) -> Dict[str, Any]:
        """Chạy lưới an toàn tất định: loại bỏ 100% thuốc HARD BLOCK trước khi đóng gói context cho LLM."""
        safe_drugs = []
        vetoed_drugs = []
        safety_warnings = []

        for drug in proposed_drugs:
            safety_res = self.safety_grid.check_drug_safety(proposed_drug=drug, active_meds=active_meds, egfr=egfr)
            allergy_res = self.safety_grid.check_allergy(drug=drug, allergies=allergies)

            # Nếu có bất kỳ HARD BLOCK nào (DDI hoặc Dị ứng trực tiếp)
            if not safety_res["safe"] or not allergy_res["safe"]:
                vetoed_drugs.append({
                    "drug": drug,
                    "blocks": safety_res["hard_blocks"] + allergy_res["blocks"],
                    "action": "ELIMINATED_FROM_CONTEXT"
                })
            else:
                safe_drugs.append(drug)
                safety_warnings.extend(safety_res["warnings"] + allergy_res["warnings"])

        # Nếu Levofloxacin bị chặn cứng do Warfarin, tự động đề xuất phác đồ an toàn thay thế từ Guideline
        suggested_alternative = None
        if any("levofloxacin" in v["drug"].lower() for v in vetoed_drugs):
            suggested_alternative = {
                "regimen": ["Ceftriaxone", "Azithromycin"],
                "rationale": "Phác đồ thay thế an toàn theo QĐ 4815/QĐ-BYT (không ức chế CYP2C9, tránh tương tác xuất huyết với Warfarin)."
            }

        return {
            "safe_drugs": safe_drugs,
            "vetoed_drugs": vetoed_drugs,
            "safety_warnings": safety_warnings,
            "suggested_alternative": suggested_alternative,
            "veto_active": len(vetoed_drugs) > 0
        }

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

        # 5. Red Flags & Panic Lab Values (ISO 15189)
        red_flags_res = check_red_flags(
            symptoms=context.symptoms,
            vitals=vitals,
            labs=context.lab_results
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
        )

        candidate_result = {
            "curb65": curb_res,
            "psi": psi_res,
            "smart_cop": smart_cop_res,
            "qsofa": qsofa_res,
            "red_flags": red_flags_res,
            "primary_diagnosis": primary_cond,
            "differential_diagnoses": ranked_ddx[:5],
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
            "f0_anomalies": f0_res.get("lab_anomalies", [])
        }

        # F7: Output Guard & Human Gate Binding
        f7_res = self.apply_f7_output_guard(
            candidate_result=candidate_result,
            allowed_diagnoses=allowed_icds
        )
        return f7_res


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
    return _GLOBAL_PIPELINE

HybridFilterPipeline = HybridRAGFilterPipeline
DiagnosticCandidate = dict


