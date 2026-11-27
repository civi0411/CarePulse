"""
Domain Clinical Scoring Utilities (CURB-65, PSI).
Phần tính điểm lâm sàng bất biến cấp Domain, dùng chung cho Bác sĩ, Dược sĩ, Điều dưỡng
mà không gây phụ thuộc chéo giữa các clinical domains.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_CRITERIA_CACHE: Dict[str, Any] = {}


def configure_scoring_criteria(data: Dict[str, Any]) -> None:
    """Nạp tiêu chuẩn tính điểm từ tầng Infrastructure (giữ Domain thuần túy 0 I/O)."""
    global _CRITERIA_CACHE
    if isinstance(data, dict):
        _CRITERIA_CACHE = dict(data)


def _get_criteria() -> Dict[str, Any]:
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

