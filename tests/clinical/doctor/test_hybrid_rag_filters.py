"""
Tests for Hybrid RAG Filter Pipeline (F0 -> F7).
Kiểm tra tính toàn vẹn và độ tin cậy của 8 lớp lọc lâm sàng:
- F0: Sanity bounds phát hiện lỗi gõ số liệu xét nghiệm phi lý
- F1: Chuẩn hóa bằng chứng, lọc giá trị mặc định NA
- F2: Phân tầng TIER_A/TIER_B và lọc điều kiện tuổi/giới
- F3: Xếp hạng DDx đa nguồn và ghim bệnh cấp cứu must_not_miss
- F4: Khuyến nghị câu hỏi khám bệnh và bộ chỉ định LOINC 3 tầng
- F5: Gắn mã source_id truy xuất nguồn gốc guideline
- F6: Loại bỏ 100% thuốc HARD BLOCK trước context LLM
- F7: Kiểm tra allow-list và áp đặt Human Gate bắt buộc
"""
import pytest
from scripts.build_knowledge_graph import build_knowledge_graph
from core.clinical_domains.doctor.hybrid_pipeline import HybridRAGFilterPipeline, FilterContext

@pytest.fixture
def graph():
    return build_knowledge_graph()

@pytest.fixture
def pipeline(graph):
    return HybridRAGFilterPipeline(knowledge_graph=graph)

# =========================================================================
# TEST F0: LAB SANITY BOUNDS
# =========================================================================
def test_f0_sanity_bounds_catches_typo(pipeline):
    """F0: Bắt lỗi nhập liệu gõ nhầm giá trị xét nghiệm phi lý (vượt min/max_reasonable)."""
    ctx = FilterContext(
        patient_id="test-p1",
        lab_results={
            "2339-0": 5000.0,  # Glucose máu gõ nhầm 5000 mg/dL (ngưỡng max là 400)
            "1988-5": 82.0     # CRP 82 mg/L (hợp lý sinh lý dưới 500)
        }
    )
    res = pipeline.apply_f0_pii_and_sanity(ctx)
    assert res["sanity_passed"] is False
    assert len(res["lab_anomalies"]) == 1
    assert res["lab_anomalies"][0]["type"] == "SUSPECTED_TYPO_TOO_HIGH"
    assert res["lab_anomalies"][0]["loinc"] == "2339-0"

# =========================================================================
# TEST F1: HIERARCHICAL EVIDENCE NORMALIZER
# =========================================================================
def test_f1_evidence_normalizer_filters_negative_defaults(pipeline):
    """F1: Lọc bỏ các giá trị mặc định âm tính (V_11/V_10) và chuẩn hóa về mã gốc."""
    raw_symptoms = [
        "E_53",
        "E_54_@_V_11",   # default NA -> phải bị loại
        "E_55_@_V_55",   # qualifier có giá trị -> giữ mã gốc E_55
        "E_130_@_V_11",  # default NA -> phải bị loại
        "E_91"           # Sốt -> giữ nguyên
    ]
    norm = pipeline.apply_f1_evidence_normalizer(raw_symptoms)
    assert "E_53" in norm
    assert "E_55" in norm
    assert "E_91" in norm
    assert "E_54" not in norm
    assert "E_130" not in norm

# =========================================================================
# TEST F2: DEMOGRAPHIC & COVERAGE TIER GATE
# =========================================================================
def test_f2_demographic_gate_filters_pediatric_conditions(pipeline):
    """F2: Bệnh nhân 72 tuổi phải bị lọc bỏ các bệnh nhi khoa (Croup J05.0, Bronchiolitis J21.9)."""
    ctx = FilterContext(age=72, sex="M")
    res = pipeline.apply_f2_demographic_and_tier_gate(ctx)
    candidate_icds = [c["icd10"] for c in res["candidate_conditions"]]
    assert "J18.9" in candidate_icds   # Viêm phổi người lớn phải có
    assert "J05.0" not in candidate_icds # Croup phải bị loại bỏ
    assert "J21.9" not in candidate_icds # Bronchiolitis phải bị loại bỏ
    assert res["tier"] == "TIER_A_FULL_PATHWAY"

# =========================================================================
# TEST F3: MULTI-SOURCE SUBGRAPH & MUST-NOT-MISS SCORING
# =========================================================================
def test_f3_subgraph_ddx_ranking_and_emergency_pinning(pipeline):
    """F3: Viêm phổi (J18.9) dẫn đầu và bệnh cấp cứu (I21.9, I26.9) được ghim trong Top DDx."""
    ctx = FilterContext(
        age=72,
        symptoms=["symp-fever", "symp-productive-cough", "symp-dyspnea-hypoxemia"],
        vitals={"spo2": 91, "sbp": 105}
    )
    tier_res = pipeline.apply_f2_demographic_and_tier_gate(ctx)
    top_ddx = pipeline.apply_f3_subgraph_and_ddx_ranking(ctx, tier_res["candidate_conditions"])
    
    assert len(top_ddx) >= 3
    top_icd = top_ddx[0]["icd10"]
    assert top_icd == "J18.9"  # Viêm phổi khớp triệu chứng cao nhất
    assert top_ddx[0]["matching_score"] >= 0.8
    # Phải có bệnh must_not_miss trong top
    has_pinned = any(d.get("is_pinned_emergency") for d in top_ddx)
    assert has_pinned is True

# =========================================================================
# TEST F4: ACTIVE QUESTIONING & WORKUP SELECTOR
# =========================================================================
def test_f4_active_questions_and_3tier_workup(pipeline):
    """F4: Gợi ý câu hỏi phân tách và phân nhóm cận lâm sàng LOINC thành 3 tầng."""
    top_ddx = [{"icd10": "J18.9", "name_vi": "Viêm phổi mắc phải cộng đồng"}]
    current_symps = ["symp-fever", "symp-dyspnea-hypoxemia"]
    res = pipeline.apply_f4_active_questions_and_workup(top_ddx, current_symps)

    # 1. Câu hỏi khám bệnh phân tách
    questions = res["suggested_questions"]
    assert len(questions) > 0
    assert any("E_77" in q["evidence_code"] or "E_220" in q["evidence_code"] for q in questions)

    # 2. Bộ cận lâm sàng 3 tầng
    workup = res["workup_panel"]
    assert len(workup["urgent_stat"]) > 0       # Khí máu / NT-proBNP
    assert len(workup["diagnostic"]) > 0        # CRP / WBC
    urgent_loincs = [item["loinc"] for item in workup["urgent_stat"]]
    assert "2744-1" in urgent_loincs or "33762-6" in urgent_loincs

# =========================================================================
# TEST F5: GUIDELINE PROVENANCE RETRIEVER
# =========================================================================
def test_f5_guideline_provenance_attachment(pipeline):
    """F5: Gắn mã nguồn source_id hợp lệ theo QĐ 4815/QĐ-BYT (Bất biến #3)."""
    res = pipeline.apply_f5_guideline_provenance(primary_icd="J18.9", curb65_score=2)
    assert res["source_id"] == "src-by-cap-2020"
    assert "4815" in res["guideline_title"]
    assert "Nội trú" in res["site_of_care"]

# =========================================================================
# TEST F6: DETERMINISTIC SAFETY VETO
# =========================================================================
def test_f6_safety_veto_eliminates_warfarin_levofloxacin(pipeline):
    """F6: Thuốc vi phạm HARD BLOCK (Levofloxacin khi dùng Warfarin) bị cắt 100% khỏi context."""
    res = pipeline.apply_f6_safety_veto_and_packer(
        proposed_drugs=["Levofloxacin", "Paracetamol"],
        active_meds=["Warfarin"],
        egfr=48.0,
        allergies=["Penicillin"]
    )
    assert res["veto_active"] is True
    assert "Levofloxacin" not in res["safe_drugs"]
    assert "Paracetamol" in res["safe_drugs"]
    assert len(res["vetoed_drugs"]) == 1
    assert res["vetoed_drugs"][0]["action"] == "ELIMINATED_FROM_CONTEXT"
    # Gợi ý phác đồ an toàn thay thế
    assert res["suggested_alternative"] is not None
    assert "Ceftriaxone" in res["suggested_alternative"]["regimen"]

# =========================================================================
# TEST F7: OUTPUT SCHEMA & HUMAN GATE ENFORCER
# =========================================================================
def test_f7_output_guard_enforces_gate_and_allowlist(pipeline):
    """F7: Chặn đứng mã chẩn đoán ngoài allow-list và ép buộc Human Gate 3 (Bất biến #2)."""
    valid_result = {
        "primary_diagnosis": {"icd10": "J18.9", "title": "Viêm phổi"}
    }
    guarded = pipeline.apply_f7_output_guard(valid_result, allowed_diagnoses=["J18.9", "J44.1", "I50.9"])
    assert guarded["requires_gate"] == "GATE_3"
    assert guarded["human_approval_mandatory"] is True

    # Test mã bịa đặt hallucinated -> Bắt buộc ném ngoại lệ
    hallucinated_result = {
        "primary_diagnosis": {"icd10": "FAKE.99", "title": "Bệnh bịa đặt"}
    }
    with pytest.raises(ValueError, match="Bất biến vi phạm"):
        pipeline.apply_f7_output_guard(hallucinated_result, allowed_diagnoses=["J18.9", "J44.1"])

# =========================================================================
# TEST CLINICAL NLP: FREE-TEXT EXTRACTION & MEDICAL NEGEX
# =========================================================================
def test_clinical_nlp_extracts_positive_and_negated_symptoms():
    """NLP: Bóc tách chính xác triệu chứng dương tính và triệu chứng phủ định (NegEx)."""
    from core.clinical_domains.doctor.nlp import clinical_nlp_extractor
    text = "Bệnh nhân nam 72 tuổi vào viện vì sốt cao rét run 3 ngày nay, ho khạc đờm mủ đục, nhưng không đau ngực và chưa từng khó thở."
    res = clinical_nlp_extractor.extract(text)

    # Triệu chứng dương tính: Sốt (E_91) và Ho khạc đờm mủ (E_77)
    assert "E_91" in res.positive_symptoms
    assert "E_77" in res.positive_symptoms

    # Triệu chứng phủ định: Đau ngực (E_53) và Khó thở (E_66)
    assert "E_53" in res.negated_symptoms
    assert "E_66" in res.negated_symptoms

    # Tuyệt đối không để triệu chứng phủ định lọt vào danh sách dương tính
    assert "E_53" not in res.positive_symptoms
    assert "E_66" not in res.positive_symptoms

def test_clinical_nlp_antecedents_and_qualifiers():
    """NLP: Bóc tách chính xác tiền sử bệnh nền và triệu chứng tim mạch đặc thù."""
    from core.clinical_domains.doctor.nlp import clinical_nlp_extractor
    text = "Khó thở khi nằm đầu bằng kèm phù 2 chi dưới, tiền sử tăng huyết áp và hút thuốc lá nhiều năm."
    res = clinical_nlp_extractor.extract(text)

    assert "E_118" in res.positive_symptoms  # Khó thở khi nằm
    assert "E_151" in res.positive_symptoms  # Phù 2 chi dưới
    assert "E_95" in res.positive_antecedents # Tiền sử tăng huyết áp
    assert "E_204" in res.positive_antecedents # Tiền sử hút thuốc lá

def test_f1_pipeline_seamlessly_processes_free_text_clinical_note(pipeline):
    """F1: Pipeline F1 tự động kích hoạt Clinical NLP khi nhận văn bản ghi chú tự do của bác sĩ."""
    free_text_input = [
        "Sốt cao 38.5 độ C kèm ho khạc đờm rỉ sắt 3 ngày nay, nhưng không đau tức ngực"
    ]
    norm_symptoms = pipeline.apply_f1_evidence_normalizer(free_text_input)

    assert "E_91" in norm_symptoms  # Sốt
    assert "E_77" in norm_symptoms  # Ho khạc đờm
    assert "E_53" not in norm_symptoms # Đau tức ngực bị phủ định -> phải bị loại


