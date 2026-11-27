"""Phase 3 Tests: Structured Cross-Specialty MDT, Hierarchical Mondrian Conformal (n<30 pooling) & Verifier V7 Context-Bind."""
from __future__ import annotations

from core.agents.council import (
    CrossSpecialtyOrchestrator,
    HierarchicalMondrianConformalGate,
)
from core.domain.encounter import ClinicalDiagnosis, Encounter
from core.infrastructure.llm.verifier import MultiStagePostLLMVerifier


def test_cross_specialty_orchestrator_structured_no_free_form_debate():
    orch = CrossSpecialtyOrchestrator()
    enc = Encounter(
        encounter_id="enc-mdt-01",
        patient_id="pt-mdt-01",
        patient_name="BN Đa Chuyên Khoa",
        age=74,
        comorbidities=["I50.9", "E11.9", "N18.3"],
        vitals={"sbp": 88, "hr": 115, "spo2": 89},
        lab_results={"2160-0": 185.0, "33914-3": 32.0, "1988-5": 95.0},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi nặng", is_primary=True),
    )
    res = orch.evaluate(enc, orphan_anomalies=["1975-2"])
    assert res.mdt_triggered is True
    assert res.free_form_debate_used is False
    assert res.conflict_entropy >= 0.45
    assert len(res.trade_offs) >= 1
    assert res.claim_plan is not None


def test_hierarchical_mondrian_conformal_pooling_when_n_lt_30():
    gate = HierarchicalMondrianConformalGate(alpha=0.10)
    records = []
    # Nhóm cụ thể RESPIRATORY|ELDERLY|SEVERE chỉ có 8 ca (< 30) -> phải tự động gộp lên tầng cha (RESPIRATORY: 35 ca)
    for i in range(8):
        records.append({"syndrome_cluster": "RESPIRATORY", "age_group": "ELDERLY", "severity_tier": "SEVERE", "true_prob": 0.85})
    for i in range(27):
        records.append({"syndrome_cluster": "RESPIRATORY", "age_group": "ADULT", "severity_tier": "MODERATE", "true_prob": 0.72})

    gate.fit_calibration(records)
    dec = gate.evaluate(
        {"J18.9": 0.80, "J44.1": 0.75},
        syndrome_cluster="RESPIRATORY",
        age_group="ELDERLY",
        severity_tier="SEVERE",
    )
    assert dec.pooled_to_parent is True
    assert dec.stratum_used == "RESPIRATORY"
    assert dec.calibration_n == 35
    assert dec.abstain_diagnosis is True  # cả 2 nhãn lọt prediction_set -> cần hội chẩn thêm
    assert dec.lane1_safety_untouched is True


def test_verifier_v7_atomic_claim_context_bind_blocks_cross_entity_attribution():
    verifier = MultiStagePostLLMVerifier()
    catalog = {
        "FACT-K": "Kali máu hiện tại 5.9 mmol/L",
        "FACT-CR": "Creatinine máu hiện tại 140 mg/L",
    }
    bad_text = "Creatinine máu của người bệnh là 5.9 mmol/L [FACT-K]."
    rep = verifier.verify(bad_text, catalog)
    assert rep.passed is False
    assert len(rep.v7_context_bind_violations) >= 1

    good_text = "Kali máu của người bệnh là 5.9 mmol/L [FACT-K]."
    rep_ok = verifier.verify(good_text, catalog)
    assert rep_ok.passed is True

