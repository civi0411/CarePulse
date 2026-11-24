"""Test Suite for Clinical Decision Pipeline & Master Seed Cases (CarePulse Clean Architecture).

Xác thực toàn diện chu trình Hybrid RAG (F0 -> F7) trên các ca bệnh chuẩn trong:
data/patients/seeds/clinical_cases.json
với 3 Đầu Ra Cốt Lõi:
1. Chẩn đoán lâm sàng & DDx (Primary ICD-10 & Differential diagnoses)
2. Phán đoán luồng điều trị (Site-of-care Disposition: Ngoại trú, Nội trú, Cấp cứu ICU)
3. Y lệnh tiên quyết đầu tiên (Prerequisite Initial Orders: CLS bắt buộc, Thuốc kinh nghiệm tuyến 1 qua phanh an toàn DDI/thận/sản khoa, Giám sát điều dưỡng)
4. Cổng kiểm toán F7 trích dẫn Fail-Closed cho LLMs.
"""

import json
from pathlib import Path
import pytest

from core.domain.encounter import Encounter
from core.clinical_domains.doctor.hybrid_pipeline import (
    get_hybrid_pipeline,
    ClinicalDecisionPackage,
)


@pytest.fixture(scope="module")
def clinical_encounters():
    """Tải và chuyển hóa các ca bệnh từ data/patients/seeds/clinical_cases.json thành Encounter domain objects."""
    base = Path(__file__).resolve().parents[3]
    seed_path = base / "data" / "patients" / "seeds" / "clinical_cases.json"
    with open(seed_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    encounters = []
    for p in data["patients"]:
        for enc_raw in p["encounters"]:
            # Chỉ lấy các đợt khám có metadata disposition_expected hoặc đợt khám đầu tiên của ca lâm sàng
            if "disposition_expected" in enc_raw.get("metadata", {}) or enc_raw.get("encounter_id") == "enc-V2611-0042-01":
                enc = Encounter(
                    encounter_id=enc_raw["encounter_id"],
                    patient_id=p["patient_id"],
                    patient_name=p["full_name"],
                    age=2026 - p["dob_year"],
                    gender="male" if p["gender"] == "male" else ("female" if p["gender"] == "female" else "other"),
                    chief_complaint=enc_raw.get("chief_complaint", ""),
                    symptoms=enc_raw.get("symptoms", []),
                    vitals=enc_raw.get("vitals", {}),
                    active_medications=p.get("home_medications", []) or enc_raw.get("active_medications", []),
                    allergies=p.get("known_allergies", []),
                    lab_results=enc_raw.get("lab_results_flat", {}) or enc_raw.get("labs", {}),
                    metadata=enc_raw.get("metadata", {}),
                )
                expected_dx = enc_raw["diagnoses"][0]["icd10"] if enc_raw.get("diagnoses") else "J18.9"
                expected_disp = enc_raw.get("metadata", {}).get("disposition_expected", "INPATIENT_WARD")
                encounters.append({
                    "encounter": enc,
                    "expected_primary_dx": expected_dx,
                    "expected_disposition": expected_disp,
                    "patient_info": p,
                })
    return encounters


def test_master_seed_cases_accuracy(clinical_encounters):
    """Xác thực 100% độ chính xác chẩn đoán và phân luồng trên tập ca bệnh CarePulse."""
    pipeline = get_hybrid_pipeline()
    assert len(clinical_encounters) >= 10

    correct_dx = 0
    correct_disp = 0
    total = len(clinical_encounters)

    for item in clinical_encounters:
        enc: Encounter = item["encounter"]
        pkg: ClinicalDecisionPackage = pipeline.evaluate_encounter(enc)

        exp_dx = item["expected_primary_dx"]
        exp_disp = item["expected_disposition"]

        actual_dx = pkg.primary_diagnosis.icd10
        actual_disp = pkg.disposition.recommendation

        # Cho phép tương thích K21.0 và K21.9 (GERD)
        dx_match = (actual_dx == exp_dx) or (exp_dx.startswith("K21") and actual_dx.startswith("K21"))
        disp_match = (actual_disp == exp_disp)

        if dx_match:
            correct_dx += 1
        if disp_match:
            correct_disp += 1

        # Xác thực y lệnh tiên quyết
        orders = pkg.initial_orders
        assert len(orders.workup_orders) > 0, f"Ca {enc.encounter_id} thiếu CLS bắt buộc"
        assert len(orders.treatment_orders) > 0, f"Ca {enc.encounter_id} thiếu thuốc kinh nghiệm tuyến 1"

        # Xác thực ngữ cảnh kiểm chứng cho LLM
        assert len(pkg.verified_context.fact_catalog) > 0
        assert len(pkg.llm_prompt) > 200

    assert correct_dx == total, f"Độ chính xác DDx: {correct_dx}/{total}"
    assert correct_disp == total, f"Độ chính xác Phân luồng: {correct_disp}/{total}"


def test_warfarin_interaction_safety_guard(clinical_encounters):
    """Xác thực phanh an toàn DDI khi kê đơn cho bệnh nhân đang dùng Warfarin (V2611-0042)."""
    item = next(i for i in clinical_encounters if i["encounter"].patient_id == "V2611-0042")
    pipeline = get_hybrid_pipeline()

    pkg = pipeline.evaluate_encounter(item["encounter"])
    assert pkg.primary_diagnosis.icd10 == "J18.9"
    assert pkg.disposition.recommendation == "INPATIENT_WARD"

    # Lưới an toàn phát hiện tương tác Warfarin
    assert len(pkg.initial_orders.safety_alerts) >= 1
    alert_text = str(pkg.initial_orders.safety_alerts).lower()
    assert "warfarin" in alert_text


def test_preeclampsia_obstetric_ward_gate(clinical_encounters):
    """Xác thực phân tầng nội trú khoa Sản cho thai phụ tiền sản giật (V2611-0205)."""
    item = next(i for i in clinical_encounters if i["encounter"].patient_id == "V2611-0205")
    pipeline = get_hybrid_pipeline()

    pkg = pipeline.evaluate_encounter(item["encounter"])
    assert pkg.primary_diagnosis.icd10 == "O14.9"
    assert pkg.disposition.recommendation == "INPATIENT_WARD"

    empiric_drugs = [d["drug_generic"].lower() for d in pkg.initial_orders.treatment_orders]
    assert any("nifedipine" in d or "labetalol" in d for d in empiric_drugs)


def test_septic_shock_icu_emergency_gate(clinical_encounters):
    """Xác thực phân tầng Cấp cứu Hồi sức tích cực cho sốc nhiễm khuẩn (V2611-0209)."""
    item = next(i for i in clinical_encounters if i["encounter"].patient_id == "V2611-0209")
    pipeline = get_hybrid_pipeline()

    pkg = pipeline.evaluate_encounter(item["encounter"])
    assert pkg.primary_diagnosis.icd10 == "A41.9"
    assert pkg.disposition.recommendation == "ICU_EMERGENCY"
    assert pkg.disposition.severity_tier == "CRITICAL"


def test_fail_closed_llm_citation_validation(clinical_encounters):
    """Xác thực Cổng kiểm toán F7 ngăn chặn ảo giác LLM."""
    item = clinical_encounters[0]
    pipeline = get_hybrid_pipeline()
    pkg = pipeline.evaluate_encounter(item["encounter"])

    valid_id = list(pkg.verified_context.fact_catalog.keys())[0]

    # 1. Trích dẫn hợp lệ
    valid_text = f"Bệnh nhân được chẩn đoán [{valid_id}] và chỉ định phác đồ ban đầu."
    audit_valid = pipeline.validate_llm_citations(valid_text, pkg.verified_context)
    assert audit_valid.is_valid is True
    assert len(audit_valid.valid_citations) >= 1

    # 2. Trích dẫn bịa đặt
    hallucinated_text = "Phát hiện chỉ định lạ [FACT-HALLUCINATED-FAKE-999] từ ngoài hệ thống."
    audit_fake = pipeline.validate_llm_citations(hallucinated_text, pkg.verified_context)
    assert audit_fake.is_valid is False
    assert "FACT-HALLUCINATED-FAKE-999" in audit_fake.invalid_citations

