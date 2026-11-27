"""Internal Medicine & Specialty Scoring Strategies."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from core.domain.scoring import calculate_curb65
from core.clinical_domains.scoring.base import ClinicalScoreResult, IScoringStrategy

class BISAPStrategy(IScoringStrategy):
    """Thang điểm BISAP đánh giá độ nặng Viêm tụy cấp tại giường."""

    @property
    def score_id(self) -> str:
        return "BISAP"

    @property
    def name_vi(self) -> str:
        return "Thang điểm BISAP (Độ nặng Viêm tụy cấp)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["K85"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        labs = labs or {}
        score = 0
        breakdown = []

        # B - BUN > 25 mg/dL (8.9 mmol/L)
        bun_raw = labs.get("ure") if labs.get("ure") is not None else labs.get("urea")
        is_mg_dl = False
        if bun_raw is None:
            bun_raw = labs.get("bun") if labs.get("bun") is not None else labs.get("blood_urea_nitrogen")
            unit_hint = str(labs.get("bun_unit") or ctx.get("bun_unit") or "").lower()
            if isinstance(bun_raw, dict):
                unit_hint = str(bun_raw.get("unit") or unit_hint).lower()
                bun_raw = bun_raw.get("value")
            if "mg" in unit_hint:
                is_mg_dl = True
        elif isinstance(bun_raw, dict):
            unit_hint = str(bun_raw.get("unit") or "").lower()
            is_mg_dl = "mg" in unit_hint
            bun_raw = bun_raw.get("value")
        if bun_raw is not None:
            bun_mmol = (float(bun_raw) / 2.8) if is_mg_dl else float(bun_raw)
            if bun_mmol > 8.9:
                score += 1
                breakdown.append({"item": f"BUN tăng cao ({bun_mmol:.1f} > 8.9 mmol/L)", "points": 1})

        # I - Impaired mental status (GCS < 15)
        gcs = vitals.get("gcs") or ctx.get("gcs")
        if gcs is not None and float(gcs) < 15:
            score += 1
            breakdown.append({"item": f"Ý thức suy giảm (GCS = {gcs} < 15)", "points": 1})

        # S - SIRS criteria (>= 2)
        sirs_met = ctx.get("sirs_count", 0) >= 2 or bool(ctx.get("sirs_positive"))
        if sirs_met:
            score += 1
            breakdown.append({"item": "Đáp ứng hội chứng viêm toàn thân (SIRS >= 2 tiêu chí)", "points": 1})

        # A - Age > 60
        age = ctx.get("age", 45)
        if age > 60:
            score += 1
            breakdown.append({"item": f"Tuổi cao ({age} > 60)", "points": 1})

        # P - Pleural effusion
        if ctx.get("pleural_effusion"):
            score += 1
            breakdown.append({"item": "Tràn dịch màng phổi trên chẩn đoán hình ảnh", "points": 1})

        if score >= 3:
            tier = "CRITICAL"
            interp = f"Điểm BISAP: {score}/5 — Viêm tụy cấp NẶNG, nguy cơ suy tạng và tử vong cao (15-22%)."
            recom = "Nhập Hồi sức tích cực (ICU), hồi sức dịch thể tích lớn có kiểm soát (Targeted Fluid Resuscitation), chụp CT ổ bụng có cản quang sau 72h."
        else:
            tier = "LOW"
            interp = f"Điểm BISAP: {score}/5 — Viêm tụy cấp THỂ NHẸ, nguy cơ biến chứng suy tạng thấp (< 2%)."
            recom = "Điều trị bệnh phòng nội khoa Tiêu hóa: Giảm đau, nhịn ăn tạm thời, truyền dịch duy trì cân bằng điện giải."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            breakdown=breakdown,
            source_guideline="src-acg-pancreatitis-2024",
            is_applicable=True,
        )


# =========================================================================
# 5. Glasgow-Blatchford Strategy (Upper GI Bleeding)
# =========================================================================
class GlasgowBlatchfordStrategy(IScoringStrategy):
    """Thang điểm Glasgow-Blatchford (GBS) cho Xuất huyết tiêu hóa trên."""

    @property
    def score_id(self) -> str:
        return "GLASGOW_BLATCHFORD"

    @property
    def name_vi(self) -> str:
        return "Thang điểm Glasgow-Blatchford (Xuất huyết tiêu hóa trên)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["K92", "K25", "K26", "K27", "K28", "I85"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        labs = labs or {}
        score = 0
        breakdown = []

        # 1. Urea / BUN (mmol/L)
        ure_raw = labs.get("ure") if labs.get("ure") is not None else labs.get("urea")
        is_mg_dl = False
        if ure_raw is None:
            ure_raw = labs.get("bun")
            unit_hint = str(labs.get("bun_unit") or ctx.get("bun_unit") or "").lower()
            if isinstance(ure_raw, dict):
                unit_hint = str(ure_raw.get("unit") or unit_hint).lower()
                ure_raw = ure_raw.get("value")
            if "mg" in unit_hint:
                is_mg_dl = True
        elif isinstance(ure_raw, dict):
            is_mg_dl = "mg" in str(ure_raw.get("unit") or "").lower()
            ure_raw = ure_raw.get("value")
        if ure_raw is not None:
            ure = (float(ure_raw) / 2.8) if is_mg_dl else float(ure_raw)
            if ure >= 25.0:
                score += 6
                breakdown.append({"item": f"Ure máu rất cao ({ure:.1f} >= 25 mmol/L)", "points": 6})
            elif ure >= 10.0:
                score += 4
                breakdown.append({"item": f"Ure máu cao ({ure:.1f} >= 10 mmol/L)", "points": 4})
            elif ure >= 8.0:
                score += 3
                breakdown.append({"item": f"Ure máu tăng ({ure:.1f} >= 8 mmol/L)", "points": 3})
            elif ure >= 6.5:
                score += 2
                breakdown.append({"item": f"Ure máu tăng nhẹ ({ure:.1f} >= 6.5 mmol/L)", "points": 2})

        # 2. Hemoglobin (g/L; tự quy đổi nếu nhập theo g/dL < 30)
        hb_raw = labs.get("hb") if labs.get("hb") is not None else labs.get("hemoglobin")
        if isinstance(hb_raw, dict):
            hb_val = hb_raw.get("value")
            hb_unit = str(hb_raw.get("unit") or "").lower()
        else:
            hb_val = hb_raw
            hb_unit = str(labs.get("hb_unit") or ctx.get("hb_unit") or "").lower()
        is_male = ctx.get("is_male", True)
        if hb_val is not None:
            hb = float(hb_val)
            if "g/dl" in hb_unit or (hb < 30.0 and "g/l" not in hb_unit):
                hb = hb * 10.0
            if is_male:
                if hb < 100:
                    score += 6
                    breakdown.append({"item": f"Hb giảm nặng ở Nam ({hb} < 100 g/L)", "points": 6})
                elif 100 <= hb < 120:
                    score += 3
                    breakdown.append({"item": f"Hb giảm vừa ở Nam ({hb} g/L)", "points": 3})
                elif 120 <= hb < 130:
                    score += 1
                    breakdown.append({"item": f"Hb giảm nhẹ ở Nam ({hb} g/L)", "points": 1})
            else:
                if hb < 100:
                    score += 6
                    breakdown.append({"item": f"Hb giảm nặng ở Nữ ({hb} < 100 g/L)", "points": 6})
                elif 100 <= hb < 120:
                    score += 1
                    breakdown.append({"item": f"Hb giảm nhẹ ở Nữ ({hb} g/L)", "points": 1})

        # 3. Huyết áp tâm thu (SBP)
        sbp = vitals.get("sbp") or vitals.get("systolic_bp")
        if sbp is not None:
            sbp = float(sbp)
            if sbp < 90:
                score += 3
                breakdown.append({"item": f"Huyết áp tụt ({sbp} < 90 mmHg)", "points": 3})
            elif 90 <= sbp < 100:
                score += 2
                breakdown.append({"item": f"Huyết áp thấp ({sbp} mmHg)", "points": 2})
            elif 100 <= sbp < 110:
                score += 1
                breakdown.append({"item": f"Huyết áp giới hạn ({sbp} mmHg)", "points": 1})

        # 4. Nhịp tim >= 100 l/p
        hr = vitals.get("hr") or vitals.get("heart_rate")
        if hr is not None and float(hr) >= 100:
            score += 1
            breakdown.append({"item": f"Nhịp tim nhanh ({int(hr)} >= 100 l/p)", "points": 1})

        # 5. Các yếu tố lâm sàng khác
        if ctx.get("melena"):
            score += 1
            breakdown.append({"item": "Đi ngoài phân đen", "points": 1})
        if ctx.get("syncope"):
            score += 2
            breakdown.append({"item": "Có cơn ngất hoặc choáng váng do mất máu", "points": 2})
        if ctx.get("hepatic_disease") or ctx.get("cirrhosis"):
            score += 2
            breakdown.append({"item": "Bệnh gan mạn tính / Xơ gan", "points": 2})
        if ctx.get("heart_failure"):
            score += 2
            breakdown.append({"item": "Tiền sử suy tim", "points": 2})

        if score == 0:
            tier = "LOW"
            interp = "Điểm GBS: 0 — Nguy cơ xuất huyết tái phát và tử vong cực thấp (< 0.5%)."
            recom = "Có thể cân nhắc theo dõi ngoại trú an toàn mà không bắt buộc nội soi cấp cứu."
        elif score <= 5:
            tier = "MODERATE"
            interp = f"Điểm GBS: {score} — Nguy cơ trung bình cần can thiệp y tế."
            recom = "Nhập viện nội trú, truyền dịch bù thể tích, nội soi dạ dày thực quản trong vòng 24 giờ."
        else:
            tier = "CRITICAL"
            interp = f"Điểm GBS: {score} — Nguy cơ RẤT CAO cần can thiệp nội soi cầm máu hoặc truyền máu khẩn cấp."
            recom = "Hồi sức cấp cứu tích cực (đặt đường truyền tĩnh mạch lớn, chuẩn bị khối hồng cầu), dùng PPI liều cao truyền tĩnh mạch, nội soi cấp cứu khẩn."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            breakdown=breakdown,
            source_guideline="src-nice-gi-bleeding-2016",
            is_applicable=True,
        )


# =========================================================================
# 6. KDIGO AKI Strategy
# =========================================================================
class KDIGOAKIStrategy(IScoringStrategy):
    """Phân độ Tổn thương Thận cấp (KDIGO AKI Staging)."""

    @property
    def score_id(self) -> str:
        return "KDIGO_AKI"

    @property
    def name_vi(self) -> str:
        return "Phân độ Tổn thương Thận cấp (KDIGO AKI)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["N17", "N18", "N19"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor", "pharmacist"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        labs = labs or {}
        breakdown = []

        creat_current = labs.get("creatinine") or labs.get("scr")
        creat_baseline = ctx.get("baseline_creatinine") or ctx.get("baseline_scr")
        urine_output = labs.get("urine_output_ml_kg_h") or ctx.get("urine_output_rate")

        stage = 0
        recom = "Chức năng thận trong giới hạn hoặc chưa đủ tiêu chuẩn AKI."

        if creat_current is not None and creat_baseline is not None:
            c_curr = float(creat_current)
            c_base = float(creat_baseline)
            ratio = c_curr / max(1.0, c_base)
            diff = c_curr - c_base

            breakdown.append({"item": f"Creatinine hiện tại: {c_curr} umol/L (so với nền: {c_base})", "ratio": round(ratio, 2)})

            if ratio >= 3.0 or c_curr >= 353.6 or ctx.get("on_rrt"):
                stage = 3
                tier = "CRITICAL"
                interp = f"KDIGO Giai đoạn 3 (Nặng) — Creatinine tăng {ratio:.1f}x hoặc >= 353.6 umol/L."
                recom = "Ngừng tuyệt đối mọi thuốc độc thận. Hội chẩn Thận lọc máu (RRT). Chỉnh toàn bộ liều kháng sinh theo eGFR."
            elif ratio >= 2.0:
                stage = 2
                tier = "HIGH"
                interp = f"KDIGO Giai đoạn 2 — Creatinine tăng {ratio:.1f}x so với nền."
                recom = "Đánh giá nguyên nhân trước thận / tại thận, tối ưu hóa huyết động, chỉnh liều thuốc đào thải qua thận."
            elif ratio >= 1.5 or diff >= 26.5:
                stage = 1
                tier = "MODERATE"
                interp = f"KDIGO Giai đoạn 1 — Creatinine tăng {diff:.1f} umol/L hoặc gấp {ratio:.1f}x nền."
                recom = "Theo dõi sát thể tích nước tiểu mỗi 2 giờ, tránh thuốc cản quang và NSAIDs."
            else:
                tier = "LOW"
                interp = "Không có tiêu chuẩn tổn thương thận cấp theo Creatinine."
        else:
            tier = "LOW"
            interp = "Thiếu dữ liệu Creatinine nền hoặc hiện tại để phân loại chính xác."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(stage),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            breakdown=breakdown,
            source_guideline="src-kdigo-aki-2012",
            is_applicable=True,
        )


# =========================================================================
# 7. Morse Fall Strategy (Nursing Care)
# =========================================================================


class CURB65Strategy(IScoringStrategy):
    """Wrapper cho thang điểm CURB-65 chuyên biệt Viêm phổi."""

    @property
    def score_id(self) -> str:
        return "CURB65"

    @property
    def name_vi(self) -> str:
        return "Thang điểm CURB-65 (Viêm phổi mắc phải cộng đồng)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["J13", "J14", "J15", "J18"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        labs = labs or {}

        confusion = bool(ctx.get("confusion") or vitals.get("confusion"))
        bun = labs.get("bun") or labs.get("ure") or 0.0
        urea_high = float(bun) > 7.0

        rr = vitals.get("rr") or vitals.get("respiratory_rate") or 0
        rr_high = float(rr) >= 30

        sbp = vitals.get("sbp") or vitals.get("systolic_bp") or 120
        dbp = vitals.get("dbp") or vitals.get("diastolic_bp") or 80
        bp_low = float(sbp) < 90 or float(dbp) <= 60

        age = ctx.get("age", 40)
        age_65 = age >= 65

        res = calculate_curb65(confusion, urea_high, rr_high, bp_low, age_65)
        score = res.get("score", 0)

        if score >= 3:
            tier = "CRITICAL"
        elif score == 2:
            tier = "HIGH"
        else:
            tier = "LOW"

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=f"CURB-65 = {score}/5. {res.get('mortality', '')}",
            recommendation_vi=res.get("recommendation", ""),
            breakdown=res.get("factors", []),
            source_guideline="src-by-cap-2020",
            is_applicable=True,
        )


class AlvaradoStrategy(IScoringStrategy):
    """Thang điểm Alvarado đánh giá nguy cơ Viêm ruột thừa cấp (K35.8)."""

    @property
    def score_id(self) -> str:
        return "ALVARADO"

    @property
    def name_vi(self) -> str:
        return "Alvarado Score (Viêm ruột thừa cấp)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["K35", "R10"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        labs = labs or {}
        ctx = context or {}
        symps = " ".join(str(s).lower() for s in (ctx.get("symptoms") or []))
        temp = float(vitals.get("temp") or vitals.get("temperature") or 37.0)
        wbc = float(labs.get("wbc") or labs.get("6690-2") or 7.0)
        neu = float(labs.get("neutrophil_pct") or labs.get("770-8") or 60.0)

        score = 0
        breakdown: List[Dict[str, Any]] = []
        if "rlq" in symps or "hố chậu phải" in symps:
            score += 2
            breakdown.append({"criterion": "Đau hố chậu phải", "points": 2})
        if "rebound" in symps or "guarding" in symps or "blumberg" in symps or "phản ứng thành bụng" in symps:
            score += 1
            breakdown.append({"criterion": "Phản ứng thành bụng / Blumberg", "points": 1})
        if "nausea" in symps or "vomit" in symps or "buồn nôn" in symps:
            score += 1
            breakdown.append({"criterion": "Buồn nôn / Nôn", "points": 1})
        if temp >= 37.3:
            score += 1
            breakdown.append({"criterion": "Sốt >= 37.3°C", "points": 1})
        if wbc > 10.0:
            score += 2
            breakdown.append({"criterion": "Bạch cầu > 10 G/L", "points": 2})
        if neu >= 75.0:
            score += 1
            breakdown.append({"criterion": "Chuyển trái Neutrophil >= 75%", "points": 1})

        if score >= 7:
            tier, interp, rec = "HIGH", "Nguy cơ cao Viêm ruột thừa cấp", "Hội chẩn Ngoại khoa mổ cấp cứu"
        elif score >= 5:
            tier, interp, rec = "MODERATE", "Nghi ngờ Viêm ruột thừa", "Siêu âm / CT bụng và theo dõi sát"
        else:
            tier, interp, rec = "LOW", "Nguy cơ thấp Viêm ruột thừa", "Tìm nguyên nhân đau bụng khác"

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=rec,
            breakdown=breakdown,
            source_guideline="src-vn-byt-ngoai-khoa",
        )


class DengueWarningStrategy(IScoringStrategy):
    """Phân tầng Dấu hiệu Cảnh báo Sốt xuất huyết Dengue theo QĐ 2760/QĐ-BYT."""

    @property
    def score_id(self) -> str:
        return "DENGUE_WARNING"

    @property
    def name_vi(self) -> str:
        return "Phân độ Cảnh báo Dengue (QĐ 2760/QĐ-BYT)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["A97"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor", "nurse"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        labs = labs or {}
        ctx = context or {}
        symps = " ".join(str(s).lower() for s in (ctx.get("symptoms") or []))
        plt = float(labs.get("platelets") or labs.get("plt") or labs.get("777-3") or 180.0)
        hct_delta = float(labs.get("hct_delta_pct") or 0.0)
        sbp = float(vitals.get("sbp") or 115.0)
        dbp = float(vitals.get("dbp") or 75.0)
        pulse_pressure = sbp - dbp

        warnings = 0
        breakdown: List[Dict[str, Any]] = []
        if plt < 100.0:
            warnings += 1
            breakdown.append({"criterion": f"Tiểu cầu giảm ({plt} G/L < 100)", "points": 1})
        if hct_delta >= 20.0:
            warnings += 1
            breakdown.append({"criterion": f"HCT tăng >= 20% ({hct_delta}%)", "points": 1})
        if any(k in symps for k in ("ruq", "hạ sườn phải", "đau bụng", "petechiae", "xuất huyết", "nôn nhiều")):
            warnings += 1
            breakdown.append({"criterion": "Dấu hiệu cảnh báo lâm sàng (đau vùng gan/nôn/xuất huyết)", "points": 1})

        if pulse_pressure <= 20 or sbp < 90 or plt < 20:
            tier, interp, rec = "CRITICAL", "Sốc Dengue / Xuất huyết nặng", "Truyền dịch chống sốc STAT theo QĐ 2760/BYT"
        elif warnings > 0:
            tier, interp, rec = "HIGH", "Dengue có dấu hiệu cảnh báo", "Nhập viện truyền dịch đẳng trương & theo dõi HCT/PLT 4-6h"
        else:
            tier, interp, rec = "LOW", "Dengue chưa có dấu hiệu cảnh báo", "Theo dõi sát từ ngày 3-7, cấm NSAIDs/Aspirin"

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(warnings),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=rec,
            breakdown=breakdown,
            source_guideline="SRC_BYT_DENGUE_2023",
        )


