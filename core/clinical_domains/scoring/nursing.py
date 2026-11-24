"""Nursing Inpatient Assessment Scoring Strategies (Morse Fall, Braden)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from core.clinical_domains.scoring.base import ClinicalScoreResult, IScoringStrategy

class MorseFallStrategy(IScoringStrategy):
    """Thang điểm Nguy cơ Ngã Morse (Morse Fall Scale - Điều dưỡng)."""

    @property
    def score_id(self) -> str:
        return "MORSE_FALL"

    @property
    def name_vi(self) -> str:
        return "Thang điểm Nguy cơ Ngã Morse (Morse Fall Scale)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return []  # Áp dụng cho mọi bệnh nhân nội trú

    @property
    def applicable_roles(self) -> List[str]:
        return ["nurse"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        score = 0
        breakdown = []

        # 1. Tiền sử té ngã trong 3 tháng qua (0 hoặc 25)
        if ctx.get("history_of_falls_3m"):
            score += 25
            breakdown.append({"item": "Có tiền sử té ngã trong vòng 3 tháng qua", "points": 25})

        # 2. Chẩn đoán phụ kèm theo (>= 2 bệnh lý) (0 hoặc 15)
        if ctx.get("secondary_diagnoses_count", 0) >= 2 or ctx.get("has_secondary_diagnosis"):
            score += 15
            breakdown.append({"item": "Có từ 2 chẩn đoán bệnh lý trở lên", "points": 15})

        # 3. Hỗ trợ đi lại (0, 15, hoặc 30)
        walking_aid = str(ctx.get("walking_aid") or "none").lower()
        if "furniture" in walking_aid or "clutch" in walking_aid:
            score += 30
            breakdown.append({"item": "Tựa vào đồ vật/tường khi di chuyển", "points": 30})
        elif "crutches" in walking_aid or "cane" in walking_aid or "walker" in walking_aid:
            score += 15
            breakdown.append({"item": "Sử dụng nạng / gậy / khung tập đi", "points": 15})

        # 4. Đường truyền tĩnh mạch / Kim luồn (0 hoặc 20)
        if ctx.get("has_iv_access") or bool(vitals.get("on_iv")):
            score += 20
            breakdown.append({"item": "Đang có đường truyền tĩnh mạch hoặc kim luồn", "points": 20})

        # 5. Dáng đi (0, 10, hoặc 20)
        gait = str(ctx.get("gait") or "normal").lower()
        if "impaired" in gait or "weak" in gait:
            pts = 20 if "impaired" in gait else 10
            score += pts
            breakdown.append({"item": f"Dáng đi yếu/rối loạn ({gait})", "points": pts})

        # 6. Tình trạng tâm thần (0 hoặc 15)
        if ctx.get("overestimates_ability") or ctx.get("confused_mental_status"):
            score += 15
            breakdown.append({"item": "Quên hoặc đánh giá quá cao khả năng tự đi lại", "points": 15})

        if score >= 45:
            tier = "HIGH"
            interp = f"Điểm Morse: {score} — NGUY CƠ NGÃ CAO."
            recom = "Gắn biển cảnh báo nguy cơ ngã tại giường bệnh, đeo vòng tay nhận diện màu vàng, kéo 2 thanh chắn giường, hỗ trợ 100% khi đi lại."
        elif score >= 25:
            tier = "MODERATE"
            interp = f"Điểm Morse: {score} — NGUY CƠ NGÃ TRUNG BÌNH."
            recom = "Áp dụng biện pháp phòng ngừa ngã chuẩn: Hướng dẫn chuông gọi điều dưỡng trong tầm tay, đèn ngủ bật sáng, dép chống trượt."
        else:
            tier = "LOW"
            interp = f"Điểm Morse: {score} — Nguy cơ ngã thấp."
            recom = "Chăm sóc điều dưỡng nội trú tiêu chuẩn."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            breakdown=breakdown,
            source_guideline="src-morse-fall-scale-2009",
            is_applicable=True,
        )


# =========================================================================
# 8. Braden Pressure Ulcer Strategy (Nursing Care)
# =========================================================================
class BradenStrategy(IScoringStrategy):
    """Thang điểm Braden đánh giá nguy cơ Loét do Tỳ đè (Điều dưỡng)."""

    @property
    def score_id(self) -> str:
        return "BRADEN"

    @property
    def name_vi(self) -> str:
        return "Thang điểm Đánh giá Nguy cơ Loét do Tỳ đè Braden"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return []  # Áp dụng nội trú toàn diện

    @property
    def applicable_roles(self) -> List[str]:
        return ["nurse"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        # 6 thông số: Cảm giác (1-4), Độ ẩm da (1-4), Hoạt động (1-4), Vận động (1-4), Dinh dưỡng (1-4), Ma sát (1-3)
        sensory = int(ctx.get("braden_sensory", 4))
        moisture = int(ctx.get("braden_moisture", 4))
        activity = int(ctx.get("braden_activity", 4))
        mobility = int(ctx.get("braden_mobility", 4))
        nutrition = int(ctx.get("braden_nutrition", 4))
        friction = int(ctx.get("braden_friction", 3))

        total_score = sensory + moisture + activity + mobility + nutrition + friction
        breakdown = [
            {"parameter": "Tri giác & Cảm giác", "points": sensory},
            {"parameter": "Độ ẩm của da", "points": moisture},
            {"parameter": "Mức độ hoạt động", "points": activity},
            {"parameter": "Khả năng di chuyển/thay đổi tư thế", "points": mobility},
            {"parameter": "Chế độ dinh dưỡng", "points": nutrition},
            {"parameter": "Ma sát và lực trượt", "points": friction},
        ]

        if total_score <= 9:
            tier = "CRITICAL"
            interp = f"Điểm Braden: {total_score}/23 — NGUY CƠ LOÉT CỰC KỲ CAO (Very High Risk)."
            recom = "Lăn trở bệnh nhân mỗi 2 giờ, sử dụng đệm hơi chống loét luân chuyển áp lực, giữ da khô sạch, xoa bóp vùng tỳ đè."
        elif total_score <= 12:
            tier = "HIGH"
            interp = f"Điểm Braden: {total_score}/23 — Nguy cơ loét CAO (High Risk)."
            recom = "Lăn trở mỗi 2-3 giờ, kê gối mềm giảm áp tại gót chân và vùng cùng cụt, bổ sung đạm dinh dưỡng."
        elif total_score <= 14:
            tier = "MODERATE"
            interp = f"Điểm Braden: {total_score}/23 — Nguy cơ loét TRUNG BÌNH (Moderate Risk)."
            recom = "Áp dụng lịch lăn trở định kỳ, kiểm tra da hằng ngày tại các vị trí tỳ đè."
        elif total_score <= 18:
            tier = "MODERATE"
            interp = f"Điểm Braden: {total_score}/23 — Nguy cơ loét nhẹ."
            recom = "Duy trì vệ sinh da và khuyến khích vận động sớm."
        else:
            tier = "LOW"
            interp = f"Điểm Braden: {total_score}/23 — Không có nguy cơ loét."
            recom = "Chăm sóc da tiêu chuẩn."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(total_score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            breakdown=breakdown,
            source_guideline="src-braden-scale-1987",
            is_applicable=True,
        )


# =========================================================================
# 9. CURB-65 Wrapper Strategy
# =========================================================================
