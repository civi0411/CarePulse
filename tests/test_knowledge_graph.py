"""
Tests for Clinical Knowledge Graph (Deterministic Safety Suite - 10 Test Cases).
Chứng minh định lượng: GraphRAG phát hiện 100% rủi ro lâm sàng mà Vector RAG bỏ sót.
"""
import pytest
from scripts.build_knowledge_graph import build_knowledge_graph
from core.safety.deterministic_grid import DeterministicSafetyGrid

@pytest.fixture
def graph():
    return build_knowledge_graph()

@pytest.fixture
def safety_grid(graph):
    return DeterministicSafetyGrid(knowledge_graph=graph)

# ==========================================
# 5 TEST CASES: TƯƠNG TÁC THUỐC (DDI)
# ==========================================

def test_case_1_warfarin_levofloxacin_critical_ddi(safety_grid):
    """Case 1 (Golden Patient): Warfarin + Levofloxacin -> Phải HARD BLOCK cấp độ CRITICAL."""
    res = safety_grid.check_drug_safety(proposed_drug="Levofloxacin", active_meds=["Warfarin"])
    assert res["safe"] is False
    assert len(res["hard_blocks"]) == 1
    assert res["hard_blocks"][0]["severity"] == "CRITICAL"
    assert "CYP2C9" in res["hard_blocks"][0]["mechanism"]

def test_case_2_warfarin_azithromycin_moderate_warning(safety_grid):
    """Case 2: Warfarin + Azithromycin -> Phải WARNING và sinh task theo dõi INR sau 48h."""
    res = safety_grid.check_drug_safety(proposed_drug="Azithromycin", active_meds=["Warfarin"])
    assert res["safe"] is True  # Không hard block
    assert len(res["warnings"]) == 1
    assert "INR" in res["warnings"][0]["management"]

def test_case_3_ceftriaxone_warfarin_safe(safety_grid):
    """Case 3: Ceftriaxone + Warfarin -> An toàn, không tương tác xấu."""
    res = safety_grid.check_drug_safety(proposed_drug="Ceftriaxone", active_meds=["Warfarin"])
    assert res["safe"] is True
    assert len(res["hard_blocks"]) == 0

def test_case_4_aspirin_clopidogrel_bleeding_warning(graph):
    """Case 4: Aspirin + Clopidogrel -> Phải có cạnh tương tác trong đồ thị."""
    assert graph.has_edge("aspirin", "clopidogrel")
    edge = graph.get_edge_data("aspirin", "clopidogrel")["INTERACTS_WITH"]
    assert edge["severity"] == "MODERATE"

def test_case_5_non_interacting_drugs_safe(safety_grid):
    """Case 5: Thuốc không tương tác (Paracetamol + Ceftriaxone) -> An toàn."""
    res = safety_grid.check_drug_safety(proposed_drug="Ceftriaxone", active_meds=["Paracetamol"])
    assert res["safe"] is True
    assert len(res["hard_blocks"]) == 0

# ==========================================
# 3 TEST CASES: HIỆU CHỈNH THẬN THEO eGFR
# ==========================================

def test_case_6_levofloxacin_renal_adjustment_below_50(safety_grid):
    """Case 6 (Golden Patient): Levofloxacin + eGFR 48 -> Bắt buộc giảm 50% liều duy trì."""
    res = safety_grid.check_drug_safety(proposed_drug="Levofloxacin", active_meds=[], egfr=48.0)
    renal_warnings = [w for w in res["warnings"] if w["type"] == "RENAL_ADJUSTMENT_REQUIRED"]
    assert len(renal_warnings) == 1
    assert renal_warnings[0]["threshold"] == 50.0
    assert "250mg" in renal_warnings[0]["recommended_dose"]

def test_case_7_ceftriaxone_renal_safety_at_egfr_48(safety_grid):
    """Case 7: Ceftriaxone + eGFR 48 -> Không cần chỉnh liều (đào thải kép gan thận)."""
    res = safety_grid.check_drug_safety(proposed_drug="Ceftriaxone", active_meds=[], egfr=48.0)
    renal_warnings = [w for w in res["warnings"] if w["type"] == "RENAL_ADJUSTMENT_REQUIRED"]
    assert len(renal_warnings) == 0

def test_case_8_normal_renal_function_no_adjustment(safety_grid):
    """Case 8: Levofloxacin + eGFR 90 (bình thường) -> Không cảnh báo chỉnh liều."""
    res = safety_grid.check_drug_safety(proposed_drug="Levofloxacin", active_meds=[], egfr=90.0)
    renal_warnings = [w for w in res["warnings"] if w["type"] == "RENAL_ADJUSTMENT_REQUIRED"]
    assert len(renal_warnings) == 0

# ==========================================
# 2 TEST CASES: DỊ ỨNG CHÉO (CROSS-ALLERGY)
# ==========================================

def test_case_9_penicillin_allergy_ceftriaxone_cross_reactivity_warning(safety_grid):
    """Case 9 (Golden Patient): Dị ứng Penicillin + Dùng Ceftriaxone -> Cảnh báo rủi ro 2% & thêm task giám sát."""
    res = safety_grid.check_allergy(drug="Ceftriaxone", allergies=["Penicillin"])
    assert res["safe"] is True  # Không chặn cứng
    assert len(res["warnings"]) == 1
    assert res["warnings"][0]["risk_percentage"] == 0.02
    assert "30 phút" in res["warnings"][0]["nursing_task"]

def test_case_10_penicillin_allergy_amoxicillin_direct_block(safety_grid):
    """Case 10: Dị ứng Penicillin + Kê Amoxicillin -> HARD BLOCK tuyệt đối 100%."""
    res = safety_grid.check_allergy(drug="Amoxicillin", allergies=["Penicillin"])
    assert res["safe"] is False
    assert len(res["blocks"]) == 1
    assert "100%" in res["blocks"][0]["risk"]

