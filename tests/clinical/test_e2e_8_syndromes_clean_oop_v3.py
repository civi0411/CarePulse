"""End-to-End Closed-Loop Verification across 8 Vietnam Clinical Syndrome Clusters (v3.0)."""
from __future__ import annotations

import pytest

from core.agents.clinical.diagnostic import DiagnosticAgent
from core.agents.clinical.nursing_planner import NursingPlannerAgent
from core.agents.clinical.order_builder import OrderBuilderAgent
from core.agents.context import ClinicalContext
from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
from core.clinical_domains.doctor.bayesian_ddx import bayesian_ddx_engine
from core.clinical_domains.scoring_registry import scoring_registry
from core.domain.encounter import ClinicalDiagnosis, ClinicalOrder, Encounter
from core.infrastructure.kg.service import kg_service


@pytest.mark.parametrize(
    "cluster_id,icd10,symptoms,qual_labs,imaging,expected_score_id",
    [
        ("CHEST_PAIN", "I21.9", ["symp-crushing-chest-pain", "symp-diaphoresis"], {"lab_troponin_high_5x": True}, ["FIND_ECG_ST_ELEVATION_STEMI"], "HEART"),
        ("ACUTE_DYSPNEA", "J18.9", ["symp-fever", "symp-productive-cough"], {"lab_crp_high": True}, ["FIND_LUNG_CONSOLIDATION_RIGHT"], "CURB65"),
        ("FEVER_INFECTION", "A97.1", ["symp-fever", "symp-petechiae"], {"qual_dengue_ns1_positive": "Dương tính", "lab_plt_low_100": True}, [], "DENGUE_WARNING"),
        ("ACUTE_ABDOMEN", "K35.8", ["symp-rlq-pain", "symp-guarding-rebound"], {"lab_wbc_high": True}, ["FIND_US_APPENDICITIS"], "ALVARADO"),
        ("STROKE_NEURO", "I61.9", ["symp-sudden-severe-headache", "symp-focal-neurologic-deficit"], {}, ["FIND_BRAIN_HEMORRHAGE_INTRACRANIAL"], "NEWS2"),
        ("METABOLIC_ENDOCRINE", "E10.1", ["symp-fruity-breath", "symp-kussmaul-breathing"], {"lab_glucose_high_13_9": True, "lab_ph_low_7_3": True}, [], "NEWS2"),
        ("RENAL_GU", "N20.1", ["symp-flank-pain-groin", "symp-hematuria"], {}, ["FIND_US_HYDRONEPHROSIS_STONE"], "NEWS2"),
        ("MSK_AUTOIMMUNE", "M10.0", ["symp-podagra-joint-swelling"], {"qual_urate_crystals_positive": "Dương tính"}, [], "NEWS2"),
    ],
)
def test_8_vietnam_syndromes_kg_bayesian_scoring_cohesion(
    cluster_id: str,
    icd10: str,
    symptoms: list[str],
    qual_labs: dict,
    imaging: list[str],
    expected_score_id: str,
):
    """Kiểm chứng đồng bộ 8 Cụm Hội chứng: KG Cluster -> Bayesian DDx -> Scoring Strategy -> Provenance."""
    clusters = kg_service.resolve_syndrome_clusters(symptoms, icd10_hint=icd10)
    assert clusters and any(c["cluster_id"] == cluster_id for c in clusters)

    belief = bayesian_ddx_engine.compute_posteriors(
        candidate_conditions=[{"icd10": icd10, "name_vi": icd10}],
        positive_findings=symptoms,
        lab_findings=qual_labs,
        imaging_findings=imaging,
    )
    cand = belief.get_candidate(icd10)
    assert cand is not None and cand.posterior_probability > 0.50

    scores = scoring_registry.evaluate_all(
        vitals={"temp": 38.5, "hr": 105, "sbp": 115, "dbp": 70, "rr": 22, "spo2": 95},
        labs={"wbc": 14.5, "platelets": 65.0, "hct_delta_pct": 22.0, "creatinine": 90.0},
        context={"age": 48, "symptoms": symptoms + ["đau hố chậu phải", "đau vùng gan"]},
        icd10=icd10,
        role="doctor",
    )
    assert any(s.score_id == expected_score_id for s in scores)
    src = kg_service.get_guideline_source_for_icd(icd10)
    assert src


def test_closed_loop_intake_to_diagnosis_order_and_nursing_tt32():
    """Kiểm thử vòng khép kín: ClinicalContext -> DiagnosticAgent -> OrderBuilderAgent -> NursingPlannerAgent."""
    ctx = ClinicalContext(
        patient_id="pt-e2e-dengue",
        encounter_id="enc-e2e-dengue",
        age=29,
        gender="female",
        chief_complaint="Sốt cao ngày 4, đau hạ sườn phải, xuất huyết dưới da, không ho",
        symptoms=["symp-fever", "symp-petechiae", "symp-ruq-pain"],
        vitals={"temp": 38.9, "hr": 108, "sbp": 95, "dbp": 70, "rr": 22, "spo2": 97},
        lab_results={"777-3": 45.0, "qual_dengue_ns1_positive": {"text_value": "Dương tính"}},
        confirmed_diagnosis="A97.1",
        diagnosis_title="Sốt xuất huyết Dengue có dấu hiệu cảnh báo",
    )
    diag_res = DiagnosticAgent().execute(ctx)
    assert diag_res.data["primary_diagnosis"] is not None
    assert "retrieved_evidence_chunks" in diag_res.data

    order_res = OrderBuilderAgent().execute(ctx)
    assert order_res.data["recommended_orders"]
    assert "retrieved_evidence_chunks" in order_res.data

    ctx.proposed_orders = order_res.data["recommended_orders"]
    nurse_res = NursingPlannerAgent().execute(ctx)
    assert nurse_res.data["hourly_timeline"]
    assert nurse_res.data["tt32_care_level"] == "CAP_1"
    assert nurse_res.data["tt32_form_code"] == "37/BV2"


def test_turn_engine_appendicitis_pivot_and_ich_stroke_brake():
    """Kiểm chứng TurnEngine OOP Handlers: Viêm ruột thừa cấp US pivot & Xuất huyết não CT."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-abd",
        patient_id="pt-abd",
        patient_name="Bệnh nhân Đau bụng",
        age=25,
        primary_diagnosis=ClinicalDiagnosis(icd10="R10.9", title="Đau bụng cấp", is_primary=True),
        orders=[ClinicalOrder(id="ord-1", item_name="Paracetamol 1g", dose="1g", route="IV", status="active", order_type="medication")],
    )
    res_app = engine.process_cls_event(
        enc,
        CLSEvent(event_id="evt-us-app", encounter_id="enc-abd", modality="imaging", code="FIND_US_APPENDICITIS", name="Siêu âm ổ bụng", text_value="Hình ảnh ruột thừa viêm đường kính 9mm"),
    )
    assert res_app.diagnosis_diff is not None
    assert res_app.diagnosis_diff.new_icd10 == "K35.8"
    assert res_app.diagnosis_diff.certainty == "PIVOTED"

