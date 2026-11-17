"""
Emergency Red Flag Rules & Clinical Scoring Engine (CURB-65, NEWS-2).
100% Deterministic.
"""
from typing import Dict, Any, List

def calculate_curb65(confusion: bool, urea_high: bool, rr_high: bool, bp_low: bool, age: int) -> Dict[str, Any]:
    """Tính thang điểm CURB-65 cho viêm phổi cộng đồng."""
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

    recommendation = "Ngoại trú" if score <= 1 else ("Nội trú thông thường" if score == 2 else "Nội trú nặng / Cân nhắc ICU")
    return {
        "score": score,
        "factors": factors,
        "recommendation": recommendation,
        "severity": "LOW" if score <= 1 else ("MODERATE" if score == 2 else "HIGH")
    }

def check_red_flags(symptoms: List[str], vitals: Dict[str, Any]) -> List[Dict[str, str]]:
    """Kiểm tra các cờ đỏ nguy kịch tính mạng."""
    red_flags = []
    spo2 = vitals.get("spo2")
    if spo2 is not None and spo2 < 90:
        red_flags.append({
            "code": "RESP_FAILURE",
            "message": "Cờ đỏ: SpO2 < 90%. Nguy cơ suy hô hấp cấp."
        })
    
    sbp = vitals.get("sbp")
    if sbp is not None and sbp < 90:
        red_flags.append({
            "code": "SHOCK_HYPOTENSION",
            "message": "Cờ đỏ: Huyết áp tâm thu < 90 mmHg. Dấu hiệu sốc."
        })

    return red_flags

