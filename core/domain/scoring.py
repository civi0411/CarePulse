"""
Domain Clinical Scoring Utilities (CURB-65, PSI).
Phần tính điểm lâm sàng bất biến cấp Domain, dùng chung cho Bác sĩ, Dược sĩ, Điều dưỡng
mà không gây phụ thuộc chéo giữa các clinical domains.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

logger = logging.getLogger(__name__)

_CRITERIA_CACHE: Optional[Dict[str, Any]] = None


def _get_criteria() -> Dict[str, Any]:
    global _CRITERIA_CACHE
    if _CRITERIA_CACHE is None:
        try:
            crit_file = Path(__file__).resolve().parents[2] / "knowledge" / "doctor" / "criteria" / "curb65_psi_criteria.yaml"
            if crit_file.exists():
                with open(crit_file, "r", encoding="utf-8") as f:
                    _CRITERIA_CACHE = yaml.safe_load(f) or {}
            else:
                _CRITERIA_CACHE = {}
        except Exception as e:
            logger.debug("Failed loading criteria: %s", e)
            _CRITERIA_CACHE = {}
    return _CRITERIA_CACHE


def calculate_curb65(
    confusion: bool,
    urea_high: bool,
    rr_high: bool,
    bp_low: bool,
    age: int,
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
    if score <= 1:
        recommendation = "Ngoại trú"
        severity = "LOW"
    elif score == 2:
        recommendation = "Nội trú thông thường"
        severity = "MODERATE"
    else:
        recommendation = "Nội trú nặng / Cân nhắc ICU"
        severity = "HIGH"

    return {
        "score": score,
        "factors": factors,
        "recommendation": recommendation,
        "severity": severity,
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
    respiratory_rate_high: bool = False,
    systolic_bp_low: bool = False,
    temp_abnormal: bool = False,
    pulse_high: bool = False,
    arterial_ph_low: bool = False,
    bun_high: bool = False,
    sodium_low: bool = False,
    glucose_high: bool = False,
    hematocrit_low: bool = False,
    pao2_low: bool = False,
    pleural_effusion: bool = False,
) -> Dict[str, Any]:
    """Tính điểm chỉ số độ nặng viêm phổi Pneumonia Severity Index (PSI / Thang Fine)."""
    score = age if is_male else max(0, age - 10)
    factors = [f"Tuổi & Giới tính ({score} điểm)"]

    risk_map = [
        (nursing_home, 10, "Ở viện dưỡng lão"),
        (neoplastic_disease, 30, "Bệnh lý ác tính"),
        (liver_disease, 20, "Bệnh gan"),
        (congestive_heart_failure, 10, "Suy tim sung huyết"),
        (cerebrovascular_disease, 10, "Bệnh mạch máu não"),
        (renal_disease, 10, "Bệnh thận"),
        (altered_mental_status, 20, "Thay đổi ý thức"),
        (respiratory_rate_high, 20, "Thở nhanh (>=30 bpm)"),
        (systolic_bp_low, 20, "Hạ huyết áp (SBP < 90)"),
        (temp_abnormal, 15, "Nhiệt độ bất thường (<35 hoặc >=40)"),
        (pulse_high, 10, "Mạch nhanh (>=125 bpm)"),
        (arterial_ph_low, 30, "Toan máu (pH < 7.35)"),
        (bun_high, 20, "BUN cao (>=11 mmol/L)"),
        (sodium_low, 20, "Hạ Natri (<130 mEq/L)"),
        (glucose_high, 10, "Tăng Glucose (>=14 mmol/L)"),
        (hematocrit_low, 10, "Hct thấp (<30%)"),
        (pao2_low, 10, "Giảm oxy máu (PaO2 < 60 hoặc SaO2 < 90%)"),
        (pleural_effusion, 10, "Tràn dịch màng phổi"),
    ]

    for condition, pts, name in risk_map:
        if condition:
            score += pts
            factors.append(f"{name} (+{pts})")

    if score <= 70:
        risk_class = "Class II" if score > 50 else "Class I"
        recommendation = "Điều trị ngoại trú"
        mortality = "0.1% - 0.6%"
    elif score <= 90:
        risk_class = "Class III"
        recommendation = "Theo dõi nội trú ngắn hạn hoặc ngoại trú có kiểm soát"
        mortality = "0.9% - 2.8%"
    elif score <= 130:
        risk_class = "Class IV"
        recommendation = "Điều trị nội trú"
        mortality = "8.2% - 9.3%"
    else:
        risk_class = "Class V"
        recommendation = "Điều trị nội trú tại ICU"
        mortality = "27.0% - 31.1%"

    return {
        "score": score,
        "risk_class": risk_class,
        "recommendation": recommendation,
        "mortality_estimate": mortality,
        "factors": factors,
    }

