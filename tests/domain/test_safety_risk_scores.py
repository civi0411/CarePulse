"""
Tests for Clinical Scoring Engines & Red Flag Panic Value Detectors.
(CURB-65, PSI / Fine Score, SMART-COP, qSOFA, Panic Lab Values).
"""
import pytest
from core.clinical_domains.doctor.scoring import (
    calculate_curb65,
    calculate_psi,
    calculate_smart_cop,
    calculate_qsofa,
    check_red_flags
)

def test_curb65_golden_patient_an():
    """Nguyễn Văn An: Tuổi 68 (>=65), Urea 8.2 (>7), RR 26 (<30), BP 115/75 (bình thường), tỉnh táo -> CURB-65 = 2."""
    res = calculate_curb65(
        confusion=False,
        urea_high=True,
        rr_high=False,
        bp_low=False,
        age=68
    )
    assert res["score"] == 2
    assert res["severity"] == "MODERATE"
    assert "Nội trú" in res["recommendation"]
    assert "BUN/Urea > 7 mmol/L (U)" in res["factors"]
    assert "Tuổi >= 65 (65)" in res["factors"]

def test_curb65_severe_icu():
    """Bệnh nhân nặng: 75 tuổi, lú lẫn, thở 34 l/p, huyết áp 85/50, urea 12 -> CURB-65 = 5."""
    res = calculate_curb65(
        confusion=True,
        urea_high=True,
        rr_high=True,
        bp_low=True,
        age=75
    )
    assert res["score"] == 5
    assert res["severity"] == "HIGH"
    assert "ICU" in res["recommendation"]

def test_psi_class_i_young_healthy():
    """Bệnh nhân trẻ 35 tuổi, không bệnh nền, không bất thường khám -> PSI Class I."""
    res = calculate_psi(
        age=35,
        is_male=True
    )
    assert res["psi_class"] == "I"
    assert res["mortality_30d"] == "0.1%"
    assert "ngoại trú" in res["recommendation"].lower()

def test_psi_class_iv_golden_patient_an():
    """
    Nguyễn Văn An:
    - Tuổi 68, Nam (+68)
    - Suy tim sung huyết tiền sử (+10)
    - BUN 8.2 mmol/L (< 10.7 -> 0)
    - SpO2 91% (không < 90% -> 0)
    - Tổng điểm = 78 -> Class III (Nội trú ngắn hạn / Lưu buồng quan sát)
    Nếu thêm tràn dịch màng phổi (+10) và hạ natri 128 (+20) -> 108 điểm -> Class IV.
    """
    # Trường hợp cơ bản Nguyễn Văn An: 68 tuổi nam + suy tim (+10) = 78 điểm -> Class III
    res_base = calculate_psi(
        age=68,
        is_male=True,
        congestive_heart_failure=True
    )
    assert res_base["score"] == 78
    assert res_base["psi_class"] == "III"

    # Trường hợp trở nặng: thêm hạ natri máu (+20) và tràn dịch (+10) -> 108 điểm -> Class IV
    res_severe = calculate_psi(
        age=68,
        is_male=True,
        congestive_heart_failure=True,
        sodium_low=True,
        pleural_effusion=True
    )
    assert res_severe["score"] == 108
    assert res_severe["psi_class"] == "IV"
    assert "Nội trú Bệnh phòng Hô hấp" in res_severe["recommendation"]

def test_smart_cop_low_vs_high_risk():
    """Kiểm tra SMART-COP phân tầng nhu cầu hỗ trợ hô hấp / vận mạch."""
    # Điểm thấp
    low_res = calculate_smart_cop(
        systolic_bp_low=False,
        multilobar_cxr=False,
        albumin_low=False,
        respiratory_rate_high=False,
        tachycardia=False,
        confusion=False,
        oxygen_low=False,
        arterial_ph_low=False
    )
    assert low_res["score"] == 0
    assert low_res["risk_tier"] == "LOW"

    # Điểm cao: tụt áp SBP < 90 (+2), SpO2 thấp (+2), toan máu pH < 7.35 (+2) -> 6 điểm -> HIGH
    high_res = calculate_smart_cop(
        systolic_bp_low=True,
        multilobar_cxr=False,
        albumin_low=False,
        respiratory_rate_high=False,
        tachycardia=False,
        confusion=False,
        oxygen_low=True,
        arterial_ph_low=True
    )
    assert high_res["score"] == 6
    assert high_res["risk_tier"] == "HIGH"
    assert "ICU" in high_res["recommendation"]

def test_qsofa_screening():
    """Kiểm tra sàng lọc qSOFA nhiễm khuẩn huyết."""
    # 1 điểm: chỉ thở nhanh
    res_neg = calculate_qsofa(altered_mental_status=False, respiratory_rate_high=True, systolic_bp_low=False)
    assert res_neg["score"] == 1
    assert not res_neg["is_positive"]

    # 2 điểm: thở nhanh + tụt áp <= 100 -> Dương tính
    res_pos = calculate_qsofa(altered_mental_status=False, respiratory_rate_high=True, systolic_bp_low=True)
    assert res_pos["score"] == 2
    assert res_pos["is_positive"]
    assert "1-hour Sepsis Bundle" in res_pos["recommendation"]

def test_panic_lab_values_detection():
    """Kiểm tra phát hiện ngưỡng xét nghiệm báo động đỏ (Panic Lab Values)."""
    # Kali 6.2 mmol/L (nguy kịch) và INR 4.8 (nguy kịch)
    labs = {"potassium": 6.2, "inr": 4.8, "platelets": 45}
    vitals = {"spo2": 88, "sbp": 85}
    flags = check_red_flags(symptoms=["ho", "khó thở"], vitals=vitals, labs=labs)

    codes = [f["code"] for f in flags]
    assert "RESP_FAILURE" in codes
    assert "SHOCK_HYPOTENSION" in codes
    assert "POTASSIUM_PANIC" in codes
    assert "INR_BLEEDING_PANIC" in codes
    assert "THROMBOCYTOPENIA_PANIC" in codes

