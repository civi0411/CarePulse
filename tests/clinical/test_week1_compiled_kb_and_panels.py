"""Unit tests for Week 1-2 Track A & Track B: 255/255 QĐ 5948, Intervention Decay, and 4 Panel Interpreters."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core.agents.turn.interpreters import default_panel_registry
from core.agents.turn.models import CLSEvent
from core.agents.turn_engine import ClinicalTurnEngine
from core.domain.encounter import Encounter, MedicationAdministration
from core.domain.timeline import DerivedTimeline
from core.infrastructure.kg.drug_normalizer import DrugNormalizer


def test_compiled_kb_covers_all_255_qd5948_drugs():
    """Nhánh A: DrugNormalizer phải map 255/255 (100%) thuốc trong QĐ 5948 sau khi nạp compiled_kb."""
    qd_path = Path("data/pharmacist/lookup/qd5948_ccd.json")
    compiled_path = Path("data/compiled_kb/qd5948_drug_map.json")
    assert compiled_path.exists()

    pairs = json.loads(qd_path.read_text(encoding="utf-8")).get("pairs", [])
    all_names = sorted({p["a"].strip().lower() for p in pairs} | {p["b"].strip().lower() for p in pairs})
    assert len(all_names) == 255

    unmapped = [n for n in all_names if not DrugNormalizer.normalize(n)["is_mapped"]]
    assert unmapped == [], f"Unmapped QĐ 5948 drugs remain: {unmapped}"


def test_intervention_aware_lab_decay_marks_stale_by_mar():
    """Nhánh B: K+ lấy lúc T-90p bị đánh dấu STALE_BY_INTERVENTION sau khi tiêm Insulin lúc T-45p."""
    now = datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc)
    t_lab = (now - timedelta(minutes=90)).isoformat()
    t_mar = (now - timedelta(minutes=45)).isoformat()

    enc = Encounter(
        encounter_id="ENC-DECAY-01",
        patient_id="PAT-01",
        patient_name="Ẩn danh",
        age=60,
        gender="male",
        lab_results={"2823-3": {"value": 5.9, "unit": "mmol/L", "status": "final", "valid_time": t_lab}},
        medication_administrations=[
            MedicationAdministration(
                administration_id="mar-1",
                order_id="ord-1",
                item_name="Insulin Regular 10 UI",
                status="completed",
                valid_time=t_mar,
            )
        ],
    )
    tl = DerivedTimeline.build(enc, as_of=now)
    freshness = tl.lab_trends["2823-3"]["freshness"]
    assert freshness["status"] == "STALE_BY_INTERVENTION"
    assert freshness["weight"] < 0.35
    assert "Insulin Regular 10 UI" in freshness["invalidated_by_mar"]


def test_four_panel_interpreters_and_turn_engine_integration():
    """Nhánh B: Kiểm chứng đủ 4 IPanelInterpreter đại diện và gắn vào ClinicalTurnEngine."""
    labs = {
        "na": 138.0, "cl": 100.0, "hco3": 14.0, "ph": 7.22, "lactate": 3.5, "glucose": 10.5,
        "plt": 40.0, "d_dimer": 4.5, "inr": 1.8, "fibrinogen": 0.8,
        "ascites_pmn": 320.0, "albumin": 28.0, "ascites_albumin": 12.0,
    }
    res = default_panel_registry.evaluate_applicable(
        labs=labs,
        patient_context={"active_medications": ["Dapagliflozin 10mg"]},
    )
    by_id = {p.panel_id: p for p in res}
    assert "HIGH_ANION_GAP_METABOLIC_ACIDOSIS" in by_id["PANEL_METABOLIC_RENAL_ABG"].detected_syndromes
    assert "OVERT_DIC_SUSPECTED" in by_id["PANEL_HEMATOLOGY_COAG"].detected_syndromes
    assert "EUGLYCEMIC_DKA_SGLT2I" in by_id["PANEL_ENDOCRINE_METABOLIC"].detected_syndromes
    assert "SBP_DIAGNOSED" in by_id["PANEL_URINALYSIS_FLUID"].detected_syndromes
    assert "PORTAL_HYPERTENSION_SAAG" in by_id["PANEL_URINALYSIS_FLUID"].detected_syndromes

    enc = Encounter(
        encounter_id="ENC-PANEL-01",
        patient_id="PAT-02",
        patient_name="Ẩn danh",
        age=55,
        gender="male",
        lab_results=labs,
        active_medications=["Dapagliflozin 10mg"],
    )
    evt = CLSEvent(
        event_id="evt-1",
        encounter_id="ENC-PANEL-01",
        modality="blood_lab",
        code="ph",
        name="pH máu động mạch",
        value=7.22,
    )
    turn_res = ClinicalTurnEngine().process_cls_event(enc, evt)
    assert len(turn_res.paraclinical_bundle.get("panel_interpretations", [])) >= 3


def test_extended_6_panels_and_orphan_detector_with_double_fault_guard(tmp_path: Path):
    """Kiểm chứng đủ 10/10 Panel Interpreters, OrphanAnomalyDetector + DoubleFaultGuard, Unmasking & IdempotencyStore."""
    from core.agents.council import OrphanAnomalyDetector
    from core.domain.encounter import ClinicalDiagnosis
    from core.infrastructure.repositories.idempotency_store import IdempotencyStore

    # 1. 6 Panel mở rộng (đủ 10/10)
    ext_labs = {
        "alt": 450.0, "alp": 110.0, "nh3": 95.0,
        "troponin": 80.0, "troponin_prev": 30.0,
        "ferritin": 2500.0, "cre_positive": 1.0,
        "qtc_ms": 515.0, "malignancy_positive": 1.0,
    }
    ext_res = {p.panel_id: p for p in default_panel_registry.evaluate_applicable(ext_labs)}
    assert "HEPATOCELLULAR_INJURY" in ext_res["PANEL_HEPATIC_BILIARY"].detected_syndromes
    assert "ACUTE_MYOCARDIAL_INJURY_DYNAMIC" in ext_res["PANEL_CARDIAC_SEPSIS"].detected_syndromes
    assert "POSSIBLE_HLH_MAS" in ext_res["PANEL_IMMUNOLOGY_TUMOR"].detected_syndromes
    assert "CRE_MDRO_DETECTED" in ext_res["PANEL_MICROBIOLOGY_WISCA"].detected_syndromes
    assert "PROLONGED_QTC_TORSADES_RISK" in ext_res["PANEL_IMAGING_FUNCTIONAL"].detected_syndromes
    assert "HISTOPATHOLOGY_MALIGNANCY" in ext_res["PANEL_PATHOLOGY_CYTOLOGY"].detected_syndromes

    # 2. Double-Fault Guard: Corticoid + WBC tăng nhưng THIẾU PCT -> không được gạch khỏi orphan_anomalies
    enc_no_pct = Encounter(
        encounter_id="ENC-ORPH-1",
        patient_id="PAT-1",
        patient_name="Ẩn danh",
        age=65,
        gender="male",
        primary_diagnosis=ClinicalDiagnosis(icd10="J45.9", title="Hen phế quản", is_primary=True),
        active_medications=["Methylprednisolone", "Bisoprolol"],
        vitals={"sbp": 88, "hr": 72},
        lab_results={"wbc": 16.0, "lactate": 2.8, "troponin": 90.0},
    )
    det = OrphanAnomalyDetector()
    out_no_pct = det.classify(enc_no_pct, ["wbc", "troponin"])
    assert "wbc" in out_no_pct.orphan_anomalies
    assert "troponin" in out_no_pct.orphan_anomalies
    assert len(out_no_pct.unmasking_alerts) >= 1  # Beta-blocker che nhịp nhanh sốc

    # Có PCT = 0.1 ng/mL (chốt trực giao đạt) -> WBC được giải thích an toàn bởi Methylprednisolone
    enc_with_pct = enc_no_pct.model_copy(update={"lab_results": {"wbc": 16.0, "pct": 0.1, "troponin": 90.0}})
    out_with_pct = det.classify(enc_with_pct, ["wbc", "troponin"])
    assert "wbc" not in out_with_pct.orphan_anomalies
    assert "troponin" in out_with_pct.orphan_anomalies

    # 3. IdempotencyStore SQLite
    idem = IdempotencyStore(db_path=tmp_path / "idem.db")
    idem.set("k-1", {"ok": True})
    assert idem.get("k-1") == {"ok": True}


def test_clinical_panel_hardening_ddimer_west_haven_ada_sf_and_working_summary():
    """Kiểm chứng vá lỗi D-dimer FEU, AASLD West Haven vs NH3, ADA 2024, SpO2/FiO2 và nén Working Layer."""
    from core.domain.paraclinical import ParaclinicalContextPacket

    # 1. D-dimer 250 ng/mL FEU (bình thường < 500) KHÔNG được cộng oan +2 điểm DIC
    coag = {
        p.panel_id: p
        for p in default_panel_registry.evaluate_applicable(
            {"d_dimer": 250.0, "plt": 220.0},
            patient_context={"ddimer_unit": "ng/mL", "ddimer_type": "feu", "age": 70, "wells_score": 1.5},
        )
    }["PANEL_HEMATOLOGY_COAG"]
    assert coag.calculations["isth_dic_partial_score"] == 0
    assert coag.calculations["ddimer_age_adjusted_cutoff_ug_l"] == 700.0

    # 2. Hepatic: NH3 >= 80 không tự gán CRITICAL nếu chưa có West Haven >= 2; West Haven = 2 -> CRITICAL
    hep_nh3_only = {
        p.panel_id: p for p in default_panel_registry.evaluate_applicable({"nh3": 95.0})
    }["PANEL_HEPATIC_BILIARY"]
    assert hep_nh3_only.severity == "WARNING"
    assert "HYPERAMMONEMIA_NOTE" in hep_nh3_only.detected_syndromes

    hep_wh2 = {
        p.panel_id: p
        for p in default_panel_registry.evaluate_applicable({"nh3": 95.0}, patient_context={"west_haven_grade": 2})
    }["PANEL_HEPATIC_BILIARY"]
    assert hep_wh2.severity == "CRITICAL"
    assert "HEPATIC_ENCEPHALOPATHY_WH_2" in hep_wh2.detected_syndromes

    # 3. ADA 2024 & SpO2/FiO2
    endo_abg = {
        p.panel_id: p
        for p in default_panel_registry.evaluate_applicable(
            {"hba1c": 11.2, "glucose": 17.5, "ph": 7.38, "spo2": 88.0, "fio2": 0.4}
        )
    }
    assert "ADA_2024_INSULIN_INDICATION" in endo_abg["PANEL_ENDOCRINE_METABOLIC"].detected_syndromes
    assert endo_abg["PANEL_METABOLIC_RENAL_ABG"].calculations["spo2_fio2_ratio"] == 220.0
    assert "SEVERE_HYPOXEMIA_SF_RATIO" in endo_abg["PANEL_METABOLIC_RENAL_ABG"].detected_syndromes

    # 4. DerivedTimeline.build_working_summary() & ParaclinicalContextPacket
    enc = Encounter(
        encounter_id="ENC-WORK-01",
        patient_id="PAT-W1",
        patient_name="Ẩn danh",
        age=65,
        gender="male",
        lab_results={"creatinine": 85.0, "k": 6.2},
    )
    tl = DerivedTimeline.build(enc)
    ws = tl.build_working_summary()
    assert ws["encounter_id"] == "ENC-WORK-01"
    assert "omitted_stable_labs_count" in ws
    pkt = ParaclinicalContextPacket(quality_status="GOOD")
    assert pkt.quality_status == "GOOD"


def test_multimodal_6_plugins_and_tier_c_vs_tier_a_discordance() -> None:
    from core.agents.turn.interpreters import default_multimodal_dispatcher
    from core.domain.paraclinical import ParaclinicalInputBundle

    assert len(default_multimodal_dispatcher.plugins) == 6

    bundle = ParaclinicalInputBundle(
        labs={"creatinine": 210.0, "k": 5.9, "lactate": 4.2},
        imaging_reports=[
            {"modality": "ct", "finding_code": "FIND_PNEUMOPERITONEUM", "data_json": {"lvef": 35}},
            {"modality": "ultrasound", "finding_code": "FIND_DVT_PROXIMAL"},
        ],
        functional_endoscopy_reports=[
            {"modality": "endoscopy", "finding_code": "FIND_ENDO_FORREST_IA_IB"},
            {"modality": "ecg", "finding_code": "FIND_ECG_ST_ELEVATION_STEMI", "data_json": {"qtc_ms": 525}},
        ],
        microbiology_ast=[
            {"organism": "Klebsiella pneumoniae", "specimen": "Cấy máu", "resistant": ["ceftriaxone", "levofloxacin"], "sensitive": ["meropenem"], "esbl": True}
        ],
        pathology_reports=[
            {"modality": "pathology", "finding_code": "FIND_PATH_MALIGNANCY", "impression": "Adenocarcinoma dạ dày"}
        ],
        bedside_streams={"foley_ml_kg_h": 0.3, "cam_icu_positive": True, "spo2": 88, "fio2": 0.4},
        vitals={"hr": 122, "sbp": 90},
        active_medications=["warfarin", "levofloxacin"],
        icd10="J18.9",
        age=72,
    )
    out = default_multimodal_dispatcher.evaluate(bundle)
    codes = {f["code"] for f in out.coded_findings}
    assert "FIND_PNEUMOPERITONEUM" in codes
    assert "FIND_DVT_PROXIMAL" in codes
    assert "FIND_ENDO_FORREST_IA_IB" in codes
    assert "FIND_ECG_ST_ELEVATION_STEMI" in codes
    assert "FIND_MICRO_MDR_POSITIVE" in codes
    assert "FIND_PATH_MALIGNANCY" in codes
    assert "FIND_BEDSIDE_OLIGURIA" in codes
    assert "FIND_BEDSIDE_SHOCK_INDEX_HIGH" in codes
    assert "FIND_BEDSIDE_DELIRIUM_CAM_POS" in codes
    # Phải phát hiện mâu thuẫn Tier C vs Tier A (thủng tạng rỗng/STEMI không có trong ICD-10, xuất huyết tiêu hóa vẫn dùng warfarin, KSNĐ kháng levofloxacin đang dùng)
    disc_blob = " | ".join(out.discordance_with_tier_a)
    assert "FIND_PNEUMOPERITONEUM" in disc_blob
    assert "STEMI" in disc_blob
    assert "FIND_ENDO_FORREST_IA_IB" in disc_blob
    assert "AST" in disc_blob
    assert len(out.recommended_followup_cls) >= 3

    # Kiểm tra chất lượng mẫu bất hợp lý (hemolyzed K=18.0) -> SUBOPTIMAL
    bad_sample = default_multimodal_dispatcher.evaluate(ParaclinicalInputBundle(labs={"k": 18.0}))
    assert bad_sample.quality_status == "SUBOPTIMAL"



