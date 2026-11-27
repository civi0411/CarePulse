"""Unit & Integration Tests for Context Assembler & F7 Citation Auditor (CarePulse Architecture Section 6.2 - 6.4)."""

import pytest
from core.domain.encounter import Encounter, VitalSigns, LabValue
from core.clinical_domains.doctor.verified_context import (
    ContextAssembler,
    context_assembler,
    VerifiedClinicalContext,
    CitationValidationResult,
)


@pytest.fixture
def golden_cap_encounter() -> Encounter:
    """Golden patient: 68-year-old male with severe CAP, elevated Urea, history of Warfarin."""
    return Encounter(
        patient_id="PAT-GOLDEN-01",
        encounter_id="ENC-GOLDEN-01",
        patient_name="Nguyễn Văn A",
        age=68,
        gender="male",
        active_medications=["Warfarin 5mg daily", "Amlodipine 5mg daily"],
        vitals={
            "heart_rate": 105,
            "systolic_bp": 88,
            "diastolic_bp": 55,
            "respiratory_rate": 32,
            "spo2": 90,
            "temperature": 39.2,
        },
        lab_results={
            "urea": 8.5,
            "wbc": 16.8,
            "creatinine": 140.0,
            "egfr": 48.0,
        },
    )


def test_context_assembler_structure(golden_cap_encounter: Encounter):
    """Test that assemble() packages all 4 typed stores with valid fact_ids."""
    ctx = context_assembler.assemble(golden_cap_encounter, target_condition="J18.9")

    assert ctx.patient_id == "PAT-GOLDEN-01"
    assert ctx.encounter_id == "ENC-GOLDEN-01"
    assert ctx.patient_summary["renal_chronicity"] == "unknown"  # Section 6.5 invariant
    assert len(ctx.fact_catalog) > 0

    # Verify lab flags
    assert len(ctx.lab_flags) == 4
    for lf in ctx.lab_flags:
        assert lf.fact_id in ctx.fact_catalog
        assert lf.category == "LAB"

    # Verify disposition decision
    assert ctx.disposition_decision is not None
    assert ctx.disposition_decision["disposition"] in ("ICU_EMERGENCY", "INPATIENT_WARD")
    assert len(ctx.disposition_facts) > 0
    assert ctx.disposition_facts[0].fact_id in ctx.fact_catalog

    # Verify prerequisite initial orders
    orders = ctx.prerequisite_initial_orders
    assert orders is not None
    assert len(orders["workup_orders"]) > 0
    assert len(orders["treatment_orders"]) > 0
    assert len(orders["nursing_orders"]) > 0

    # Verify DDI Safety with Warfarin
    blocked = [c for c in ctx.blocked_options if "Warfarin" in str(c.get("applies_if"))]
    assert len(blocked) > 0
    assert any("C-DDI" in c.get("id") for c in blocked)

    # Coverage report
    assert "ddi" in ctx.coverage_report["checks_executed"]
    assert ctx.coverage_report["total_facts_assembled"] == len(ctx.fact_catalog)


def test_build_llm_prompt_fail_closed(golden_cap_encounter: Encounter):
    """Test that generated prompt strictly enforces fact_id referencing."""
    ctx = context_assembler.assemble(golden_cap_encounter, target_condition="J18.9")
    prompt = context_assembler.build_llm_prompt(ctx)

    assert "FACT CATALOG" in prompt
    assert "FAIL-CLOSED INVARIANT" in prompt
    assert "FACT-PAT-01" in prompt
    assert "FACT-DISP-" in prompt
    assert "FACT-ORD-" in prompt


def test_validate_llm_citations_success(golden_cap_encounter: Encounter):
    """Test F7 citation validator with 100% valid fact_ids."""
    ctx = context_assembler.assemble(golden_cap_encounter, target_condition="J18.9")
    catalog_keys = list(ctx.fact_catalog.keys())
    assert len(catalog_keys) >= 3

    sample_output = f"""
    Dựa trên dữ liệu lâm sàng:
    Bệnh nhân có sinh hiệu suy hô hấp nặng cần nhập khoa điều trị tích cực [{catalog_keys[0]}].
    Cần thực hiện cấy máu và X-quang phổi trước khi dùng kháng sinh [{catalog_keys[1]}].
    Theo dõi mạch, huyết áp và SpO2 liên tục [{catalog_keys[2]}].
    """

    res: CitationValidationResult = context_assembler.validate_llm_citations(sample_output, ctx)
    assert res.is_valid is True
    assert len(res.invalid_citations) == 0
    assert len(res.valid_citations) == 3
    assert "F7 Validation PASSED" in res.message


def test_validate_llm_citations_catches_hallucination(golden_cap_encounter: Encounter):
    """Test F7 citation validator catches hallucinated or non-existent fact_ids."""
    ctx = context_assembler.assemble(golden_cap_encounter, target_condition="J18.9")
    valid_key = list(ctx.fact_catalog.keys())[0]

    hallucinated_output = f"""
    Bệnh nhân ổn định [{valid_key}].
    Khuyến cáo dùng thuốc thần kỳ mới [FACT-DRUG-MAGIC-999].
    """

    res: CitationValidationResult = context_assembler.validate_llm_citations(hallucinated_output, ctx)
    assert res.is_valid is False
    assert "FACT-DRUG-MAGIC-999" in res.invalid_citations
    assert "F7 Validation FAILED" in res.message
