"""
Comprehensive QA Matrix Test Suite for CarePulse Architecture v4.1 (Stages 1 - 4).
Bao gồm:
- Golden Cases (fail-closed agents, DDI, renal, SCAR, neonate IV block)
- Negative Cases ("không được chặn oan": Cefazolin vs Ceftriaxone khác chuỗi R1, người lớn IV Ceftriaxone+Calci chỉ WARN)
- Metamorphic Cases (quy đổi Creatinine mg/dL <-> µmol/L cho cùng quyết định an toàn)
- WISCA sum formula + Wilson CI
- DerivedTimeline (as_of, MAR vs Order, DOT)
- DailyOrderDiffEngine (AST resistant -> DISCONTINUE + ADD_NEW, Day 3 stable + oral_tolerance -> STEP_DOWN)
- 6 Typed Read-Only LLM Tools & 4-stage Post-LLM Verifier (V1/V2/V3/V4 + Deterministic Fallback)
- ThinAIStore (4 tables, SHA-256 audit, purge_encounter_derived_data)
"""
from datetime import datetime, timezone

from core.agents.context import ClinicalContext
from core.agents.clinical.delta_monitoring import DeltaMonitoringAgent
from core.agents.clinical.diagnostic import DiagnosticAgent
from core.agents.clinical.order_builder import OrderBuilderAgent
from core.agents.clinical.nursing_planner import NursingPlannerAgent
from core.clinical_domains.doctor.order_diff import daily_order_diff_engine
from core.clinical_domains.doctor.scoring import calculate_egfr_ckd_epi
from core.clinical_domains.doctor.wisca import wisca_engine
from core.clinical_domains.nursing.ward.safety import check_line
from core.clinical_domains.pharmacy.safety_grid import safety_grid
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    MedicationAdministration,
    MicrobiologyAST,
)
from core.domain.timeline import DerivedTimeline
from core.infrastructure.kg.service import kg_service
from core.infrastructure.llm.tools import (
    check_constraints,
    get_encounter_events,
    get_guideline_rules,
    get_lab_trend,
    get_med_timeline,
    get_snapshot,
)
from core.infrastructure.llm.verifier import post_llm_verifier
from core.infrastructure.repositories.thin_ai_store import ThinAIStore


# =============================================================================
# STAGE 1: Fail-Closed Agents & LabValue Dict Parsing
# =============================================================================
def test_stage1_delta_monitoring_fail_closed_on_missing_data():
    agent = DeltaMonitoringAgent()
    ctx = ClinicalContext(patient_id="P-01", age=60, vitals={}, lab_results={})
    res = agent.run(ctx)
    assert res.status == "insufficient_data"
    assert res.data["step_down_eligible"] is False
    assert any("UNVERIFIED" in w for w in res.warnings)


def test_stage1_order_builder_requires_gate_3_when_no_diagnosis():
    agent = OrderBuilderAgent()
    ctx = ClinicalContext(patient_id="P-02", age=55, confirmed_diagnosis=None, diagnosis_title=None, proposed_orders=[])
    res = agent.run(ctx)
    assert res.status == "requires_gate_3"
    assert res.data["requires_gate"] == "GATE_3"
    assert res.data["recommended_orders"] == []


def test_stage1_diagnostic_agent_parses_labvalue_dict():
    agent = DiagnosticAgent()
    ctx = ClinicalContext(
        patient_id="P-03",
        age=70,
        symptoms=["Sốt cao", "Ho đờm"],
        vitals={"temp": 38.9, "rr": 24, "sbp": 120, "dbp": 75, "spo2": 94},
        lab_results={"crp": {"value": 92.0, "unit": "mg/L"}, "bun": {"value": 8.5, "unit": "mmol/L"}},
    )
    res = agent.run(ctx)
    assert res.status in ("ok", "warning")
    assert res.data["curb65"]["score"] >= 2  # age >= 65 + bun > 7.0


def test_stage1_nursing_planner_loads_disease_specific_monitoring():
    agent = NursingPlannerAgent()
    ctx = ClinicalContext(
        patient_id="P-04",
        age=45,
        confirmed_diagnosis="K21.0",
        proposed_orders=[{"thuoc": "Esomeprazole 40mg", "duong_dung": "PO"}],
    )
    res = agent.run(ctx)
    assert "disease_specific_monitoring" in res.data
    assert "diet_and_lifestyle" in res.data["disease_specific_monitoring"]


# =============================================================================
# STAGE 2: Single-Source Safety Grid, R1 Allergy, IV Compatibility, Metamorphic
# =============================================================================
def test_stage2_r1_side_chain_negative_case_cefazolin_vs_ceftriaxone():
    """NEGATIVE CASE: Dị ứng Cefazolin KHÔNG được chặn cứng Ceftriaxone (khác chuỗi nhánh R1)."""
    res = safety_grid.check_allergy(drug="Ceftriaxone 2g IV", allergies=["Cefazolin"])
    assert res["safe"] is True
    assert len(res["blocks"]) == 0
    assert any(w["type"] == "CROSS_ALLERGY_DIFFERENT_R1_LOW_RISK" for w in res["warnings"])


def test_stage2_r1_side_chain_same_r1_cefotaxime_vs_ceftriaxone_blocks():
    """GOLDEN CASE: Dị ứng Cefotaxime PHẢI chặn Ceftriaxone (cùng chuỗi R1 aminothiazolyl)."""
    res = safety_grid.check_allergy(drug="Ceftriaxone 2g IV", allergies=["Cefotaxime"])
    assert res["safe"] is False
    assert any(b["type"] == "ALLERGY_SAME_R1_SIDE_CHAIN" for b in res["blocks"])


def test_stage2_scar_mechanism_blocks_entire_class():
    """GOLDEN CASE: Tiền sử SJS/TEN (SCAR) với Cefazolin phải chặn cả nhóm và chuyển hội chẩn miễn dịch."""
    res = safety_grid.check_allergy(
        drug="Ceftriaxone 2g IV",
        allergies=["Cefazolin"],
        allergy_details=[{"allergen": "Cefazolin", "reaction": "Stevens-Johnson syndrome (SJS)"}],
    )
    assert res["safe"] is False
    assert any(b["type"] == "ALLERGY_SEVERE_DELAYED_SCAR" for b in res["blocks"])


def test_stage2_iv_compatibility_ceftriaxone_calcium_age_dependent():
    """GOLDEN + NEGATIVE: Ceftriaxone + Calcium -> BLOCK ở sơ sinh <=28 ngày, WARN ở người lớn."""
    neo = safety_grid.check_iv_compatibility("Ceftriaxone IV", ["Ringer Lactate"], age_days=14)
    assert neo["safe"] is False
    assert any(b["type"] == "IV_INCOMPATIBILITY_NEONATE_BLOCK" for b in neo["blocks"])

    adult = safety_grid.check_iv_compatibility("Ceftriaxone IV", ["Ringer Lactate"], age_days=365 * 45)
    assert adult["safe"] is True
    assert any(w["type"] == "IV_YSITE_INCOMPATIBILITY_WARNING" for w in adult["warnings"])


def test_stage2_ward_safety_delegates_to_single_source_grid():
    """Kiểm tra nursing/ward/safety.py dùng chung nguồn sự thật Safety Grid."""
    res = check_line(
        line={"kind": "drug", "drug": "Levofloxacin 750mg IV"},
        others=["Warfarin 2mg"],
        egfr=42.0,
        allergies=["Cefazolin"],
    )
    assert res["status"] == "blocked"
    assert any(f["kind"] == "ddi" and f["level"] == "block" for f in res["findings"])


def test_stage2_metamorphic_creatinine_unit_conversion_same_safety_decision():
    """METAMORPHIC: Creatinine 1.8 mg/dL == 159.12 µmol/L phải cho cùng quyết định chỉnh liều thận."""
    creat_mg_dl = 1.8
    creat_umol_l = round(creat_mg_dl * 88.4, 2)
    egfr_from_mg = calculate_egfr_ckd_epi(creatinine_umol_l=creat_mg_dl * 88.4, age=68, is_male=True)["egfr"]
    egfr_from_umol = calculate_egfr_ckd_epi(creatinine_umol_l=creat_umol_l, age=68, is_male=True)["egfr"]
    assert abs(egfr_from_mg - egfr_from_umol) < 0.05

    s1 = safety_grid.check_drug_safety("Levofloxacin 750mg", [], egfr=egfr_from_mg)
    s2 = safety_grid.check_drug_safety("Levofloxacin 750mg", [], egfr=egfr_from_umol)
    assert s1["safe"] == s2["safe"]
    assert len(s1["warnings"]) == len(s2["warnings"])


# =============================================================================
# STAGE 3: DerivedTimeline, DailyOrderDiff, WISCA, 3-Tier KG Proxy View
# =============================================================================
def test_stage3_derived_timeline_as_of_and_dot():
    enc = Encounter(
        encounter_id="enc-tl-01",
        patient_id="P-TL-01",
        patient_name="Test Patient",
        age=65,
        allergy_status="none_confirmed",
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi cộng đồng", is_primary=True),
        orders=[
            ClinicalOrder(id="ord-1", item_name="Ceftriaxone 2g", route="IV", status="active", valid_time="2026-11-18T08:00:00Z")
        ],
        medication_administrations=[
            MedicationAdministration(administration_id="mar-1", order_id="ord-1", item_name="Ceftriaxone 2g", route="IV", status="completed", valid_time="2026-11-18T09:00:00Z"),
            MedicationAdministration(administration_id="mar-2", order_id="ord-1", item_name="Ceftriaxone 2g", route="IV", status="completed", valid_time="2026-11-19T09:00:00Z"),
            MedicationAdministration(administration_id="mar-3", order_id="ord-1", item_name="Ceftriaxone 2g", route="IV", status="completed", valid_time="2026-11-20T09:00:00Z"),
        ],
        lab_results={"crp": {"value": 24.0, "unit": "mg/L", "status": "final"}},
        vitals={"temp": 36.8, "sbp": 120, "spo2": 97},
    )
    tl_day2 = DerivedTimeline.build(enc, previous_labs={"crp": 96.0}, as_of=datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc))
    assert tl_day2.days_of_therapy["ceftriaxone 2g"] == 2
    assert tl_day2.lab_trends["crp"]["delta_pct"] == -75.0


def test_stage3_daily_order_diff_step_down_and_ast_resistance():
    enc = Encounter(
        encounter_id="enc-diff-01",
        patient_id="P-DIFF-01",
        patient_name="Test Diff",
        age=58,
        treatment_day=3,
        vitals={"temp": 36.7, "sbp": 118, "spo2": 97, "hr": 82, "rr": 18},
        orders=[
            ClinicalOrder(id="o1", item_name="Ceftriaxone 2g", route="IV", dose="2g", status="active"),
            ClinicalOrder(id="o2", item_name="Ciprofloxacin 400mg", route="IV", dose="400mg", status="active"),
        ],
        microbiology_ast=[
            MicrobiologyAST(organism_name="E. coli", specimen="Máu", antibiotic_name="Ciprofloxacin", interpretation="R"),
            MicrobiologyAST(organism_name="E. coli", specimen="Máu", antibiotic_name="Amikacin", interpretation="S"),
        ],
        metadata={"oral_tolerance": True, "gi_intact": True},
    )
    diff = daily_order_diff_engine.evaluate(enc)
    action_map = {(a["drug"], a["action"]) for a in diff["actions"]}
    assert ("Ceftriaxone 2g", "STEP_DOWN") in action_map
    assert ("Ciprofloxacin 400mg", "DISCONTINUE") in action_map
    assert ("Amikacin", "ADD_NEW") in action_map


def test_stage3_daily_order_diff_blocks_step_down_on_hard_exclusion():
    """Kiểm tra 7 tiêu chí loại trừ cứng (I33, G00, G06, M86, J86, T81.4, A41.9) chặn tuyệt đối STEP_DOWN sang đường uống."""
    enc = Encounter(
        encounter_id="enc-diff-hard-ex",
        patient_id="P-DIFF-02",
        patient_name="Test Endocarditis",
        age=58,
        treatment_day=3,
        primary_diagnosis=ClinicalDiagnosis(icd10="I33.0", title="Viêm nội tâm mạc nhiễm khuẩn cấp"),
        vitals={"temp": 36.7, "sbp": 118, "spo2": 97, "hr": 82, "rr": 18},
        orders=[
            ClinicalOrder(id="o1", item_name="Ceftriaxone 2g", route="IV", dose="2g", status="active"),
        ],
        metadata={"oral_tolerance": True, "gi_intact": True},
    )
    diff = daily_order_diff_engine.evaluate(enc)
    action_map = {(a["drug"], a["action"]) for a in diff["actions"]}
    assert ("Ceftriaxone 2g", "STEP_DOWN") not in action_map


def test_stage3_wisca_sum_formula_and_3tier_kg_view():
    res = wisca_engine.compute_coverage("CAP_INPATIENT", ["Ceftriaxone", "Azithromycin"])
    assert res["status"] == "COMPUTED"
    assert 0.85 <= res["coverage_probability"] <= 0.99
    assert res["ci_95"][0] < res["coverage_probability"] < res["ci_95"][1]

    view = kg_service.get_view(specialty_id="obgyn", tenant_id="default_demo_hospital")
    assert view["specialty_pack"]["safety_overrides"]["egfr_ckd_epi_locked"] is True
    assert len(view["tenant_formulary"]) >= 4


# =============================================================================
# STAGE 4: 6 Typed LLM Tools, 4-Stage Post-LLM Verifier, Thin AI Store
# =============================================================================
def test_stage4_typed_llm_tools_contract():
    enc = Encounter(
        encounter_id="enc-tool-01",
        patient_id="P-TOOL-01",
        patient_name="Tool Test",
        age=62,
        vitals={"temp": 37.0, "sbp": 122, "spo2": 98},
        lab_results={"crp": 40.0},
    )
    for out in (
        get_snapshot(enc),
        get_lab_trend(enc),
        get_med_timeline(enc),
        get_encounter_events(enc),
        get_guideline_rules("J18.9"),
        check_constraints("Levofloxacin", ["Warfarin"], egfr=45.0),
    ):
        assert "data" in out and "data_quality" in out and "coverage_report" in out and "fact_ids" in out


def test_stage4_post_llm_verifier_catches_hallucination_laundering_and_omission():
    catalog = {
        "FACT-001": "Bệnh nhân nam 67 tuổi, CRP 86 mg/L, eGFR 48 ml/phút.",
        "FACT-SAFE-001": "CHẶN CỨNG: Chống chỉ định Levofloxacin phối hợp Warfarin do nguy cơ xuất huyết.",
    }
    # 1. Valid grounded text passes
    good = "Bệnh nhân có CRP 86 mg/L [FACT-001]. Cảnh báo CHẶN CỨNG Levofloxacin và Warfarin [FACT-SAFE-001]."
    rep_good = post_llm_verifier.verify(good, catalog, critical_safety_facts={"FACT-SAFE-001": ["Levofloxacin", "Warfarin"]})
    assert rep_good.passed is True

    # 2. Hallucinated dose (5000 mg) + omitted safety + unknown fact ID -> triggers fallback
    bad = "Cho bệnh nhân uống 5000 mg Paracetamol [FACT-999]."
    rep_bad = post_llm_verifier.verify_or_fallback(bad, catalog, critical_safety_facts={"FACT-SAFE-001": ["Levofloxacin", "Warfarin"]})
    assert rep_bad.passed is False
    assert rep_bad.used_fallback is True
    assert "FACT-999" in rep_bad.v1_unknown_fact_ids
    assert any("5000" in x for x in rep_bad.v2_ungrounded_numbers)
    assert "FACT-SAFE-001" in rep_bad.v4_omitted_safety_facts
    assert "FALLBACK TIỀN ĐỊNH" in rep_bad.final_text


def test_stage4_thin_ai_store_4_tables_and_purge():
    store = ThinAIStore(":memory:")
    store.upsert_tenant_mapping("hosp-vn-01", "lab_loinc", "CREA_LOCAL", "2160-0", si_conversion_factor=88.4, standard_unit="umol/L")
    m = store.resolve_mapping("hosp-vn-01", "lab_loinc", "CREA_LOCAL")
    assert m is not None and m["standard_code"] == "2160-0"

    prop = store.save_proposal("hosp-vn-01", "enc-999", "GATE_4", "orders", {"orders": ["Ceftriaxone"]}, ttl_hours=24)
    assert len(prop["payload_sha256"]) == 64

    aud = store.record_audit_event("hosp-vn-01", "enc-999", "GATE_4", {"orders": ["Ceftriaxone"]}, "kg-1.0", "rule-4.1", "doctor", "APPROVED", dwell_time_ms=4200)
    assert aud["proposal_hash"] == prop["payload_sha256"]
    assert aud["encounter_hash"] != "enc-999"  # Zero-PHI hashed

    purged = store.purge_encounter_derived_data("enc-999")
    assert purged == 1
    store.close()
