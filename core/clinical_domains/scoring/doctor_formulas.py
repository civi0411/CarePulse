"""
Emergency Red Flag Rules & Clinical Scoring Engine.
Bao gồm: CURB-65, CRB-65, PSI (Fine Score 20 biến số), SMART-COP (8 biến số), qSOFA và Cờ đỏ cấp cứu.
100% Deterministic — Không hallucination, chuẩn Bộ Y tế Việt Nam.
"""
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import yaml

from core.domain.scoring import calculate_curb65

logger = logging.getLogger(__name__)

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
        except Exception as e:
            logger.debug("Failed loading criteria: %s", e)
            _CRITERIA_CACHE = {}
    return _CRITERIA_CACHE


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
    labs: Optional[Dict[str, Any]] = None,
    is_pregnant: bool = False
) -> List[Dict[str, str]]:
    """
    Kiểm tra các cờ đỏ nguy kịch tính mạng từ Sinh hiệu và Cận lâm sàng.
    Chuẩn Báo động đỏ (Panic Values) Bệnh viện Việt Nam & An toàn Sản khoa.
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

    rr = vitals.get("rr") or vitals.get("respiratory_rate")
    if rr is not None and (rr >= 30 or rr < 8):
        red_flags.append({
            "code": "RESP_RATE_CRITICAL",
            "message": f"Cờ đỏ: Tần số thở bất thường nghiêm trọng ({rr} lần/phút). Yêu cầu đánh giá thông khí khẩn."
        })

    # 2. Huyết động & Tuần hoàn
    sbp = vitals.get("sbp") or vitals.get("systolic_bp")
    if sbp is not None and sbp < 90:
        red_flags.append({
            "code": "SHOCK_HYPOTENSION",
            "message": f"Cờ đỏ: Huyết áp tâm thu tụt ({sbp} mmHg < 90 mmHg). Dấu hiệu sốc."
        })

    hr = vitals.get("heart_rate") or vitals.get("hr") or vitals.get("pulse")
    if hr is not None and (hr >= 130 or hr < 40):
        red_flags.append({
            "code": "HEART_RATE_CRITICAL",
            "message": f"Cờ đỏ: Nhịp tim báo động đỏ ({hr} bpm). Nguy cơ loạn nhịp thất hoặc suy tuần hoàn."
        })

    # 2b. Chỉ số sốc Shock Index (SI = HR / SBP)
    if sbp is not None and hr is not None and float(sbp) > 0:
        si_res = calculate_shock_index(float(hr), float(sbp))
        if si_res.get("status") in ("SEVERE_SHOCK", "IMPENDING_SHOCK"):
            red_flags.append({
                "code": "SHOCK_INDEX_CRITICAL" if si_res["status"] == "SEVERE_SHOCK" else "SHOCK_INDEX_WARNING",
                "message": f"Cờ đỏ: {si_res['message']}",
                "shock_index": si_res.get("si"),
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

    # 5. Cờ đỏ Chuyên biệt Sản khoa & Thận thai kỳ
    if is_pregnant:
        sbp_val = vitals.get("sbp") or vitals.get("systolic_bp")
        dbp_val = vitals.get("dbp") or vitals.get("diastolic_bp")
        if (sbp_val is not None and sbp_val >= 140) or (dbp_val is not None and dbp_val >= 90):
            red_flags.append({
                "code": "OBSTETRIC_HYPERTENSION_ALERT",
                "message": f"Cảnh báo Tiền sản giật: Huyết áp cao ở thai phụ ({sbp_val or '?'}/{dbp_val or '?'} mmHg >= 140/90 mmHg). Cần tầm soát khẩn cấp Tiền sản giật (Protein niệu, Men gan, Tiểu cầu)."
            })

        creat = labs.get("creatinine") or labs.get("creat")
        if creat is not None and creat >= 80.0:
            red_flags.append({
                "code": "OBSTETRIC_CREATININE_ELEVATED",
                "message": f"Cảnh báo Suy thận thai kỳ: Creatinine máu tăng ở thai phụ ({creat} µmol/L >= 80 µmol/L). Lưu ý: Công thức eGFR CKD-EPI không áp dụng cho thai kỳ do thay đổi huyết động sinh lý."
            })

    return red_flags


def calculate_egfr_ckd_epi(
    creatinine_umol_l: float,
    age: int,
    is_male: bool,
    is_pregnant: bool = False,
) -> Dict[str, Any]:
    """
    Tính mức lọc cầu thận ước tính eGFR theo phương trình CKD-EPI 2021 (Refit without race).
    Đặc biệt: Nếu bệnh nhân mang thai (is_pregnant == True), trả về cảnh báo lâm sàng
    rằng công thức CKD-EPI không hợp lệ trong thai kỳ do hiện tượng tăng lọc sinh lý.
    """
    if is_pregnant:
        is_impaired = creatinine_umol_l >= 80.0
        return {
            "egfr": None,
            "is_valid": False,
            "is_pregnant": True,
            "warning": (
                "Công thức eGFR CKD-EPI KHÔNG ÁP DỤNG cho phụ nữ mang thai do thay đổi huyết động học thai kỳ. "
                "Đánh giá chức năng thận dựa trên Creatinine huyết thanh thực tế (bình thường thai kỳ: 40-65 µmol/L; "
                f">= 80 µmol/L là bất thường/suy thận thai kỳ) hoặc thu thập nước tiểu 24 giờ."
            ),
            "is_renal_impaired": is_impaired,
            "clinical_advice": "Hội chẩn Chuyên khoa Sản - Thận và kiểm tra Protein niệu định lượng." if is_impaired else "Chức năng thận thai kỳ trong giới hạn sinh lý.",
        }

    scr_mg_dl = creatinine_umol_l / 88.4 if creatinine_umol_l > 15 else creatinine_umol_l

    kappa = 0.9 if is_male else 0.7
    alpha = -0.302 if is_male else -0.241
    gender_factor = 1.0 if is_male else 1.012

    ratio = scr_mg_dl / kappa
    egfr = 142 * (min(ratio, 1.0) ** alpha) * (max(ratio, 1.0) ** -1.200) * (0.9938 ** age) * gender_factor
    egfr = round(egfr, 1)

    stage = "G1 (Bình thường hoặc cao)"
    if egfr < 15:
        stage = "G5 (Suy thận giai đoạn cuối)"
    elif egfr < 30:
        stage = "G4 (Suy thận nặng)"
    elif egfr < 60:
        stage = "G3 (Suy thận trung bình)"
    elif egfr < 90:
        stage = "G2 (Giảm nhẹ)"

    return {
        "egfr": egfr,
        "is_valid": True,
        "is_pregnant": False,
        "stage": stage,
        "is_renal_impaired": egfr < 60.0,
        "warning": None,
    }


def calculate_cockcroft_gault_crcl(
    creatinine_umol_l: float,
    age: int,
    weight_kg: float,
    is_male: bool,
    height_cm: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Tính độ thanh thải Creatinine ước tính theo phương trình Cockcroft-Gault (CrCl).
    Tiêu chuẩn vàng bắt buộc của FDA & Dược thư Quốc gia Việt Nam trong hiệu chỉnh liều thuốc kháng sinh & tim mạch.
    Công thức:
      CrCl (mL/phút) = [(140 - Tuổi) * Cân nặng (kg)] / [72 * SCr (mg/dL)] * (0.85 nếu là Nữ)
      Với SCr (mg/dL) = SCr (µmol/L) / 88.4
    """
    if age <= 0 or weight_kg <= 0 or creatinine_umol_l <= 0:
        return {"crcl": None, "is_valid": False, "warning": "Thông số tuổi, cân nặng hoặc creatinine không hợp lệ"}

    scr_mg_dl = creatinine_umol_l / 88.4 if creatinine_umol_l > 15 else creatinine_umol_l
    if scr_mg_dl <= 0:
        return {"crcl": None, "is_valid": False, "warning": "Nồng độ Creatinine không hợp lệ"}

    # Tính cân nặng lý tưởng (Ideal Body Weight - IBW) nếu có chiều cao
    ibw = None
    actual_wt = float(weight_kg)
    wt_used = actual_wt
    if height_cm and height_cm > 100:
        ht_inches = height_cm / 2.54
        if ht_inches > 60:
            if is_male:
                ibw = 50.0 + 2.3 * (ht_inches - 60)
            else:
                ibw = 45.5 + 2.3 * (ht_inches - 60)
            # Nếu béo phì (Actual Weight > 120% IBW), dùng Cân nặng hiệu chỉnh (Adjusted Body Weight - ABW)
            if actual_wt > 1.2 * ibw:
                wt_used = ibw + 0.4 * (actual_wt - ibw)

    crcl_raw = ((140.0 - float(age)) * wt_used) / (72.0 * scr_mg_dl)
    if not is_male:
        crcl_raw *= 0.85

    crcl = round(crcl_raw, 1)

    stage = "Bình thường (>= 90 mL/phút)"
    if crcl < 15:
        stage = "Suy thận nặng / giai đoạn cuối (< 15 mL/phút)"
    elif crcl < 30:
        stage = "Suy thận nặng (15 - 29 mL/phút)"
    elif crcl < 60:
        stage = "Suy thận trung bình (30 - 59 mL/phút)"
    elif crcl < 90:
        stage = "Giảm nhẹ (60 - 89 mL/phút)"

    return {
        "crcl": crcl,
        "is_valid": True,
        "stage": stage,
        "is_renal_impaired": crcl < 60.0,
        "requires_dose_adjustment": crcl < 50.0,
        "weight_used_kg": round(wt_used, 1),
        "ibw_kg": round(ibw, 1) if ibw else None,
        "warning": None,
    }


def calculate_shock_index(hr: float, sbp: float) -> Dict[str, Any]:
    """
    Tính chỉ số sốc (Shock Index - SI = HR / SBP).
    Giá trị sinh lý bình thường: 0.5 - 0.7.
    - SI >= 0.9: Nghi ngờ sốc tiềm tàng (Occult / Impending Shock) ngay cả khi SBP chưa tụt < 90 mmHg.
    - SI >= 1.2: Sốc nặng tiến triển (Severe Decompensated Shock), nguy cơ suy sụp tuần hoàn và tử vong cao.
    Căn cứ: Hướng dẫn Hồi sức cấp cứu & Surviving Sepsis Campaign.
    """
    if sbp <= 0:
        return {"si": None, "status": "INVALID", "warning": "Huyết áp tâm thu không hợp lệ"}
    si = round(float(hr) / float(sbp), 2)
    if si >= 1.2:
        return {
            "si": si,
            "status": "SEVERE_SHOCK",
            "severity": "CRITICAL",
            "message": f"Shock Index = {si:.2f} (>= 1.2): Sốc nặng tiến triển! Nguy cơ suy tuần hoàn cấp và tử vong cao.",
            "action": "Kích hoạt hồi sức sốc khẩn cấp, thiết lập 2 đường truyền lớn, đo Lactate máu động mạch và chuẩn bị vận mạch.",
        }
    elif si >= 0.9:
        return {
            "si": si,
            "status": "IMPENDING_SHOCK",
            "severity": "WARNING",
            "message": f"Shock Index = {si:.2f} (>= 0.9): Cảnh báo sốc tiềm tàng dù SBP có thể chưa tụt < 90 mmHg.",
            "action": "Theo dõi sát sinh hiệu mỗi 15-30 phút, bù dịch sớm nếu có chỉ định, tầm soát ổ nhiễm trùng hoặc xuất huyết.",
        }
    else:
        return {
            "si": si,
            "status": "NORMAL",
            "severity": "NORMAL",
            "message": f"Shock Index = {si:.2f}: Huyết động trong giới hạn ổn định.",
            "action": None,
        }

