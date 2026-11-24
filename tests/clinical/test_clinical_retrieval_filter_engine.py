"""
Unit tests for ClinicalRetrievalFilterEngine & Progressive Filter Relaxation.
"""

from unittest.mock import MagicMock
import pytest

from core.infrastructure.rag.filter_engine import (
    ClinicalFilterSpec,
    ClinicalRetrievalFilterEngine,
    FilterRelaxationLevel,
    clinical_filter_engine,
)


def test_filter_engine_loads_profiles():
    """Kiểm tra engine tải thành công các profile và ontology map từ YAML."""
    assert clinical_filter_engine is not None
    preset = clinical_filter_engine.get_preset("doctor.ddx")
    assert preset is not None
    assert preset["role"] == "doctor"
    assert "clinical_disease_card" in preset["doc_types"]
    assert preset["min_hits"] >= 2


def test_parent_ontology_resolution():
    """Kiểm tra ánh xạ cha-con cho ICD-10 và nhóm dược lý."""
    assert clinical_filter_engine.resolve_parent_icd10("J18.9") == "J18"
    assert clinical_filter_engine.resolve_parent_icd10("I21.9") == "I21"
    assert clinical_filter_engine.resolve_parent_icd10("K92.2") == "K92"
    assert clinical_filter_engine.resolve_parent_icd10("UNKNOWN.1") == "UNKNOWN"

    assert clinical_filter_engine.resolve_drug_class("levofloxacin") == "fluoroquinolone"
    assert clinical_filter_engine.resolve_drug_class("ceftriaxone") == "cephalosporin_3g"
    assert clinical_filter_engine.resolve_drug_class("paracetamol") == "analgesic"


def test_build_filter_spec_for_doctor_prescribe():
    """Kiểm tra khởi tạo spec cho nhiệm vụ bác sĩ kê đơn."""
    mock_encounter = MagicMock()
    mock_diag = MagicMock()
    mock_diag.primary_icd10 = "J18.9"
    mock_diag.secondary_icd10 = []
    mock_encounter.diagnosis = mock_diag
    mock_encounter.orders = []
    mock_encounter.age = 65
    mock_encounter.gender = "MALE"
    mock_encounter.is_pregnant = False
    mock_encounter.is_lactating = False

    spec = clinical_filter_engine.build_filter_spec(
        role="doctor",
        task="prescribe",
        encounter=mock_encounter,
        query="Kê đơn điều trị viêm phổi CAP kèm suy thận nhẹ",
    )

    assert spec.role == "doctor"
    assert spec.task == "prescribe"
    assert "doctor" in spec.domains
    assert "pharmacy" in spec.domains
    assert "J18.9" in spec.icd10_codes
    assert spec.status == "current"
    assert "open" in spec.allowed_access
    assert spec.prohibit_phi is True
    assert spec.relaxation_level == FilterRelaxationLevel.SNIPER


def test_build_filter_spec_hard_invariants_and_lactation():
    """Kiểm tra Hard Safety Invariants và tự động thêm lactmed cho phụ nữ cho con bú."""
    mock_encounter = MagicMock()
    mock_diag = MagicMock()
    mock_diag.primary_icd10 = "N39.0"
    mock_diag.secondary_icd10 = []
    mock_encounter.diagnosis = mock_diag
    mock_encounter.orders = []
    mock_encounter.age = 28
    mock_encounter.is_lactating = True

    spec = clinical_filter_engine.build_filter_spec(
        role="pharmacist",
        task="ddi_renal",
        encounter=mock_encounter,
        query="An toàn kháng sinh cho phụ nữ đang cho con bú",
    )

    assert "lactmed" in spec.doc_types
    assert spec.status == "current"
    assert spec.prohibit_phi is True


def test_progressive_relaxation_levels():
    """Kiểm tra cơ chế nới lỏng tuần tự qua 4 nấc (Levels 0..3)."""
    spec = ClinicalFilterSpec(
        preset_id="doctor.prescribe",
        role="doctor",
        task="prescribe",
        domains=["doctor"],
        doc_types=["recommendation_unit"],
        icd10_codes=["J18.9"],
        drug_generics=["levofloxacin"],
        source_ids=["src-by-cap-2020"],
        cross_role_fallback_domains=["pharmacy"],
        relaxation_level=FilterRelaxationLevel.SNIPER,
    )

    # Nấc 1: Bỏ source_ids
    rel_1 = clinical_filter_engine.progressive_relax(spec, FilterRelaxationLevel.ONTOLOGY)
    assert rel_1.relaxation_level == FilterRelaxationLevel.ONTOLOGY
    assert rel_1.source_ids == []
    assert rel_1.icd10_codes == ["J18.9"]

    # Nấc 2: Mở rộng cha (J18.9 -> J18, levofloxacin -> fluoroquinolone)
    rel_2 = clinical_filter_engine.progressive_relax(spec, FilterRelaxationLevel.PARENT_HIERARCHY)
    assert rel_2.relaxation_level == FilterRelaxationLevel.PARENT_HIERARCHY
    assert "J18" in rel_2.icd10_codes
    assert "J18.9" in rel_2.icd10_codes
    assert "fluoroquinolone" in rel_2.drug_generics

    # Nấc 3: Mở rộng domain sang pharmacy
    rel_3 = clinical_filter_engine.progressive_relax(spec, FilterRelaxationLevel.CROSS_ROLE)
    assert rel_3.relaxation_level == FilterRelaxationLevel.CROSS_ROLE
    assert "pharmacy" in rel_3.domains
    assert rel_3.status == "current"  # Hard invariant không bao giờ đổi!


def test_to_qdrant_filter_conversion():
    """Kiểm tra chuyển đổi sang bộ lọc Qdrant hợp lệ."""
    spec = ClinicalFilterSpec(
        role="nurse",
        task="sop_lookup",
        domains=["nursing"],
        doc_types=["nursing_sop"],
        cp03_codes=["GL-KSNK-01"],
        status="current",
        allowed_access=["open", "licensed"],
    )

    q_filter = clinical_filter_engine.to_qdrant_filter(spec)
    assert q_filter is not None
    # Nếu có qdrant_client, q_filter là models.Filter, nếu không là dict
    if isinstance(q_filter, dict):
        assert "must" in q_filter
    else:
        assert hasattr(q_filter, "must")


def test_apply_litm_reordering():
    """Kiểm tra Lost-in-the-Middle đặt chunk quan trọng nhất ở đầu và cuối."""
    chunks = [
        {"id": "1", "score": 0.95},
        {"id": "2", "score": 0.85},
        {"id": "3", "score": 0.75},
        {"id": "4", "score": 0.65},
    ]

    litm = clinical_filter_engine.apply_litm(chunks)
    assert len(litm) == 4
    # Highest score (0.95) ở đầu (index 0)
    assert litm[0]["id"] == "1"
    # Second highest score (0.85) ở cuối (index 3)
    assert litm[-1]["id"] == "2"


def test_execute_with_relaxation_workflow():
    """Kiểm tra tìm kiếm tự động nới lỏng khi nấc ban đầu không đủ min_hits."""
    spec = ClinicalFilterSpec(
        role="doctor",
        task="ddx",
        domains=["doctor"],
        doc_types=["clinical_disease_card"],
        icd10_codes=["J18.9"],
        min_hits=2,
    )

    # Giả lập search_fn: Nấc 0 và 1 trả 0 kết quả, Nấc 2 (PARENT_HIERARCHY) trả 3 kết quả
    def mock_search_fn(current_spec: ClinicalFilterSpec):
        if current_spec.relaxation_level == FilterRelaxationLevel.SNIPER:
            return []
        elif current_spec.relaxation_level == FilterRelaxationLevel.ONTOLOGY:
            return []
        elif current_spec.relaxation_level == FilterRelaxationLevel.PARENT_HIERARCHY:
            return [
                {"id": "c1", "score": 0.9},
                {"id": "c2", "score": 0.8},
                {"id": "c3", "score": 0.7},
            ]
        return []

    results, trace = clinical_filter_engine.execute_with_relaxation(mock_search_fn, spec)
    assert len(results) >= 2
    assert trace.final_relaxation == FilterRelaxationLevel.PARENT_HIERARCHY.value
    assert len(trace.warnings) >= 2

