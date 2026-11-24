"""
Tests for Standardized DATA Models and DerivedTimeline Extensions.
Xác thực AuthorityTier, ImagingFinding, PKTailEntry, BedsideDevice,
supersedes_fact_id, 6 problem_axes, và renal_stability (AKI Guard).
"""
import pytest
from core.domain.encounter import (
    AuthorityTier,
    BedsideDevice,
    ClinicalDiagnosis,
    DiagnosticReport,
    Encounter,
    ImagingFinding,
    LabValue,
    PKTailEntry,
    ServiceRequest,
)
from core.domain.timeline import DerivedTimeline


def test_standardized_domain_entities_instantiation():
    """Kiểm tra khởi tạo các thực thể dữ liệu mới: ImagingFinding, PKTailEntry, BedsideDevice."""
    finding = ImagingFinding(
        finding_code="FIND_LUNG_CONSOLIDATION_RIGHT",
        modality="XRAY",
        organ_system="RESPIRATORY",
        severity="SEVERE",
        surgical_urgency=False,
        authority_tier="TIER_A",
    )
    assert finding.finding_code == "FIND_LUNG_CONSOLIDATION_RIGHT"
    assert finding.modality == "XRAY"
    assert finding.authority_tier == "TIER_A"

    pk_tail = PKTailEntry(
        atc_code="B01AC06",
        drug_name="Aspirin",
        last_given_at="2026-11-22T08:00:00Z",
        effective_until="2026-11-25T08:00:00Z",
        bleeding_or_metabolic_risk="BLEEDING_HIGH",
    )
    assert pk_tail.atc_code == "B01AC06"
    assert pk_tail.bleeding_or_metabolic_risk == "BLEEDING_HIGH"

    device = BedsideDevice(
        device_id="dev-01",
        device_type="PERIPHERAL_IV",
        site="Cẳng tay trái",
        vip_phlebitis_score=1,
    )
    assert device.device_type == "PERIPHERAL_IV"
    assert device.vip_phlebitis_score == 1


def test_supersedes_fact_id_in_derived_timeline():
    """Kiểm tra Tier A ghi đè Tier C qua supersedes_fact_id: fact bị ghi đè chuyển sang superseded."""
    ec = Encounter(
        encounter_id="enc-test-01",
        patient_id="pat-01",
        patient_name="Bệnh nhân Test",
        age=65,
        diagnostic_reports=[
            DiagnosticReport(
                report_id="rep-ai-ecg",
                encounter_id="enc-test-01",
                report_title="ECG AI Triage",
                modality="functional",
                findings="Nghi ngờ kéo dài QTc",
                impression="Prolonged QTc",
                authority_tier="TIER_C",
                structured_findings=[
                    ImagingFinding(
                        finding_code="FIND_ECG_PROLONGED_QT",
                        modality="ECG",
                        organ_system="CARDIOVASCULAR",
                        severity="SEVERE",
                        qtc_ms=520,
                        authority_tier="TIER_C",
                    )
                ],
            ),
            DiagnosticReport(
                report_id="rep-doc-ecg",
                encounter_id="enc-test-01",
                report_title="ECG Bác sĩ Tim mạch duyệt",
                modality="functional",
                findings="ECG bình thường, máy đo nhầm sóng T",
                impression="Normal ECG",
                authority_tier="TIER_A",
                structured_findings=[
                    ImagingFinding(
                        finding_code="FIND_ECG_NORMAL",
                        modality="ECG",
                        organ_system="CARDIOVASCULAR",
                        severity="NORMAL",
                        qtc_ms=430,
                        authority_tier="TIER_A",
                        supersedes_fact_id="FACT-TL-001",
                    )
                ],
            ),
        ],
    )

    tl = DerivedTimeline.build(ec)
    assert len(tl.fact_catalog) >= 2
    # Fact đầu tiên bị ghi đè bởi supersedes_fact_id
    f1 = tl.fact_catalog["FACT-TL-001"]
    assert f1.status == "superseded"
    assert f1.authority_tier == "TIER_C"

    # active_fact_catalog và to_verifier_catalog phải loại trừ fact bị superseded
    assert "FACT-TL-001" not in tl.active_fact_catalog
    assert "FACT-TL-002" in tl.active_fact_catalog
    verifier_cat = tl.to_verifier_catalog()
    assert "FACT-TL-001" not in verifier_cat
    assert "FACT-TL-002" in verifier_cat


def test_six_problem_axes_classification():
    """Kiểm tra phân loại đúng 6 trục cơ quan từ chẩn đoán chính và bệnh đồng mắc."""
    ec = Encounter(
        encounter_id="enc-axes-01",
        patient_id="pat-02",
        patient_name="Nguyễn Văn B",
        age=72,
        primary_diagnosis=ClinicalDiagnosis(
            icd10="J18.9",
            title="Viêm phổi mắc phải cộng đồng nặng",
            is_primary=True,
        ),
        comorbidities=[
            "Tăng huyết áp vô căn (I10)",
            "Đái tháo đường type 2 (E11)",
            "Bệnh thận mạn giai đoạn 3b (N18.3)",
            "Viêm loét dạ dày tá tràng (K25)",
            "Sa sút trí tuệ mạch máu (F01)",
        ],
    )

    tl = DerivedTimeline.build(ec)
    axes = tl.problem_axes
    assert len(axes["acute"]) > 0  # Viêm phổi
    assert len(axes["cardiovascular"]) > 0  # Tăng huyết áp
    assert len(axes["endocrine"]) > 0  # Đái tháo đường
    assert len(axes["renal"]) > 0  # Bệnh thận mạn
    assert len(axes["gi"]) > 0  # Viêm loét dạ dày
    assert len(axes["neuro_geriatric"]) > 0  # Sa sút trí tuệ


def test_renal_stability_and_aki_guard():
    """Kiểm tra đánh giá AKI_SUSPECTED khi Creatinine tăng >= 50% hoặc UNSTABLE_HEMODYNAMICS khi SBP < 90."""
    # Ca 1: Huyết động không ổn định (SBP < 90)
    ec_shock = Encounter(
        encounter_id="enc-shock",
        patient_id="pat-shock",
        patient_name="Bệnh nhân Tụt HA",
        age=50,
        vitals={"sbp": 82, "dbp": 50, "hr": 115, "temp": 38.5},
    )
    tl_shock = DerivedTimeline.build(ec_shock)
    assert tl_shock.renal_stability == "UNSTABLE_HEMODYNAMICS"

    # Ca 2: Nghi ngờ AKI (Creatinine tăng từ 90 lên 145 umol/L -> delta 61%)
    ec_aki = Encounter(
        encounter_id="enc-aki",
        patient_id="pat-aki",
        patient_name="Bệnh nhân AKI",
        age=60,
        vitals={"sbp": 120, "dbp": 75},
        lab_results={"creatinine": {"value": 145.0, "unit": "umol/L", "status": "final"}},
    )
    tl_aki = DerivedTimeline.build(ec_aki, previous_labs={"creatinine": {"value": 90.0}})
    assert tl_aki.renal_stability == "AKI_SUSPECTED"

    # Ca 3: AKI-on-CKD (Creatinine từ 180 lên 215 umol/L -> delta +35 umol/L >= 26.5 umol/L, dù delta_pct = +19.4% < 50%)
    ec_aki_ckd = Encounter(
        encounter_id="enc-aki-ckd",
        patient_id="pat-aki-ckd",
        patient_name="Bệnh nhân AKI-on-CKD",
        age=75,
        vitals={"sbp": 125, "dbp": 70},
        lab_results={"creatinine": {"value": 215.0, "unit": "umol/L", "status": "final"}},
    )
    tl_aki_ckd = DerivedTimeline.build(ec_aki_ckd, previous_labs={"creatinine": {"value": 180.0}})
    assert tl_aki_ckd.renal_stability == "AKI_SUSPECTED"

    # Ca 4: Thiểu niệu từ Sonde Foley (< 0.5 mL/kg/h)
    ec_oliguria = Encounter(
        encounter_id="enc-oliguria",
        patient_id="pat-oliguria",
        patient_name="Bệnh nhân Thiểu niệu",
        age=62,
        weight_kg=60.0,
        vitals={"sbp": 115, "dbp": 72},
        bedside_devices=[
            BedsideDevice(
                device_id="dev-foley-01",
                device_type="FOLEY_CATHETER",
                urine_output_ml_per_hr=20.0,  # 20 < 0.5 * 60 = 30 mL/h
            )
        ],
    )
    tl_oliguria = DerivedTimeline.build(ec_oliguria)
    assert tl_oliguria.renal_stability == "AKI_SUSPECTED"

    # Ca 5: Ổn định
    ec_stable = Encounter(
        encounter_id="enc-stable",
        patient_id="pat-stable",
        patient_name="Bệnh nhân Ổn định",
        age=45,
        vitals={"sbp": 118, "dbp": 78},
        lab_results={"creatinine": {"value": 85.0, "unit": "umol/L", "status": "final"}},
    )
    tl_stable = DerivedTimeline.build(ec_stable, previous_labs={"creatinine": {"value": 82.0}})
    assert tl_stable.renal_stability == "STABLE"


def test_active_pk_tails_and_pending_workups():
    """Kiểm tra trích xuất đuôi dược động học PK Tail và xét nghiệm đang chờ kết quả."""
    ec = Encounter(
        encounter_id="enc-tails",
        patient_id="pat-tail",
        patient_name="Bệnh nhân PK",
        age=68,
        pk_tail_watch={
            "atc_code": "B01AF01",
            "drug_name": "Rivaroxaban",
            "last_given_at": "2026-11-22T06:00:00Z",
            "effective_until": "2026-11-23T18:00:00Z",
            "bleeding_or_metabolic_risk": "BLEEDING_HIGH",
        },
        service_requests=[
            ServiceRequest(
                request_id="req-ct-01",
                encounter_id="enc-tails",
                service_code="RAD-CT-ABD",
                service_name="CT ổ bụng cản quang",
                modality="imaging",
                status="ORDERED",
            ),
            ServiceRequest(
                request_id="req-cxr-02",
                encounter_id="enc-tails",
                service_code="RAD-CXR",
                service_name="X-quang ngực thẳng",
                modality="imaging",
                status="REPORTED",
            ),
        ],
    )

    tl = DerivedTimeline.build(ec)
    assert len(tl.active_pk_tails) == 1
    assert tl.active_pk_tails[0].atc_code == "B01AF01"
    assert tl.active_pk_tails[0].bleeding_or_metabolic_risk == "BLEEDING_HIGH"

    assert "req-ct-01" in tl.pending_workup_ids
    assert "req-cxr-02" not in tl.pending_workup_ids  # Vì status là REPORTED

