"""Kiểm thử Phase 4: Ma trận 12 Hệ cơ quan & 3 Tầng Phát sinh / Thực thể vs Chức năng."""
from core.clinical_domains.organ_intelligence import (
    CrossOrganConflictEngine,
    FunctionalOrganicRedFlagGate,
    MultimodalOrphanDetector,
    OrganSystemStateVector,
    YamlCascadeEngine,
)
from core.domain.paraclinical import ORGAN_SYSTEMS_12


def test_12_organ_vector_and_cross_organ_conflicts() -> None:
    vec = OrganSystemStateVector.evaluate(
        labs={"creatinine": 240.0, "k": 5.9, "lactate": 4.5, "nt_probnp": 2400.0, "lvef": 32.0},
        vitals={"sbp": 84, "spo2": 87},
        coded_findings=[{"code": "FIND_ENDO_FORREST_IA_IB", "organ_system": "GASTRO_HEPATIC", "severity": "critical", "label_vi": "Loét chảy máu Forrest Ia"}],
        active_medications=["Warfarin 2mg", "Spironolactone 25mg", "Enalapril 5mg"],
        icd10="I50.9",
        symptoms_text="khó thở, xuất huyết tiêu hóa, sưng phù",
        foley_ml_kg_h=0.35,
    )
    assert len(vec.organs) == 12
    assert set(vec.organs.keys()) == {o["id"] for o in ORGAN_SYSTEMS_12}
    assert vec.organs["CARDIOVASCULAR"].status == "CRITICAL"
    assert vec.organs["RENAL_ELECTROLYTE"].status == "CRITICAL"
    assert vec.organs["GASTRO_HEPATIC"].status == "CRITICAL"
    assert vec.organs["INFECTION_IMMUNE"].status == "CRITICAL"

    conflicts = CrossOrganConflictEngine.evaluate(vec)
    conflict_ids = {c.conflict_id for c in conflicts}
    assert "CROSS_SEPSIS_VS_HFREF" in conflict_ids
    assert "CROSS_AKI_VS_GDMT_HF" in conflict_ids
    assert "CROSS_GIBLEED_VS_ANTICOAG" in conflict_ids


def test_emergent_double_fault_unmasking_cascade_and_red_flags() -> None:
    emergent = MultimodalOrphanDetector.evaluate(
        active_medications=["Vancomycin", "Dapagliflozin", "Methylprednisolone"],
        labs={"creatinine": 220.0, "ph": 7.21, "hco3": 13.0, "glucose": 10.5},
        abnormal_lab_keys=["creatinine"],
        coded_findings=[{"code": "FIND_PATH_MALIGNANCY", "severity": "critical", "label_vi": "Adenocarcinoma đại tràng"}],
        icd10="K58.9",
    )
    rule_ids = {a.rule_id for a in emergent}
    assert "DF_VANCOMYCIN_NEPHROTOXICITY" in rule_ids
    assert "UNMASK_SGLT2I_EUGLYCEMIC_DKA" in rule_ids
    assert "UNMASK_STEROID_INFECTION" in rule_ids
    assert "ORPHAN_PATHOLOGY_MALIGNANCY" in rule_ids

    cascades = YamlCascadeEngine.detect(
        active_medications=["Amlodipine 5mg", "Ceftriaxone"],
        proposed_drugs=["Furosemide 40mg", "Loperamide 2mg"],
        symptoms_text="phù mắt cá, tiêu chảy sau kháng sinh",
    )
    cascade_ids = {c.rule_id for c in cascades}
    assert "CASCADE_CCB_DIURETIC" in cascade_ids
    assert "CASCADE_PPI_ABX_CDIFF" in cascade_ids

    gates = FunctionalOrganicRedFlagGate.evaluate(
        suspected_text="Rối loạn lo âu / cơn hoảng loạn (F41) ở bệnh nhân đau ngực",
        symptoms_text="đau ngực, khó thở, chóng mặt",
        labs={"glucose": 5.5},
        vitals={"hr": 110},
        performed_modalities=[],
    )
    gate_ids = {g.gate_id for g in gates}
    assert "GATE_PANIC_VS_CARDIOPULMONARY" in gate_ids
    assert "GATE_VERTIGO_VS_POSTERIOR_STROKE" in gate_ids
    panic_gate = next(g for g in gates if g.gate_id == "GATE_PANIC_VS_CARDIOPULMONARY")
    assert "troponin" in panic_gate.missing_tests
    assert "ecg" in panic_gate.missing_tests

