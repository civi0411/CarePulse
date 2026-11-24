"""
Wave B Test Suite: Bayesian DDX Engine & Multi-Specialty Scoring Registry.

Kiểm chứng các năng lực lâm sàng mới được bổ sung trong Wave B:
1. Động cơ tính xác suất Bayes định lượng (BayesianDDxEngine):
   - Pre-test probability, Likelihood Ratios (LR+ / LR-)
   - SpPIn (Rule-in với LR+ cao) và SnNOut (Rule-out với LR- thấp)
   - Must-Not-Miss Safety Pinning (sàn xác suất an toàn khi chưa loại trừ)
   - Discriminating Workup Selection (Information Gain / Entropy Reduction)
2. Thang điểm lâm sàng Đa chuyên khoa (ScoringRegistry & IScoringStrategy):
   - NEWS2 (Toàn diện nội trú & Phân tầng phản ứng leo thang)
   - HEART (Đau ngực & Hội chứng vành cấp)
   - Wells PE (Thuyên tắc phổi)
   - BISAP (Viêm tụy cấp)
   - Glasgow-Blatchford (Xuất huyết tiêu hóa trên)
   - KDIGO AKI (Tổn thương thận cấp)
   - Morse Fall & Braden (Chăm sóc Điều dưỡng)
3. Tích hợp trọn vẹn vào TurnEngine và DiagnosticAgent.
"""
import pytest
from core.clinical_domains.doctor.bayesian_ddx import (
    BayesianDDxEngine,
    bayesian_ddx_engine,
    DEFAULT_LR_CATALOGUE,
    MUST_NOT_MISS_ICDS,
)
from core.clinical_domains.scoring_registry import (
    scoring_registry,
    NEWS2Strategy,
    HEARTStrategy,
    WellsPEStrategy,
    BISAPStrategy,
    GlasgowBlatchfordStrategy,
    KDIGOAKIStrategy,
    MorseFallStrategy,
    BradenStrategy,
)
from core.domain.encounter import Encounter, VitalSigns
from core.agents.turn_engine import ClinicalTurnEngine, CLSEvent


# =========================================================================
# 1. Bayesian DDx Engine Unit Tests
# =========================================================================

def test_bayesian_ddx_sppin_and_snnout():
    """Kiểm tra nguyên lý SpPIn (Troponin cao khẳng định STEMI) và SnNOut (D-Dimer âm tính loại trừ PE)."""
    engine = BayesianDDxEngine()

    candidates = [
        {"icd10": "I21.9", "condition_name_vi": "Nhồi máu cơ tim cấp"},
        {"icd10": "I26.9", "condition_name_vi": "Thuyên tắc phổi cấp"},
        {"icd10": "J18.9", "condition_name_vi": "Viêm phổi mắc phải cộng đồng"},
    ]

    # Ca 1: Bệnh nhân đau ngực, vã mồ hôi, Troponin tăng rất cao >= 5x ULN
    res_stemi = engine.compute_posteriors(
        candidate_conditions=candidates,
        positive_findings=["symp-crushing-chest-pain", "symp-diaphoresis"],
        lab_findings={"lab_troponin_high_5x": True},
    )

    stemi_cand = res_stemi.get_candidate("I21.9")
    assert stemi_cand is not None
    # Troponin LR+ = 25.0 đẩy xác suất hậu nghiệm lên rất cao
    assert stemi_cand.posterior_probability >= 0.70
    assert any(e.is_rule_in for e in stemi_cand.evidence_chain)
    assert res_stemi.top_diagnosis.icd10 == "I21.9"

    # Ca 2: Bệnh nhân khó thở nhưng D-Dimer âm tính (SnNOut NPV > 98%)
    res_pe_rule_out = engine.compute_posteriors(
        candidate_conditions=candidates,
        positive_findings=["symp-dyspnea-hypoxemia"],
        lab_findings={"lab_ddimer_negative": True},
    )

    pe_cand = res_pe_rule_out.get_candidate("I26.9")
    assert pe_cand is not None
    # D-Dimer âm tính với LR- = 0.05 kích hoạt Rule-Out
    assert pe_cand.rule_out_satisfied is True
    assert pe_cand.posterior_probability <= 0.10


def test_bayesian_must_not_miss_safety_pinning():
    """Kiểm tra bệnh cấp cứu tối khẩn không bị ép xuống 0 khi chưa có xét nghiệm loại trừ."""
    engine = BayesianDDxEngine(floor_must_not_miss=0.05)

    candidates = [
        {"icd10": "J93.9", "condition_name_vi": "Tràn khí màng phổi tự phát", "must_not_miss": True},
        {"icd10": "J18.9", "condition_name_vi": "Viêm phổi", "prior_probability": 0.50},
    ]

    # Bệnh nhân chỉ có sốt và ho, không có dấu hiệu ngực rõ ràng cho tràn khí màng phổi
    res = engine.compute_posteriors(
        candidate_conditions=candidates,
        positive_findings=["symp-fever", "symp-productive-cough"],
    )

    ptx_cand = res.get_candidate("J93.9")
    assert ptx_cand is not None
    assert ptx_cand.is_must_not_miss is True
    # Chưa chụp X-quang hoặc CT để loại trừ tràn khí -> xác suất không được rớt dưới sàn 0.05
    assert ptx_cand.posterior_probability >= 0.04
    assert ptx_cand.rule_out_satisfied is False


def test_bayesian_discriminating_workup_selection():
    """Kiểm tra thuật toán chọn xét nghiệm phân tách (Information Gain)."""
    engine = BayesianDDxEngine()

    candidates = [
        {"icd10": "I21.9", "condition_name_vi": "Nhồi máu cơ tim", "prior_probability": 0.40},
        {"icd10": "I26.9", "condition_name_vi": "Thuyên tắc phổi", "prior_probability": 0.35},
        {"icd10": "K85.9", "condition_name_vi": "Viêm tụy cấp", "prior_probability": 0.25},
    ]

    state = engine.compute_posteriors(
        candidate_conditions=candidates,
        positive_findings=["symp-crushing-chest-pain", "symp-dyspnea-hypoxemia"],
    )

    available_tests = [
        {"code": "lab_troponin", "name": "Troponin T hs", "modality": "blood_lab"},
        {"code": "lab_ddimer", "name": "D-Dimer", "modality": "blood_lab"},
        {"code": "lab_lipase", "name": "Lipase máu", "modality": "blood_lab"},
        {"code": "lab_glucose", "name": "Đường huyết", "modality": "blood_lab"},
    ]

    ranked = engine.select_discriminating_workups(state, available_tests, top_n=3)
    assert len(ranked) >= 2
    top_codes = [t["test_code"] for t in ranked]
    # Troponin và D-Dimer có khả năng phân tách cao nhất giữa I21.9 và I26.9
    assert "lab_troponin" in top_codes or "lab_ddimer" in top_codes
    assert ranked[0]["discriminating_power"] > 0


# =========================================================================
# 2. Multi-Specialty Scoring Registry Tests
# =========================================================================

def test_news2_strategy_normal_vs_critical():
    """Kiểm tra thang điểm NEWS2 phân tầng Low risk vs Critical (Báo động đỏ MET/ICU)."""
    strategy = NEWS2Strategy()

    # 1. Sinh hiệu bình thường
    vitals_normal = {"rr": 16, "spo2": 98, "sbp": 120, "hr": 72, "temp": 36.8, "avpu": "A"}
    res_normal = strategy.compute(vitals=vitals_normal)
    assert res_normal.score_value == 0.0
    assert res_normal.risk_tier == "LOW"

    # 2. Bệnh nhân có 1 chỉ số đơn lẻ đạt điểm 3 (SpO2 91% -> 3 điểm)
    vitals_single_three = {"rr": 18, "spo2": 91, "sbp": 125, "hr": 80, "temp": 37.0, "avpu": "A"}
    res_s3 = strategy.compute(vitals=vitals_single_three)
    assert res_s3.score_value == 3.0
    assert res_s3.risk_tier in ("LOW", "MODERATE")
    assert "Báo Điều dưỡng trưởng" in (res_s3.escalation_action or "")

    # 3. Bệnh nhân suy thoái sinh hiệu nguy kịch (NEWS2 >= 7)
    vitals_critical = {
        "rr": 28,      # 3 pts
        "spo2": 89,    # 3 pts
        "on_supplemental_oxygen": True,  # 2 pts
        "sbp": 85,     # 3 pts
        "hr": 135,     # 3 pts
        "temp": 39.2,  # 2 pts
        "avpu": "V",   # 3 pts
    }
    res_crit = strategy.compute(vitals=vitals_critical)
    assert res_crit.score_value >= 15.0
    assert res_crit.risk_tier == "CRITICAL"
    assert "BÁO ĐỘNG ĐỎ NỘI VIỆN" in (res_crit.escalation_action or "")


def test_heart_strategy_chest_pain_mace():
    """Kiểm tra thang điểm HEART cho bệnh nhân đau ngực cấp nghi nhồi máu cơ tim."""
    strategy = HEARTStrategy()

    # Ca nguy cơ cao: Tuổi 68 (2đ), Bệnh sử rất nghi ngờ (2đ), ECG ST chênh (2đ), 3 yếu tố nguy cơ (2đ), Troponin tăng (2đ)
    ctx_high = {
        "age": 68,
        "history_suspicion": 2,
        "ecg_finding": "st_elevation",
        "cardiac_risk_factors_count": 3,
        "troponin_status": "high_3x",
    }
    res_high = strategy.compute(vitals={}, context=ctx_high)
    assert res_high.score_value >= 8.0
    assert res_high.risk_tier == "CRITICAL"
    assert "CCU" in res_high.recommendation_vi or "can thiệp" in res_high.recommendation_vi

    # Ca nguy cơ thấp: Tuổi 30, ECG bình thường, không yếu tố nguy cơ
    ctx_low = {
        "age": 30,
        "history_suspicion": 0,
        "ecg_finding": "normal",
        "cardiac_risk_factors_count": 0,
        "troponin_status": "normal",
    }
    res_low = strategy.compute(vitals={}, context=ctx_low)
    assert res_low.score_value <= 3.0
    assert res_low.risk_tier == "LOW"


def test_wells_pe_strategy():
    """Kiểm tra thang điểm Wells phân tầng thuyên tắc mạch phổi cấp."""
    strategy = WellsPEStrategy()

    # Ca PE Likely: Dấu hiệu DVT (+3.0) + PE là số 1 (+3.0) + Nhịp tim 110 (+1.5) = 7.5 > 4.0
    res_likely = strategy.compute(
        vitals={"hr": 110},
        context={"dvt_signs": True, "pe_most_likely": True}
    )
    assert res_likely.score_value >= 7.0
    assert res_likely.risk_tier == "HIGH"
    assert "CTPA" in res_likely.recommendation_vi

    # Ca PE Unlikely: Điểm <= 4.0
    res_unlikely = strategy.compute(
        vitals={"hr": 78},
        context={"dvt_signs": False, "pe_most_likely": False, "hemoptysis": True}
    )
    assert res_unlikely.score_value <= 4.0
    assert res_unlikely.risk_tier == "LOW"
    assert "D-Dimer" in res_unlikely.recommendation_vi


def test_bisap_pancreatitis_severity():
    """Kiểm tra thang điểm BISAP độ nặng viêm tụy cấp."""
    strategy = BISAPStrategy()

    # Ca nặng: BUN cao (+1), Lú lẫn (+1), SIRS (+1), Tuổi 65 (+1) -> 4/5
    res = strategy.compute(
        vitals={"gcs": 14},
        labs={"bun": 12.5},
        context={"age": 65, "sirs_positive": True, "pleural_effusion": False}
    )
    assert res.score_value >= 4.0
    assert res.risk_tier == "CRITICAL"
    assert "ICU" in res.recommendation_vi


def test_glasgow_blatchford_gi_bleeding():
    """Kiểm tra thang điểm Glasgow-Blatchford xuất huyết tiêu hóa."""
    strategy = GlasgowBlatchfordStrategy()

    # Ca xuất huyết nặng: Ure 15 mmol/L (+4), Hb 85 g/L (+6), SBP 85 (+3), HR 115 (+1), Phân đen (+1)
    res = strategy.compute(
        vitals={"sbp": 85, "hr": 115},
        labs={"ure": 15.0, "hb": 85.0},
        context={"melena": True, "is_male": True}
    )
    assert res.score_value >= 15.0
    assert res.risk_tier == "CRITICAL"
    assert "cấp cứu" in res.recommendation_vi.lower()


def test_kdigo_aki_staging():
    """Kiểm tra phân độ tổn thương thận cấp KDIGO (Stage 1, 2, 3)."""
    strategy = KDIGOAKIStrategy()

    # Giai đoạn 1: Creatinine tăng 1.6x nền
    res1 = strategy.compute(
        vitals={},
        labs={"creatinine": 160.0},
        context={"baseline_creatinine": 100.0}
    )
    assert res1.score_value == 1.0
    assert "Giai đoạn 1" in res1.interpretation_vi

    # Giai đoạn 3: Creatinine tăng 3.2x nền
    res3 = strategy.compute(
        vitals={},
        labs={"creatinine": 320.0},
        context={"baseline_creatinine": 100.0}
    )
    assert res3.score_value == 3.0
    assert "Giai đoạn 3" in res3.interpretation_vi


def test_nursing_morse_and_braden_scales():
    """Kiểm tra thang điểm Morse (Ngã) và Braden (Loét) cho Điều dưỡng nội trú."""
    morse = MorseFallStrategy()
    braden = BradenStrategy()

    # Morse: Có tiền sử té ngã (25đ) + Đường truyền tĩnh mạch (20đ) + Dáng đi yếu (10đ) = 55đ (Nguy cơ ngã cao >= 45)
    morse_res = morse.compute(
        vitals={},
        context={"history_of_falls_3m": True, "has_iv_access": True, "gait": "weak"}
    )
    assert morse_res.score_value >= 55.0
    assert morse_res.risk_tier == "HIGH"
    assert "vòng tay" in morse_res.recommendation_vi.lower() or "thanh chắn" in morse_res.recommendation_vi.lower()

    # Braden: Bệnh nhân nằm bất động, tri giác lơ mơ -> Điểm thấp (<= 9 nguy cơ loét rất cao)
    braden_res = braden.compute(
        vitals={},
        context={
            "braden_sensory": 1,
            "braden_moisture": 1,
            "braden_activity": 1,
            "braden_mobility": 1,
            "braden_nutrition": 2,
            "braden_friction": 1,
        }
    )
    assert braden_res.score_value <= 9.0
    assert braden_res.risk_tier == "CRITICAL"
    assert "đệm hơi" in braden_res.recommendation_vi.lower() or "lăn trở" in braden_res.recommendation_vi.lower()


# =========================================================================
# 3. TurnEngine Integration Test
# =========================================================================

def test_turn_engine_delivers_scoring_and_bayesian():
    """Kiểm tra TurnEngine trả về đầy đủ scoring_results và bayesian_belief_state."""
    engine = ClinicalTurnEngine()

    enc = Encounter(
        encounter_id="ENC-WAVE-B-01",
        patient_id="PAT-WAVE-B-01",
        patient_name="Trần Thị B",
        age=65,
        gender="female",
        vitals={
            "sbp": 135,
            "dbp": 85,
            "hr": 82,
            "rr": 18,
            "temp": 37.0,
            "spo2": 96,
        },
        symptoms=["symp-fever", "symp-productive-cough"],
        labs={"crp": 35.0, "wbc": 12.0},
    )

    event = CLSEvent(
        event_id="EVT-CLS-CRP-01",
        encounter_id=enc.encounter_id,
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="lab_crp_high",
        name="Định lượng CRP máu",
        value=50.0,
        unit="mg/L",
    )

    result = engine.process_cls_event(enc, event)

    assert result.status == "SUCCESS_COMMITTED"
    # Kiểm tra có danh sách thang điểm lâm sàng (ít nhất có NEWS2)
    assert len(result.scoring_results) > 0
    score_ids = [s["score_id"] for s in result.scoring_results]
    assert "NEWS2" in score_ids

    # Kiểm tra có trạng thái niềm tin Bayes
    assert result.bayesian_belief_state is not None
    assert "candidates" in result.bayesian_belief_state
