"""
Các hàm xử lý chuyên biệt cho các tầng F3 -> F6 và Falsification của HybridRAGFilterPipeline.
Giữ nguyên hoàn toàn bên trong `core/clinical_domains/doctor/` để không vi phạm Contract 4 (Lateral Coupling).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
import networkx as nx

from core.clinical_domains.doctor.bayesian_ddx import BayesianBeliefState, bayesian_ddx_engine
from core.domain.ports import FilterContext

_GUIDELINE_MAP: Dict[str, Dict[str, Any]] = {
    "J44.1": {
        "source_id": "src-by-copd-2023",
        "guideline_title": "Quyết định 2874/QĐ-BYT: Hướng dẫn chẩn đoán và điều trị Bệnh phổi tắc nghẽn mạn tính (COPD)",
        "site_of_care": "Nội trú Hô hấp",
        "recommended_regimen_ref": "inpatient_copd_moderate",
        "step_down_criteria_available": True,
    },
    "I21.9": {
        "source_id": "SRC_BYT_TIMMACH_2019",
        "guideline_title": "Hướng dẫn chẩn đoán và xử trí Hội chứng vành cấp (Bộ Y tế & Hội Tim mạch)",
        "site_of_care": "ICU / Can thiệp Tim mạch khẩn",
        "recommended_regimen_ref": "stat_coronary_intervention",
        "step_down_criteria_available": False,
    },
    "I50.9": {
        "source_id": "SRC_BYT_ESC_HEART_FAILURE_2022",
        "guideline_title": "QĐ 1857/QĐ-BYT: Hướng dẫn chẩn đoán và điều trị Suy tim cấp và mạn tính",
        "site_of_care": "Nội Tim mạch / ICU",
        "recommended_regimen_ref": "inpatient_hf_decompensated",
        "step_down_criteria_available": True,
    },
    "A41.9": {
        "source_id": "SRC_SSC_2021",
        "guideline_title": "QĐ 3614/QĐ-BYT & Surviving Sepsis Campaign: Hướng dẫn Hồi sức Nhiễm khuẩn huyết",
        "site_of_care": "Hồi sức tích cực (ICU)",
        "recommended_regimen_ref": "stat_sepsis_resuscitation_bundle",
        "step_down_criteria_available": True,
    },
    "E10.1": {
        "source_id": "SRC_ADA_DKA_2023",
        "guideline_title": "Quyết định 5481/QĐ-BYT: Hướng dẫn xử trí Toan Ceton do Đái tháo đường (DKA)",
        "site_of_care": "Cấp cứu / Hồi sức tích cực (ICU)",
        "recommended_regimen_ref": "dka_insulin_fluid_protocol",
        "step_down_criteria_available": True,
    },
    "E87.5": {
        "source_id": "SRC_BYT_CAPCUU_2015",
        "guideline_title": "Quyết định 1493/QĐ-BYT: Hướng dẫn xử trí Tăng Kali máu cấp cứu",
        "site_of_care": "Khoa Cấp cứu",
        "recommended_regimen_ref": "hyperkalemia_emergency_protocol",
        "step_down_criteria_available": False,
    },
    "N17.9": {
        "source_id": "SRC_KDIGO_AKI_2012",
        "guideline_title": "Quyết định 3931/QĐ-BYT & KDIGO: Hướng dẫn chẩn đoán và điều trị Tổn thương thận cấp (AKI)",
        "site_of_care": "Nội Thận / Lọc máu",
        "recommended_regimen_ref": "aki_fluid_hemodialysis_protocol",
        "step_down_criteria_available": True,
    },
    "N39.0": {
        "source_id": "SRC_BYT_TIETNIEU_2015",
        "guideline_title": "Quyết định 3574/QĐ-BYT: Hướng dẫn điều trị Nhiễm khuẩn tiết niệu",
        "site_of_care": "Ngoại trú hoặc Nội trú Thận",
        "recommended_regimen_ref": "uti_empirical_antibiotic",
        "step_down_criteria_available": True,
    },
    "O14.9": {
        "source_id": "SRC_BYT_SAN_2019",
        "guideline_title": "Quyết định 4163/QĐ-BYT: Hướng dẫn chẩn đoán và xử trí Tiền sản giật - Sản giật",
        "site_of_care": "Sản khoa Cấp cứu",
        "recommended_regimen_ref": "preeclampsia_magnesium_sulfate",
        "step_down_criteria_available": False,
    },
    "O24.4": {
        "source_id": "SRC_BYT_DTD_THAIKY_2018",
        "guideline_title": "Quyết định 2282/QĐ-BYT: Hướng dẫn quốc gia về Đái tháo đường thai kỳ",
        "site_of_care": "Quản lý Ngoại trú Sản - Nội tiết",
        "recommended_regimen_ref": "gdm_diet_insulin_protocol",
        "step_down_criteria_available": True,
    },
    "K92.2": {
        "source_id": "src-byt-inpatient-pathways-2026",
        "guideline_title": "Phác đồ Bộ Y tế 2026: Hướng dẫn xử trí Xuất huyết tiêu hóa cấp",
        "site_of_care": "Cấp cứu / Thăm dò Chức năng Nội soi",
        "recommended_regimen_ref": "gi_bleeding_ppi_endoscopy",
        "step_down_criteria_available": True,
    },
    "K85.9": {
        "source_id": "src-byt-inpatient-pathways-2026",
        "guideline_title": "Phác đồ Bộ Y tế 2026: Hướng dẫn chẩn đoán và điều trị Viêm tụy cấp",
        "site_of_care": "Nội Tiêu hóa / Hồi sức",
        "recommended_regimen_ref": "acute_pancreatitis_fluid_resuscitation",
        "step_down_criteria_available": True,
    },
    "I63.9": {
        "source_id": "src-byt-inpatient-pathways-2026",
        "guideline_title": "Phác đồ Bộ Y tế 2026: Hướng dẫn chẩn đoán và xử trí Đột quỵ nhồi máu não cấp",
        "site_of_care": "Đơn vị Đột quỵ (Stroke Unit) / Cấp cứu",
        "recommended_regimen_ref": "stroke_thrombolysis_protocol",
        "step_down_criteria_available": True,
    },
}

_STANDARD_WORKUP_POOL = [
    {"code": "lab_troponin", "name": "Troponin T/I độ nhạy cao", "modality": "blood_lab"},
    {"code": "lab_ddimer", "name": "Định lượng D-Dimer", "modality": "blood_lab"},
    {"code": "lab_lipase", "name": "Định lượng Lipase máu", "modality": "blood_lab"},
    {"code": "lab_nt_probnp", "name": "Định lượng NT-proBNP", "modality": "blood_lab"},
    {"code": "lab_crp", "name": "Định lượng CRP / Procalcitonin", "modality": "blood_lab"},
    {"code": "FIND_CTPA", "name": "Chụp cắt lớp vi tính mạch máu phổi (CTPA)", "modality": "imaging"},
    {"code": "FIND_ECG", "name": "Điện tâm đồ 12 chuyển đạo (ECG)", "modality": "functional"},
]


def match_symptom_tokens(u: str, n: str) -> bool:
    u_str = u.strip().lower()
    n_str = n.strip().lower()
    if u_str == n_str:
        return True
    u_clean = u_str.replace("ant-", "").replace("symp-", "").replace("sign-", "")
    n_clean = n_str.replace("ant-", "").replace("symp-", "").replace("sign-", "")
    if u_clean == n_clean:
        return True
    if u_clean.startswith("e_") or n_clean.startswith("e_"):
        return u_clean == n_clean
    if "edema" in u_clean and "edema" in n_clean:
        return True
    if ("dyspnea" in u_clean or "hypoxemia" in u_clean) and ("dyspnea" in n_clean or "hypoxemia" in n_clean):
        return True
    if "productive-cough" in u_clean and ("productive-cough" in n_clean or "sputum" in n_clean):
        return True
    if "chest-pain" in u_clean and "chest-pain" in n_clean:
        return True
    return False


def _apply_clinical_grounding_boost(
    *,
    icd: str,
    score: float,
    context: FilterContext,
    norm_symps: List[str],
    matched_symptoms: set[str],
    vitals: Dict[str, Any],
    labs: Dict[str, Any],
) -> float:
    sbp = vitals.get("sbp", vitals.get("systolic_bp", 120))
    dbp = vitals.get("dbp", vitals.get("diastolic_bp", 80))
    temp = vitals.get("temp", vitals.get("temperature", 37.0))
    glucose_val = labs.get("glucose", 5.5)
    ph_val = labs.get("ph", 7.4)
    lactate_val = labs.get("lactate", 1.0)
    creat_val = labs.get("creatinine", 80.0)
    egfr_val = labs.get("egfr", 90.0)

    if icd == "J18.9" and (labs.get("crp", 0.0) >= 15.0 or labs.get("wbc", 7.0) >= 10.0 or temp >= 38.0):
        score += 0.85

    if context.is_pregnant:
        if icd.startswith("O14") and (sbp >= 140 or dbp >= 90 or "edema" in str(matched_symptoms)):
            score += 3.8
        elif icd.startswith("O24") and (glucose_val > 6.5 or any("glucose" in s or "diabetes" in s for s in norm_symps)):
            score += 3.8
    elif icd.startswith("O"):
        return 0.0

    if icd.startswith("A41"):
        has_infection = any(s in norm_symps for s in ("symp-fever", "E_91", "symp-rigors")) or temp >= 38.5
        has_shock = sbp < 90 or lactate_val >= 2.0 or any("hypotension" in s or "clammy" in s or "mental" in s for s in norm_symps)
        if has_infection and has_shock:
            score += 4.5

    if icd.startswith("E10") and (glucose_val >= 13.9 or ph_val < 7.30 or any(s in norm_symps for s in ("symp-fruity-breath", "symp-kussmaul-breathing"))):
        score += 4.5

    if icd.startswith("N17") and (creat_val >= 180 or egfr_val < 30 or any(s in norm_symps for s in ("symp-oliguria", "symp-anuria", "E_206"))):
        score += 4.0

    if icd.startswith("K21") and any(s in norm_symps for s in ("symp-heartburn", "symp-acid-regurgitation", "E_173")):
        score += 3.5

    if (icd.startswith("N39") or icd.startswith("N10")) and any(
        s in norm_symps for s in ("symp-dysuria", "symp-urinary-frequency", "symp-urinary-urgency", "E_41", "E_42")
    ):
        score += 3.5

    if icd.startswith("I21") and any(
        s in norm_symps for s in ("symp-crushing-chest-pain", "symp-retrosternal-chest-pain", "symp-radiating-left-arm-jaw")
    ):
        score += 4.0

    if icd == "J44.1" and not any("copd" in m.lower() or "tiêu phế quản" in m.lower() for m in context.active_meds):
        score *= 0.5

    return score


def score_and_rank_ddx(
    *,
    kg: Optional[nx.MultiDiGraph],
    empirical_weights: Dict[str, Dict[str, float]],
    context: FilterContext,
    norm_symps: List[str],
    candidate_conditions: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], BayesianBeliefState]:
    """F3: Tính điểm khớp triệu chứng, grounded boost, Bayes posterior & ghim Must-Not-Miss."""
    vitals = context.vitals or {}
    labs = context.lab_results or {}
    sbp = vitals.get("sbp", vitals.get("systolic_bp", 120))
    spo2 = vitals.get("spo2", 100)
    has_critical_vitals = spo2 < 92 or sbp < 90
    scored_candidates: List[Dict[str, Any]] = []

    for cond in candidate_conditions:
        icd = cond["icd10"]
        score = 0.1
        matched_symptoms: set[str] = set()

        if kg and kg.has_node(icd):
            for _, s_node, edge_data in kg.out_edges(icd, data=True):
                if edge_data.get("relation") != "PRESENTS_SYMPTOM":
                    continue
                w = edge_data.get("weight", 0.8)
                for user_s in norm_symps:
                    if match_symptom_tokens(user_s, s_node) and s_node not in matched_symptoms:
                        matched_symptoms.add(s_node)
                        score += 0.2 if s_node in ("E_55", "symp-e_55", "E_147", "symp-fatigue") else w

        c_name_en = cond.get("name_en", "").lower()
        emp_disease_key = next(
            (d_k for d_k in empirical_weights if d_k in c_name_en or (len(c_name_en) > 4 and c_name_en in d_k)),
            None,
        )
        if emp_disease_key:
            emp_probs = empirical_weights[emp_disease_key]
            for user_s in norm_symps:
                s_clean = user_s.replace("symp-", "").replace("sign-", "").replace("-", " ").lower()
                for emp_s, emp_p in emp_probs.items():
                    if emp_s in s_clean or s_clean in emp_s:
                        score += float(emp_p) * 0.35
                        break

        score = _apply_clinical_grounding_boost(
            icd=icd,
            score=score,
            context=context,
            norm_symps=norm_symps,
            matched_symptoms=matched_symptoms,
            vitals=vitals,
            labs=labs,
        )

        is_pinned = cond.get("must_not_miss", False) and (has_critical_vitals or len(matched_symptoms) > 0)
        if is_pinned and score < 0.4:
            score = 0.45

        cond_copy = dict(cond)
        cond_copy["raw_score"] = round(score, 3)
        cond_copy["matched_symptoms"] = list(matched_symptoms)
        cond_copy["is_pinned_emergency"] = is_pinned
        scored_candidates.append(cond_copy)

    combined_labs = dict(labs)
    combined_labs.update(getattr(context, "qualitative_labs", {}) or {})
    belief_state = bayesian_ddx_engine.compute_posteriors(
        candidate_conditions=candidate_conditions,
        positive_findings=norm_symps,
        negated_findings=getattr(context, "negated_symptoms", None),
        lab_findings=combined_labs,
        imaging_findings=getattr(context, "imaging_findings", None),
    )

    for cond_item in scored_candidates:
        b_item = belief_state.get_candidate(cond_item.get("icd10", ""))
        if b_item:
            cond_item["bayesian_posterior"] = b_item.posterior_probability
            cond_item["post_test_odds"] = b_item.post_test_odds
            cond_item["pre_test_odds"] = b_item.pre_test_odds
            cond_item["is_must_not_miss"] = b_item.is_must_not_miss
            cond_item["rule_out_satisfied"] = b_item.rule_out_satisfied
            cond_item["evidence_chain"] = [e.model_dump() for e in b_item.evidence_chain]
            if b_item.posterior_probability >= 0.30:
                cond_item["raw_score"] = round(cond_item["raw_score"] + (b_item.posterior_probability * 1.5), 3)

    scored_candidates.sort(
        key=lambda x: (
            x["raw_score"],
            x.get("bayesian_posterior", 0.0),
            len(x["matched_symptoms"]),
            x.get("is_pinned_emergency", False),
        ),
        reverse=True,
    )

    top_5 = scored_candidates[:5]
    for idx, item in enumerate(top_5):
        if idx == 0:
            prob = min(0.98, max(0.70, round(item["raw_score"] / 5.0 + 0.50, 2)))
        else:
            top_raw = top_5[0]["raw_score"]
            prob = round(max(0.10, min(0.65, (item["raw_score"] / (top_raw + 1e-4)) * 0.60)), 2)
        item["matching_score"] = prob

    return top_5, belief_state


def select_active_questions_and_workup(
    *,
    kg: Optional[nx.MultiDiGraph],
    belief_state: Optional[BayesianBeliefState],
    top_candidates: List[Dict[str, Any]],
    current_symptoms: List[str],
) -> Dict[str, Any]:
    """F4: Chọn câu hỏi khai thác bệnh sử và bộ xét nghiệm LOINC phân tách DDx."""
    suggested_questions: List[Dict[str, Any]] = []
    urgent_labs: List[Dict[str, Any]] = []
    diagnostic_labs: List[Dict[str, Any]] = []
    baseline_labs: List[Dict[str, Any]] = []
    seen_loincs: set[str] = set()

    if top_candidates and kg:
        primary_icd = top_candidates[0]["icd10"]
        if kg.has_node(primary_icd):
            for _, target, edge_data in kg.out_edges(primary_icd, data=True):
                if edge_data.get("relation") == "MONITORED_BY" and target not in seen_loincs:
                    seen_loincs.add(target)
                    diagnostic_labs.append({
                        "loinc": target,
                        "name": kg.nodes[target].get("name_vi", target),
                        "role": "MONITORING",
                        "frequency": edge_data.get("frequency", "daily"),
                    })

        for s in current_symptoms:
            if not kg.has_node(s):
                continue
            for _, lab_node, edge_data in kg.out_edges(s, data=True):
                if edge_data.get("relation") == "INDICATES_WORKUP" and lab_node not in seen_loincs:
                    seen_loincs.add(lab_node)
                    p = edge_data.get("priority", "high")
                    lab_item = {
                        "loinc": lab_node,
                        "name": kg.nodes[lab_node].get("name_vi", lab_node),
                        "priority": p,
                        "role": edge_data.get("role", "MANDATORY_CONFIRM"),
                        "rationale": edge_data.get("rationale", ""),
                    }
                    if p == "urgent":
                        urgent_labs.append(lab_item)
                    elif p == "high":
                        diagnostic_labs.append(lab_item)
                    else:
                        baseline_labs.append(lab_item)

        for eid in ("E_77", "E_91", "E_220", "E_48"):
            if eid not in current_symptoms and kg.has_node(eid):
                q_data = kg.nodes[eid]
                suggested_questions.append({
                    "evidence_code": eid,
                    "question_vi": q_data.get("question_vi", q_data.get("question_en", eid)),
                    "rationale": f"Phân tách chẩn đoán giữa {top_candidates[0].get('name_vi')} và các bệnh tương đồng.",
                })
            if len(suggested_questions) >= 3:
                break

    discriminating_workups = []
    if belief_state:
        candidate_workups = [
            {"code": item["loinc"], "name": item["name"], "priority": item.get("priority", "urgent")}
            for item in (urgent_labs + diagnostic_labs)
        ]
        for sw in _STANDARD_WORKUP_POOL:
            if not any(sw["code"].lower() in str(cw.get("code", "")).lower() for cw in candidate_workups):
                candidate_workups.append(sw)
        discriminating_workups = bayesian_ddx_engine.select_discriminating_workups(
            belief_state=belief_state,
            available_workup_tests=candidate_workups,
            top_n=3,
        )

    return {
        "suggested_questions": suggested_questions,
        "workup_panel": {
            "urgent_stat": urgent_labs,
            "diagnostic": diagnostic_labs,
            "baseline_safety": baseline_labs,
            "discriminating_workup": discriminating_workups,
        },
    }


def retrieve_guideline_provenance(primary_icd: str, curb65_score: int) -> Dict[str, Any]:
    """F5: Truy xuất hướng dẫn Bộ Y tế và gán source_id bắt buộc."""
    icd_upper = (primary_icd or "").strip().upper()
    if icd_upper == "J18.9":
        return {
            "source_id": "src-by-cap-2020",
            "guideline_title": "Quyết định 4815/QĐ-BYT: Hướng dẫn chẩn đoán và điều trị Viêm phổi mắc phải cộng đồng",
            "site_of_care": "Điều trị ngoại trú" if curb65_score <= 1 else ("Nội trú thông thường" if curb65_score == 2 else "Nội trú nặng / ICU"),
            "recommended_regimen_ref": "inpatient_ward_moderate",
            "step_down_criteria_available": True,
            "curb65_score": curb65_score,
        }
    if icd_upper in _GUIDELINE_MAP:
        res = dict(_GUIDELINE_MAP[icd_upper])
        res["curb65_score"] = curb65_score
        return res
    return {
        "source_id": "src-byt-inpatient-pathways-2026",
        "guideline_title": f"Phác đồ Mẫu 49 Bệnh lý Lâm sàng & Cấp cứu Nội trú Bộ Y tế 2026 ({primary_icd})",
        "curb65_score": curb65_score,
        "site_of_care": "Theo dõi nội viện",
        "step_down_criteria_available": False,
    }


def apply_safety_veto_and_packer(
    *,
    safety_grid: Any,
    proposed_drugs: List[str],
    active_meds: List[str],
    egfr: Optional[float],
    allergies: List[str],
    comorbidities: Optional[List[str]] = None,
    is_pregnant: bool = False,
    is_lactating: bool = False,
    trimester: Optional[int] = None,
) -> Dict[str, Any]:
    """F6: Chạy lưới an toàn tất định loại bỏ 100% thuốc HARD BLOCK."""
    safe_drugs = []
    vetoed_drugs = []
    safety_warnings = []

    for drug in proposed_drugs:
        safety_res = safety_grid.check_drug_safety(
            proposed_drug=drug,
            active_meds=active_meds,
            egfr=egfr,
            comorbidities=comorbidities,
            is_pregnant=is_pregnant,
            is_lactating=is_lactating,
            trimester=trimester,
        )
        allergy_res = safety_grid.check_allergy(drug=drug, allergies=allergies)
        if not safety_res["safe"] or not allergy_res["safe"]:
            vetoed_drugs.append({
                "drug": drug,
                "blocks": safety_res["hard_blocks"] + allergy_res["blocks"],
                "action": "ELIMINATED_FROM_CONTEXT",
            })
        else:
            safe_drugs.append(drug)
            safety_warnings.extend(safety_res["warnings"] + allergy_res["warnings"])

    suggested_alternative = None
    if any("levofloxacin" in v["drug"].lower() for v in vetoed_drugs):
        suggested_alternative = {
            "regimen": ["Ceftriaxone", "Azithromycin"],
            "rationale": "Phác đồ thay thế an toàn theo QĐ 4815/QĐ-BYT (không ức chế CYP2C9, tránh tương tác xuất huyết với Warfarin).",
        }

    return {
        "safe_drugs": safe_drugs,
        "vetoed_drugs": vetoed_drugs,
        "safety_warnings": safety_warnings,
        "suggested_alternative": suggested_alternative,
        "veto_active": len(vetoed_drugs) > 0,
    }


def is_finding_explained_by_comorbidities(finding: str, comorbidities: List[str]) -> bool:
    """Kiểm tra bất thường lâm sàng có được giải thích bởi bệnh nền (comorbidities) hay không."""
    f_lower = finding.lower()
    comorbs_upper = [c.upper() for c in comorbidities]
    rules = (
        (("N18", "CKD"), ("creatinine", "egfr", "suy thận", "urê", "urea", "bun")),
        (("I48", "AFIB"), ("rung nhĩ", "loạn nhịp", "nhịp không đều", "irregular")),
        (("E10", "E11", "E14", "DM"), ("glucose", "đường huyết", "hba1c", "hyperglycemia")),
        (("I10", "I15", "HTN"), ("tăng huyết áp", "huyết áp cao", "sbp > 140", "sbp cao")),
        (("J44", "J45", "COPD"), ("khò khè", "wheezing", "ho mạn tính", "tắc nghẽn")),
    )
    for prefixes, keywords in rules:
        if any(any(p in c for p in prefixes) for c in comorbs_upper) and any(k in f_lower for k in keywords):
            return True
    return False


def evaluate_falsification(
    *,
    candidate_icd: str,
    candidate_name: str,
    symptoms: List[str],
    vitals: Dict[str, Any],
    labs: Dict[str, Any],
    comorbidities: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Đánh giá giả thuyết chẩn đoán phản nghiệm (Pro vs. Con trên Knowledge Graph)."""
    from core.clinical_domains.doctor.disposition import load_disease_card
    from core.domain.evidence import HypothesisFalsification

    comorbs = comorbidities or []
    card = load_disease_card(candidate_icd) or {}
    card_findings = card.get("supporting_findings", {})
    card_symptoms = [s.lower() for s in card_findings.get("symptoms", [])]
    card_signs = [s.lower() for s in card_findings.get("physical_signs", [])]
    card_labs = card.get("lab_patterns", [])

    supporting_evidence: List[str] = []
    refuting_or_missing: List[str] = []
    unexplained_findings: List[str] = []

    clean_patient_symptoms = [s.lower() for s in symptoms]
    for s in clean_patient_symptoms:
        if any(match_symptom_tokens(s, cs) for cs in (card_symptoms + card_signs)):
            supporting_evidence.append(f"Triệu chứng phù hợp: {s}")

    for lp in card_labs:
        loinc = lp.get("loinc")
        direction = lp.get("direction", "HIGH")
        thresh = lp.get("threshold_value", 0.0)
        val = labs.get(loinc)
        if val is not None:
            try:
                v_float = float(val)
                if direction == "HIGH" and v_float >= thresh:
                    supporting_evidence.append(f"Xét nghiệm LOINC {loinc} = {val} {lp.get('unit', '')} tăng phù hợp")
                elif direction == "LOW" and v_float <= thresh:
                    supporting_evidence.append(f"Xét nghiệm LOINC {loinc} = {val} {lp.get('unit', '')} giảm phù hợp")
            except (ValueError, TypeError):
                pass

    if card_symptoms and not supporting_evidence:
        refuting_or_missing.append(f"Thiếu các triệu chứng chỉ điểm chính của {candidate_name} ({', '.join(card_symptoms[:3])})")

    spo2 = vitals.get("spo2")
    if candidate_icd.startswith("J18") and spo2 is not None and spo2 >= 99 and not any("khó thở" in s or "dyspnea" in s for s in clean_patient_symptoms):
        refuting_or_missing.append("SpO2 99% khí trời không ghi nhận khó thở hay suy hô hấp")

    for s in symptoms:
        s_low = s.lower()
        if any(match_symptom_tokens(s_low, cs) for cs in (card_symptoms + card_signs)) or is_finding_explained_by_comorbidities(s, comorbs):
            continue
        if any(red in s_low for red in ("đau ngực", "đau bụng", "hôn mê", "liệt", "nôn máu", "xuất huyết", "free_air", "shock", "tụt huyết áp")):
            unexplained_findings.append(f"Dấu hiệu cấp tính ngoài bệnh cảnh: {s}")

    for k, v in labs.items():
        k_low = k.lower()
        if is_finding_explained_by_comorbidities(k, comorbs):
            continue
        val_raw = v.get("value") if isinstance(v, dict) else (v.value if hasattr(v, "value") else v)
        unit_raw = str(v.get("unit", "") if isinstance(v, dict) else getattr(v, "unit", "")).lower()
        try:
            val_num = float(val_raw)
            if k_low in ("hs_troponin", "hs_trop", "troponin_hs") or ("troponin" in k_low and "ng/l" in unit_raw):
                if val_num > 52.0 and not candidate_icd.startswith("I21"):
                    unexplained_findings.append(f"hs-Troponin tăng cao {val_num} ng/L (chưa giải thích bởi {candidate_name})")
            elif k_low in ("troponin", "trop_i", "trop_t") and val_num > 0.04 and not candidate_icd.startswith("I21"):
                unexplained_findings.append(f"Troponin tăng cao {val_num} ng/mL (chưa giải thích bởi {candidate_name})")
            elif k_low in ("d_dimer", "ddimer"):
                thresh_dd = 0.5 if ("mg/l" in unit_raw or "ug/ml" in unit_raw or val_num < 10.0 and "ng/ml" not in unit_raw) else 500.0
                if val_num > thresh_dd and not candidate_icd.startswith("I26"):
                    unexplained_findings.append(f"D-Dimer tăng cao {val_num} (nguy cơ thuyên tắc mạch)")
        except (ValueError, TypeError):
            pass

    falsification_score = min(1.0, len(refuting_or_missing) * 0.35 + len(unexplained_findings) * 0.25)
    return HypothesisFalsification(
        candidate_icd=candidate_icd,
        candidate_name=candidate_name,
        supporting_evidence=supporting_evidence,
        refuting_or_missing=refuting_or_missing,
        unexplained_findings=unexplained_findings,
        falsification_score=round(falsification_score, 2),
    ).model_dump()

