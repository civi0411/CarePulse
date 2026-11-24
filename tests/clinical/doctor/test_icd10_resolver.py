"""
Unit tests for ICD10HierarchyResolver (WHO 74,260 Codes 3-Tier Resolution).
"""
import pytest
from core.clinical_domains.doctor.icd10_resolver import (
    ICD10HierarchyResolver,
    get_icd10_resolver,
)
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder


@pytest.fixture
def resolver():
    return get_icd10_resolver()


def test_tier_a_exact_match(resolver):
    """Tier A: Mã có Disease Card chuẩn trong kho tri thức."""
    res = resolver.resolve("J18.9")
    assert res.match_tier == "TIER_A_EXACT"
    assert res.matched_code == "J18.9"
    assert "Viêm phổi" in res.condition_name_vi
    assert res.disclaimer is None
    assert res.require_specialist_consult is False
    assert res.disease_card.get("condition_icd10") == "J18.9"


def test_tier_b_inherited_match(resolver):
    """Tier B: Mã con cùng nhóm bệnh 3 ký tự kế thừa phác đồ từ thẻ bệnh cha."""
    # J18.0 (Bronchopneumonia) thừa kế từ J18.9 (Pneumonia)
    res_j180 = resolver.resolve("J18.0")
    assert res_j180.match_tier == "TIER_B_INHERITED"
    assert res_j180.matched_code == "J18.9"
    assert res_j180.disclaimer is not None
    assert "J18.9" in res_j180.disclaimer
    assert res_j180.disease_card.get("is_inherited") is True

    # I21.0 (STEMI thành trước) thừa kế từ I21.9 (Nhồi máu cơ tim cấp)
    res_i210 = resolver.resolve("I21.0")
    assert res_i210.match_tier == "TIER_B_INHERITED"
    assert res_i210.matched_code == "I21.9"
    assert "I21.9" in res_i210.disclaimer


def test_tier_c_syndrome_archetype_match(resolver):
    """Tier C: Mã chẩn đoán ngoài danh mục card kế thừa khung an toàn theo chương bệnh WHO."""
    # M16.1 (Thoái hóa khớp háng một bên) thuộc Chương XIII (Cơ xương khớp)
    res_m16 = resolver.resolve("M16.1")
    assert res_m16.match_tier == "TIER_C_SYNDROME"
    assert res_m16.matched_code == "CHAPTER_XIII"
    assert res_m16.require_specialist_consult is True
    assert any("Cơ xương khớp" in g or "hội chẩn" in g for g in res_m16.safe_guardrails)
    assert len(res_m16.baseline_workup) >= 3

    # A09.0 (Viêm dạ dày ruột nhiễm trùng) thuộc Chương I (Truyền nhiễm)
    res_a09 = resolver.resolve("A09.0")
    assert res_a09.match_tier == "TIER_C_SYNDROME"
    assert res_a09.matched_code == "CHAPTER_I"
    assert res_a09.require_specialist_consult is True


def test_initial_orders_builder_with_tier_c_archetype():
    """InitialOrdersBuilder tạo cận lâm sàng tầm soát cơ bản cho mã chẩn đoán Tier C."""
    builder = InitialOrdersBuilder()
    res = builder.build(
        condition_icd10="M16.1",
        disposition="INPATIENT_WARD",
    )
    assert res.condition_icd10 == "M16.1"
    assert len(res.workup_orders) >= 3
    loincs = {o.get("loinc") for o in res.workup_orders}
    assert "6690-2" in loincs  # CBC
    assert "2160-0" in loincs  # Creatinine
    assert any(a.get("type") == "TIER_C_SYNDROME_NOTICE" for a in res.safety_alerts)
