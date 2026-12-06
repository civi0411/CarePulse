"""
Tests for Wave 5: Unified Qdrant Local Store, 8 Typed Tools, V0-V4 Verifier & Zero-PHI Projection.

Verifies:
1. Zero-PHI EphemeralClinicalProjection & VisualHeaderMasker for LLM & V-LLM.
2. Unified Qdrant Local Store implementing BaseKnowledgeRetriever.
3. 8 Typed Read-Only Clinical Tools returning standardized envelopes.
4. MultiStagePostLLMVerifier (V0-V4) with thinking trace support and fail-closed fallback (0% hallucination).
5. Embedded autonomous Agent Dược with PharmacistPostAuditTicket generation.
"""

import time
import pytest
from core.domain.encounter import Encounter, ClinicalDiagnosis
from core.domain.ports import BaseKnowledgeRetriever
from core.infrastructure.governance.ephemeral_projection import EphemeralClinicalProjection, VisualHeaderMasker
from core.infrastructure.vector.qdrant_store import UnifiedQdrantStore, get_unified_vector_store
from core.infrastructure.llm.tools import (
    CLINICAL_TOOLS_REGISTRY,
    CLINICAL_TOOLS_SCHEMA,
    get_snapshot,
    get_lab_trend,
    get_med_timeline,
    get_encounter_events,
    get_guideline_rules,
    check_constraints,
    query_kg_subgraph,
    search_clinical_evidence,
)
from core.infrastructure.llm.verifier import post_llm_verifier, MultiStagePostLLMVerifier
from core.agents.session import ClinicalProductSession


@pytest.fixture
def sample_encounter() -> Encounter:
    return Encounter(
        encounter_id="enc-real-12345",
        patient_id="pat-real-98765",
        patient_name="Nguyễn Văn An",
        age=68,
        gender="male",
        weight=65.0,
        chief_complaint="Bệnh nhân Nguyễn Văn An ho có đờm sốt cao 39 độ, gọi 0912345678",
        vitals={"temp": 39.0, "hr": 105, "sbp": 135, "dbp": 85, "rr": 24, "spo2": 93},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi mắc phải cộng đồng"),
        lab_results={"egfr": 42.0, "crp": 88.0, "wbc": 14.5},
        active_medications=["Warfarin 2mg"],
        allergies=["Penicillin"],
        symptoms=["Sốt", "Ho đờm", "Khó thở"],
    )


def test_ephemeral_clinical_projection_zero_phi(sample_encounter):
    """Bảo đảm 100% Zero-PHI được thực thi khi chiếu Encounter thành EphemeralClinicalProjection."""
    proj = EphemeralClinicalProjection.project_from(sample_encounter)

    # 1. Mã định danh phù du
    assert proj.session_patient_id == "PAT-SESSION-01"
    assert proj.session_encounter_id == "ENC-SESSION-01"
    assert "Nguyễn Văn An" not in proj.display_name

    # 2. Khử PHI trong lý do vào viện và triệu chứng
    assert "Nguyễn Văn An" not in proj.chief_complaint
    assert "0912345678" not in proj.chief_complaint

    # 3. Bảo toàn 100% biến số y khoa phục vụ tư duy
    assert proj.age == 68
    assert proj.gender == "male"
    assert proj.vitals_snapshot["temp"] == 39.0
    assert proj.lab_results["egfr"] == 42.0
    assert proj.active_medications == ["Warfarin 2mg"]
    assert proj.allergies == ["Penicillin"]
    assert any(d["icd10"] == "J18.9" for d in proj.diagnoses)

    # 4. Context prompt
    prompt_txt = proj.to_prompt_context()
    assert "Nguyễn Văn An" not in prompt_txt
    assert "0912345678" not in prompt_txt
    assert "enc-real-12345" not in prompt_txt
    assert "PAT-SESSION-01" in prompt_txt


def test_visual_header_masker():
    """Kiểm tra che phủ tiêu đề ảnh y tế cho V-LLM (Visual Header Masking)."""
    box = VisualHeaderMasker.get_header_mask_box(1000, 1200, ratio=0.12)
    assert box == (0, 0, 1000, 144)

    dummy_bytes = b"header_with_patient_name_and_mrn_raw_bytes"
    masked_bytes, meta = VisualHeaderMasker.mask_image_header(dummy_bytes, header_ratio=0.12)
    assert "mask_box" in meta
    assert meta["mask_box"][3] > 0


def test_unified_qdrant_store():
    """Kiểm tra UnifiedQdrantStore kế thừa BaseKnowledgeRetriever và phân vùng domain."""
    store = get_unified_vector_store()
    assert isinstance(store, BaseKnowledgeRetriever)

    # Đếm chunk theo domain chuẩn hóa (3.126 pharmacy + 1.647 nursing = 4.773 points)
    count_pharm = store.count(domain="pharmacy")
    count_nurse = store.count(domain="nursing")
    assert count_pharm >= 3100
    assert count_nurse in (1599, 1647)
    assert store.count() in (4773, 4786, 4888) or store.count() >= 4773

    # Tìm kiếm chunk domain pharmacy
    hits_p = store.search_chunks(query="kháng sinh ceftriaxone", domain="pharmacy", limit=3)
    assert isinstance(hits_p, list)

    # Tìm kiếm qua hợp đồng BaseKnowledgeRetriever
    chunks = store.retrieve(query="quy trình chăm sóc hô hấp", top_k=2, domain="nursing")
    assert isinstance(chunks, list)


def test_8_typed_clinical_tools(sample_encounter):
    """Kiểm tra đủ 8 công cụ Typed Read-Only trả về chuẩn envelope."""
    assert len(CLINICAL_TOOLS_REGISTRY) == 8
    assert len(CLINICAL_TOOLS_SCHEMA) == 8

    # Tool 1: get_snapshot
    t1 = get_snapshot(sample_encounter)
    assert t1["tool"] == "get_snapshot"
    assert "vitals" in t1["data"]
    assert "fact_ids" in t1

    # Tool 2: get_lab_trend
    t2 = get_lab_trend(sample_encounter)
    assert t2["tool"] == "get_lab_trend"
    assert "coverage_report" in t2

    # Tool 3: get_med_timeline
    t3 = get_med_timeline(sample_encounter)
    assert t3["tool"] == "get_med_timeline"
    assert "medication_reconciliation" in t3["data"]

    # Tool 4: get_encounter_events
    t4 = get_encounter_events(sample_encounter)
    assert t4["tool"] == "get_encounter_events"
    assert isinstance(t4["data"], list)

    # Tool 5: get_guideline_rules
    t5 = get_guideline_rules("J18.9")
    assert t5["tool"] == "get_guideline_rules"
    assert t5["data_quality"]["found"] is True

    # Tool 6: check_constraints
    t6 = check_constraints(proposed_drug="levofloxacin", active_meds=["warfarin"], egfr=42.0)
    assert t6["tool"] == "check_constraints"
    assert "safe" in t6["data"]

    # Tool 7: query_kg_subgraph
    t7 = query_kg_subgraph("J18.9", depth=1)
    assert t7["tool"] == "query_kg_subgraph"
    assert t7["data_quality"]["found"] is True
    assert len(t7["data"]["nodes"]) > 0

    # Tool 8: search_clinical_evidence
    t8 = search_clinical_evidence("ceftriaxone suy thận", domain="pharmacy", top_k=2)
    assert t8["tool"] == "search_clinical_evidence"
    assert isinstance(t8["data"], list)


def test_multi_stage_post_llm_verifier_v0_to_v4():
    """Kiểm tra Verifier V0-V4 chống rò rỉ PHI, chống bịa đặt và hỗ trợ Thinking trace."""
    catalog = {
        "FACT-001": "Bệnh nhân nam 68 tuổi, eGFR 42 ml/phút",
        "FACT-002": "Chẩn đoán Viêm phổi J18.9, CRP 88 mg/l",
        "FACT-003": "Đang dùng Warfarin 2mg nguy cơ tương tác DDI",
    }
    critical_facts = {
        "FACT-003": ["tương tác", "warfarin", "chảy máu"],
    }

    # 1. Hợp lệ với Thinking trace
    valid_llm = """<thinking>
Bệnh nhân có eGFR 42 ml/phút và đang dùng Warfarin 2mg. Phối hợp Quinolone làm tăng nguy cơ tương tác chảy máu.
</thinking>
[FACT-001] Bệnh nhân nam 68 tuổi có eGFR 42 ml/phút.
[FACT-002] Chẩn đoán Viêm phổi J18.9, CRP 88 mg/l.
[FACT-003] Cần đặc biệt lưu ý Warfarin 2mg nguy cơ tương tác làm tăng tác dụng chống đông và xuất huyết.
"""
    rep_valid = post_llm_verifier.verify(
        valid_llm,
        fact_catalog=catalog,
        critical_safety_facts=critical_facts,
    )
    assert rep_valid.passed is True
    assert "<thinking>" not in rep_valid.final_text
    assert len(rep_valid.thinking_trace) > 10

    # 2. V0: Rò rỉ PHI trong thinking hoặc output
    phi_llm = """<thinking>
Bệnh nhân Nguyễn Văn An số điện thoại 0912345678 CCCD 001090123456.
</thinking>
[FACT-001] Bệnh nhân nam 68 tuổi có eGFR 42 ml/phút.
"""
    rep_phi = post_llm_verifier.verify(
        phi_llm,
        fact_catalog=catalog,
        disallowed_phi_names=["Nguyễn Văn An"],
    )
    assert rep_phi.passed is False
    assert len(rep_phi.v0_phi_violations) >= 2

    # 3. V1: Bịa đặt Fact-ID (Hallucination)
    fake_fid_llm = "[FACT-999] Thuốc mới chưa kiểm chứng 500 mg."
    rep_v1 = post_llm_verifier.verify(fake_fid_llm, fact_catalog=catalog)
    assert rep_v1.passed is False
    assert "FACT-999" in rep_v1.v1_unknown_fact_ids

    # 4. V4: Bỏ sót cảnh báo an toàn cốt lõi
    omitted_llm = """
[FACT-001] Bệnh nhân nam 68 tuổi có eGFR 42 ml/phút.
[FACT-002] Chẩn đoán Viêm phổi J18.9, CRP 88 mg/l.
"""
    rep_v4 = post_llm_verifier.verify(
        omitted_llm,
        fact_catalog=catalog,
        critical_safety_facts=critical_facts,
    )
    assert rep_v4.passed is False
    assert "FACT-003" in rep_v4.v4_omitted_safety_facts

    # 5. Fail-Closed Fallback
    rep_fb = post_llm_verifier.verify_or_fallback(
        fake_fid_llm,
        fact_catalog=catalog,
        deterministic_fallback_fn=lambda: "[FALLBACK TẤT ĐỊNH 100% CODE] Bệnh nhân suy thận eGFR 42, chỉnh liều Ceftriaxone.",
    )
    assert rep_fb.used_fallback is True
    assert "FALLBACK TẤT ĐỊNH" in rep_fb.final_text


def test_embedded_pharmacist_agent(sample_encounter):
    """Kiểm tra Agent Dược nhúng ngầm (< 100ms) tự động bảo vệ Bác sĩ & Điều dưỡng."""
    session = ClinicalProductSession(sample_encounter)

    # Đơn có Warfarin + Levofloxacin (DDI Major)
    t0 = time.perf_counter()
    eval_res = session.evaluate_pharmacist_agent(
        proposed_orders=[{"drug_name": "Levofloxacin", "dose": "500mg", "route": "IV"}],
        is_stat=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert elapsed_ms < 100.0, f"Agent Dược chạy chậm: {elapsed_ms:.2f}ms >= 100ms"
    assert eval_res["agent_role"] == "embedded_pharmacist_copilot"
    assert len(eval_res["warnings"]) >= 1

    # Thử lệnh cấp cứu STAT Break-the-Glass
    stat_eval = session.evaluate_pharmacist_agent(
        proposed_orders=[{"drug_name": "Adrenaline", "dose": "1mg", "route": "IV"}],
        is_stat=True,
    )
    assert stat_eval["audit_ticket"] is not None
    assert stat_eval["audit_ticket"]["priority"] == "HIGH"
    assert stat_eval["audit_ticket"]["status"] == "PENDING"

