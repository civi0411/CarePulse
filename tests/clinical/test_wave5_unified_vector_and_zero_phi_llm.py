"""
Tests for Wave 5: Unified Qdrant Vector Store, Ephemeral Clinical Projection, 8 Typed Tools, and Post-LLM Verifier (V0-V4).
"""

import pytest

from core.domain.encounter import Encounter, ClinicalDiagnosis, VitalSigns
from core.infrastructure.vector.qdrant_store import UnifiedQdrantStore, get_unified_vector_store
from core.infrastructure.llm.tools import query_kg_subgraph, search_clinical_evidence, get_snapshot
from core.infrastructure.kg.context_assembler import ContextAssembler
from core.infrastructure.llm.verifier import MultiStagePostLLMVerifier
from core.infrastructure.llm.gateway import MockLLMGateway


@pytest.fixture
def sample_encounter():
    return Encounter(
        encounter_id="ENC-REAL-9999",
        patient_id="PAT-REAL-8888",
        patient_name="Tran Thi Real PHI",
        age=72,
        gender="female",
        vitals={
            "heart_rate": 90,
            "systolic_bp": 130,
            "diastolic_bp": 80,
            "spo2": 96,
            "respiratory_rate": 18,
            "temperature": 37.0,
        },
        lab_results={"creatinine": 150.0, "egfr": 35.0},
        active_medications=["Warfarin 2mg"],
        primary_diagnosis=ClinicalDiagnosis(icd10="I50.9", title="Suy tim sung huyết", certainty="CONFIRMED"),
    )


def test_unified_qdrant_store_domain_partitioning():
    """Kiểm tra UnifiedQdrantStore nạp và phân vùng theo metadata domain."""
    store = get_unified_vector_store()
    assert store is not None

    # Tìm kiếm theo domain
    pharm_hits = store.search_chunks(query="kháng sinh liều dùng", domain="pharmacy", limit=3)
    assert isinstance(pharm_hits, list)

    nurse_hits = store.search_chunks(query="hút thông đường thở chăm sóc", domain="nursing", limit=3)
    assert isinstance(nurse_hits, list)


def test_tool_7_query_kg_subgraph():
    """Kiểm tra Tool 7 (query_kg_subgraph) trích xuất đồ thị con từ Knowledge Graph."""
    res = query_kg_subgraph("warfarin", depth=1)
    assert res["tool"] == "query_kg_subgraph"
    assert res["data_quality"]["found"] is True
    assert len(res["data"]["nodes"]) >= 2
    assert len(res["data"]["edges"]) >= 1
    assert all(fid.startswith("FACT-KG-") for fid in res["fact_ids"])


def test_tool_8_search_clinical_evidence():
    """Kiểm tra Tool 8 (search_clinical_evidence) tìm kiếm trích dẫn có source_id."""
    res = search_clinical_evidence("suy thận eGFR", domain="pharmacy", top_k=2)
    assert res["tool"] == "search_clinical_evidence"
    assert "data" in res
    assert isinstance(res["data"], list)
    for item in res["data"]:
        assert "fact_id" in item
        assert "source_id" in item


def test_ephemeral_clinical_projection_zero_phi(sample_encounter):
    """Kiểm tra EphemeralClinicalProjection khử toàn bộ PHI (tên thật, mã thật)."""
    assembler = ContextAssembler()
    ephemeral_ctx = assembler.project_ephemeral(sample_encounter)

    assert ephemeral_ctx.patient_id == "PAT-SESSION-01"
    assert ephemeral_ctx.encounter_id == "ENC-SESSION-01"
    assert "Real PHI" not in ephemeral_ctx.patient_summary["name"]
    assert "Đã khử định danh" in ephemeral_ctx.patient_summary["name"]

    prompt = assembler.build_llm_prompt(ephemeral_ctx)
    assert "ENC-REAL-9999" not in prompt
    assert "PAT-REAL-8888" not in prompt
    assert "Tran Thi Real PHI" not in prompt


def test_post_llm_verifier_v0_catches_phi_leak():
    """Kiểm tra V0 bắt rò rỉ số điện thoại và CCCD."""
    verifier = MultiStagePostLLMVerifier()
    fact_catalog = {"FACT-001": "Bệnh nhân có chỉ định điều trị"}

    leaky_output = "Bệnh nhân Trần Thị B, SĐT 0912345678, CCCD 012345678901 [FACT-001]"
    report = verifier.verify(leaky_output, fact_catalog, disallowed_phi_names=["Trần Thị B"])

    assert report.passed is False
    assert len(report.v0_phi_violations) >= 2


def test_post_llm_verifier_v1_catches_hallucinated_fact_ids():
    """Kiểm tra V1 bắt các fact_id tự bịa đặt không có trong Fact Catalog."""
    verifier = MultiStagePostLLMVerifier()
    fact_catalog = {"FACT-001": "Bệnh nhân có chỉ định dùng thuốc"}

    hallucinated_output = "Bệnh nhân được chỉ định dùng thêm thuốc mới [FACT-HALLUCINATED-999]"
    report = verifier.verify(hallucinated_output, fact_catalog)

    assert report.passed is False
    assert "FACT-HALLUCINATED-999" in report.v1_unknown_fact_ids


def test_post_llm_verifier_fail_closed_fallback():
    """Kiểm tra khi bị vi phạm, hệ thống tự động rơi về bản mẫu tiền định 100% code."""
    verifier = MultiStagePostLLMVerifier()
    fact_catalog = {
        "FACT-001": "Suy tim sung huyết xác nhận",
        "FACT-002": "eGFR = 35 ml/min",
    }

    bad_output = "Thuốc mới liều 9999 mg/L [FACT-FAKE-001]"
    report = verifier.verify_or_fallback(bad_output, fact_catalog)

    assert report.passed is False
    assert report.used_fallback is True
    assert "[FALLBACK TIỀN ĐỊNH" in report.final_text
    assert "FACT-001" in report.final_text


def test_llm_gateway_verified_generation():
    """Kiểm tra LLMGateway.generate_verified tích hợp verifier."""
    gateway = MockLLMGateway(canned_response="Khuyến nghị theo dõi huyết động [FACT-001]")
    fact_catalog = {"FACT-001": "Khuyến nghị theo dõi huyết động"}

    report = gateway.generate_verified(
        prompt="Đưa ra khuyến nghị",
        fact_catalog=fact_catalog,
    )
    assert report.passed is True
    assert "FACT-001" in report.final_text

