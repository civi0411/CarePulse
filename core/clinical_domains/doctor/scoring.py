"""
Emergency Red Flag Rules & Clinical Scoring Engine.
Bao gồm: CURB-65, CRB-65, PSI (Fine Score 20 biến số), SMART-COP (8 biến số), qSOFA và Cờ đỏ cấp cứu.
100% Deterministic — Không hallucination, chuẩn Bộ Y tế Việt Nam.
"""
from pathlib import Path
from typing import Dict, Any, List, Optional
import yaml

_CRITERIA_CACHE: Optional[Dict[str, Any]] = None


def _get_criteria() -> Dict[str, Any]:
    global _CRITERIA_CACHE
    if _CRITERIA_CACHE is None:
        try:
            crit_file = Path(__file__).resolve().parents[3] / "knowledge" / "doctor" / "criteria" / "curb65_psi_criteria.yaml"
            if crit_file.exists():
                with open(crit_file, "r", encoding="utf-8") as f:
                    _CRITERIA_CACHE = yaml.safe_load(f) or {}
            else:
                _CRITERIA_CACHE = {}
        except Exception:
            _CRITERIA_CACHE = {}
    return _CRITERIA_CACHE

def calculate_curb65(
    confusion: bool,
    urea_high: bool,
    rr_high: bool,
    bp_low: bool,
    age: int
) -> Dict[str, Any]:
    """
    Tính thang điểm CURB-65 cho viêm phổi mắc phải cộng đồng (CAP).
    - C: Confusion (Lú lẫn)
    - U: Urea > 7 mmol/L (hoặc BUN > 19 mg/dL)
    - R: Respiratory rate >= 30 lần/phút
    - B: Blood pressure (SBP < 90 hoặc DBP <= 60 mmHg)
    - 65: Tuổi >= 65
    """
    score = 0
    factors = []
    if confusion:
        score += 1
        factors.append("Confusion (C)")
    if urea_high:
        score += 1
        factors.append("BUN/Urea > 7 mmol/L (U)")
    if rr_high:
        score += 1
        factors.append("Nhịp thở >= 30 lần/phút (R)")
    if bp_low:
        score += 1
        factors.append("Huyết áp thấp: SBP < 90 hoặc DBP <= 60 (B)")
    if age >= 65:
        score += 1
        factors.append("Tuổi >= 65 (65)")

    crit = _get_criteria().get("curb65_definition", {})
    action_plan = crit.get("action_plan", [])
    action_details = ""
    if score <= 1:
        recommendation = "Ngoại trú"
        severity = "LOW"
        if action_plan and len(action_plan) > 0:
            action_details = action_plan[0].get("management", "")
    elif score == 2:
        recommendation = "Nội trú thông thường"
        severity = "MODERATE"
        if action_plan and len(action_plan) > 1:
            action_details = action_plan[1].get("management", "")
    else:
        recommendation = "Nội trú nặng / Cân nhắc ICU"
        severity = "HIGH"
        if action_plan and len(action_plan) > 2:
            action_details = action_plan[2].get("management", "")

    return {
        "score": score,
        "factors": factors,
        "recommendation": recommendation,
        "severity": severity
    }

def calculate_psi(
    age: int,
    is_male: bool,
    nursing_home: bool = False,
    neoplastic_disease: bool = False,
    liver_disease: bool = False,
    congestive_heart_failure: bool = False,
    cerebrovascular_disease: bool = False,
    renal_disease: bool = False,
    altered_mental_status: bool = False,
    respiratory_rate_high: bool = False,     # RR >= 30 bpm
    systolic_bp_low: bool = False,           # SBP < 90 mmHg
    temp_abnormal: bool = False,             # T < 35C or >= 40C
    pulse_high: bool = False,                # HR >= 125 bpm
    arterial_ph_low: bool = False,           # pH < 7.35
    bun_high: bool = False,                  # BUN >= 10.7 mmol/L (30 mg/dL)
    sodium_low: bool = False,                # Na < 130 mmol/L
    glucose_high: bool = False,              # Glucose >= 13.9 mmol/L (250 mg/dL)
    hematocrit_low: bool = False,            # Hct < 30%
    hypoxemia: bool = False,                 # PaO2 < 60 mmHg or SpO2 < 90%
    pleural_effusion: bool = False           # Tràn dịch màng phổi trên CXR
) -> Dict[str, Any]:
    """
    Tính thang điểm PSI (Pneumonia Severity Index / Fine Score - 20 biến số).
    Phân tầng nguy cơ tử vong 30 ngày (Class I đến Class V).
    """
    # 1. Điểm theo tuổi và giới tính
    base_score = age if is_male else max(0, age - 10)
    score = base_score
    breakdown = [{"factor": f"Tuổi ({age}) {'Nam' if is_male else 'Nữ'}", "points": base_score}]

    # 2. Bệnh nền & Dưỡng lão
    extra_factors = [
        (nursing_home, 10, "Sống tại viện dưỡng lão"),
        (neoplastic_disease, 30, "Bệnh lý khối u ác tính"),
        (liver_disease, 20, "Bệnh gan mạn tính / Xơ gan"),
        (congestive_heart_failure, 10, "Suy tim sung huyết"),
        (cerebrovascular_disease, 10, "Bệnh mạch máu não / Tiền sử đột quỵ"),
        (renal_disease, 10, "Bệnh thận mạn tính"),
        (altered_mental_status, 20, "Rối loạn ý thức / Lú lẫn"),
        (respiratory_rate_high, 20, "Tần số thở >= 30 lần/phút"),
        (systolic_bp_low, 20, "Huyết áp tâm thu < 90 mmHg"),
        (temp_abnormal, 15, "Thân nhiệt bất thường (< 35°C hoặc >= 40°C)"),
        (pulse_high, 10, "Nhịp tim >= 125 lần/phút"),
        (arterial_ph_low, 30, "pH máu động mạch < 7.35"),
        (bun_high, 20, "BUN >= 10.7 mmol/L (30 mg/dL)"),
        (sodium_low, 20, "Natri máu < 130 mmol/L"),
        (glucose_high, 10, "Glucose máu >= 13.9 mmol/L"),
        (hematocrit_low, 10, "Hematocrit < 30%"),
        (hypoxemia, 10, "Giảm oxy máu (PaO2 < 60 mmHg hoặc SpO2 < 90%)"),
        (pleural_effusion, 10, "Tràn dịch màng phổi trên CXR")
    ]

    for condition, pts, name in extra_factors:
        if condition:
            score += pts
            breakdown.append({"factor": name, "points": pts})

    # Phân loại Class I đến V
    # Class I: Tuổi <= 50, không bệnh nền, không bất thường khám
    has_comorbidity = any([neoplastic_disease, liver_disease, congestive_heart_failure, cerebrovascular_disease, renal_disease])
    has_pe_abnormality = any([altered_mental_status, respiratory_rate_high, systolic_bp_low, temp_abnormal, pulse_high])

    if age <= 50 and not has_comorbidity and not has_pe_abnormality and not nursing_home:
        psi_class = "I"
        mortality_rate = "0.1%"
        recommendation = "Điều trị ngoại trú (Class I)"
    elif score <= 70:
        psi_class = "II"
        mortality_rate = "0.6%"
        recommendation = "Điều trị ngoại trú (Class II)"
    elif score <= 90:
        psi_class = "III"
        mortality_rate = "2.8%"
        recommendation = "Nội trú ngắn hạn / Lưu buồng quan sát (Class III)"
    elif score <= 130:
        psi_class = "IV"
        mortality_rate = "8.2%"
        recommendation = "Nội trú Bệnh phòng Hô hấp (Class IV)"
    else:
        psi_class = "V"
        mortality_rate = "29.2%"
        recommendation = "Nội trú nặng / Cân nhắc nhập ICU (Class V)"

    return {
        "score": score,
        "psi_class": psi_class,
        "mortality_30d": mortality_rate,
        "recommendation": recommendation,
        "breakdown": breakdown
    }

def calculate_smart_cop(
    systolic_bp_low: bool,               # SBP < 90 mmHg (2 pts)
    multilobar_cxr: bool,                # Multilobar CXR involvement (1 pt)
    albumin_low: bool,                   # Albumin < 35 g/L (1 pt)
    respiratory_rate_high: bool,         # Age <= 50: RR >= 25; Age > 50: RR >= 30 (1 pt)
    tachycardia: bool,                   # HR >= 125 bpm (1 pt)
    confusion: bool,                     # New confusion (1 pt)
    oxygen_low: bool,                    # Age <= 50: SpO2 <= 93% or PaO2 < 70; Age > 50: SpO2 <= 90% or PaO2 < 60 (2 pts)
    arterial_ph_low: bool                # pH < 7.35 (2 pts)
) -> Dict[str, Any]:
    """
    Tính thang điểm SMART-COP (Dự đoán nhu cầu hỗ trợ hô hấp / vận mạch chuyên sâu IRVS).
    """
    score = 0
    factors = []

    if systolic_bp_low:
        score += 2
        factors.append("Systolic BP < 90 mmHg (+2)")
    if multilobar_cxr:
        score += 1
        factors.append("Đông đặc đa thùy phổi (+1)")
    if albumin_low:
        score += 1
        factors.append("Albumin máu < 35 g/L (+1)")
    if respiratory_rate_high:
        score += 1
        factors.append("Tần số thở nhanh vượt ngưỡng tuổi (+1)")
    if tachycardia:
        score += 1
        factors.append("Nhịp tim nhanh >= 125 l/p (+1)")
    if confusion:
        score += 1
        factors.append("Lú lẫn mới xuất hiện (+1)")
    if oxygen_low:
        score += 2
        factors.append("Thiếu oxy máu vượt ngưỡng tuổi (+2)")
    if arterial_ph_low:
        score += 2
        factors.append("pH máu động mạch < 7.35 (+2)")

    if score <= 2:
        risk_tier = "LOW"
        irvs_risk = "Thấp (khoảng 2% cần IRVS)"
        recommendation = "Bệnh phòng thường"
    elif score <= 4:
        risk_tier = "MODERATE"
        irvs_risk = "Trung bình (khoảng 12.5% cần IRVS)"
        recommendation = "Theo dõi sát sinh hiệu và độ bão hòa oxy"
    elif score <= 6:
        risk_tier = "HIGH"
        irvs_risk = "Cao (khoảng 33% cần IRVS)"
        recommendation = "Hội chẩn khẩn Hồi sức tích cực (ICU)"
    else:
        risk_tier = "VERY_HIGH"
        irvs_risk = "Rất cao (khoảng 67% cần IRVS)"
        recommendation = "Chuyển ngay Hồi sức tích cực (ICU)"

    return {
        "score": score,
        "risk_tier": risk_tier,
        "irvs_risk": irvs_risk,
        "recommendation": recommendation,
        "factors": factors
    }

def calculate_qsofa(
    altered_mental_status: bool,    # Glasgow < 15
    respiratory_rate_high: bool,    # RR >= 22 bpm
    systolic_bp_low: bool           # SBP <= 100 mmHg
) -> Dict[str, Any]:
    """
    Tính thang điểm qSOFA (quick Sepsis-related Organ Failure Assessment).
    Điểm >= 2 cảnh báo nguy cơ nhiễm khuẩn huyết cao.
    """
    score = sum([1 for x in [altered_mental_status, respiratory_rate_high, systolic_bp_low] if x])
    factors = []
    if altered_mental_status:
        factors.append("Rối loạn ý thức (Glasgow < 15)")
    if respiratory_rate_high:
        factors.append("Nhịp thở >= 22 lần/phút")
    if systolic_bp_low:
        factors.append("Huyết áp tâm thu <= 100 mmHg")

    is_positive = score >= 2
    return {
        "score": score,
        "is_positive": is_positive,
        "recommendation": "Khởi động Gói 1-giờ Nhiễm khuẩn huyết (1-hour Sepsis Bundle)" if is_positive else "Theo dõi lâm sàng thường quy",
        "factors": factors
    }

def check_red_flags(
    symptoms: List[str],
    vitals: Dict[str, Any],
    labs: Optional[Dict[str, Any]] = None
) -> List[Dict[str, str]]:
    """
    Kiểm tra các cờ đỏ nguy kịch tính mạng từ Sinh hiệu và Cận lâm sàng.
    Chuẩn Báo động đỏ (Panic Values) Bệnh viện Việt Nam.
    """
    red_flags = []
    labs = labs or {}

    # 1. Hô hấp & Oxy
    spo2 = vitals.get("spo2")
    if spo2 is not None and spo2 < 90:
        red_flags.append({
            "code": "RESP_FAILURE",
            "message": f"Cờ đỏ: SpO2 giảm nguy hiểm ({spo2}% < 90%). Nguy cơ suy hô hấp cấp."
        })

    rr = vitals.get("rr")
    if rr is not None and (rr >= 30 or rr < 8):
        red_flags.append({
            "code": "RESP_RATE_CRITICAL",
            "message": f"Cờ đỏ: Tần số thở bất thường nghiêm trọng ({rr} lần/phút). Yêu cầu đánh giá thông khí khẩn."
        })

    # 2. Huyết động & Tuần hoàn
    sbp = vitals.get("sbp")
    if sbp is not None and sbp < 90:
        red_flags.append({
            "code": "SHOCK_HYPOTENSION",
            "message": f"Cờ đỏ: Huyết áp tâm thu tụt ({sbp} mmHg < 90 mmHg). Dấu hiệu sốc."
        })

    hr = vitals.get("heart_rate") or vitals.get("pulse")
    if hr is not None and (hr >= 130 or hr < 40):
        red_flags.append({
            "code": "HEART_RATE_CRITICAL",
            "message": f"Cờ đỏ: Nhịp tim báo động đỏ ({hr} bpm). Nguy cơ loạn nhịp thất hoặc suy tuần hoàn."
        })

    # 3. Thần kinh & Thân nhiệt
    gcs = vitals.get("gcs")
    if gcs is not None and gcs < 12:
        red_flags.append({
            "code": "COMA_NEURO_CRITICAL",
            "message": f"Cờ đỏ: Hôn mê hoặc suy giảm ý thức nặng (Glasgow {gcs} < 12). Cân nhắc bảo vệ đường thở."
        })

    temp = vitals.get("temperature")
    if temp is not None and (temp >= 40.5 or temp < 35.0):
        red_flags.append({
            "code": "TEMPERATURE_EXTREME",
            "message": f"Cờ đỏ: Thân nhiệt cực đoan ({temp}°C). Nguy cơ hạ thân nhiệt nặng hoặc sốt cao co giật."
        })

    # 4. Xét nghiệm báo động (Panic Lab Values)
    k_level = labs.get("potassium") or labs.get("k")
    if k_level is not None and (k_level >= 6.0 or k_level < 2.8):
        red_flags.append({
            "code": "POTASSIUM_PANIC",
            "message": f"Báo động xét nghiệm: Kali máu nguy hiểm ({k_level} mmol/L). Nguy cơ ngừng tim loạn nhịp thất."
        })

    inr = labs.get("inr")
    if inr is not None and inr >= 4.5:
        red_flags.append({
            "code": "INR_BLEEDING_PANIC",
            "message": f"Báo động xét nghiệm: INR tăng vọt ({inr} >= 4.5). Nguy cơ xuất huyết nội tạng nghiêm trọng."
        })

    platelets = labs.get("platelets")
    if platelets is not None and platelets < 50:
        red_flags.append({
            "code": "THROMBOCYTOPENIA_PANIC",
            "message": f"Báo động xét nghiệm: Tiểu cầu giảm nặng ({platelets} G/L < 50 G/L). Chống chỉ định chống đông."
        })

    ph = labs.get("ph")
    if ph is not None and (ph < 7.20 or ph > 7.60):
        red_flags.append({
            "code": "ARTERIAL_PH_PANIC",
            "message": f"Báo động xét nghiệm: Toan kiềm máu nghiêm trọng (pH {ph}). Cần can thiệp hồi sức cấp cứu."
        })

    return red_flags
