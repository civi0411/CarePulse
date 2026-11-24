"""Emergency & Critical Care Scoring Strategies (NEWS2, HEART, Wells PE, qSOFA)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from core.clinical_domains.scoring.base import ClinicalScoreResult, IScoringStrategy

class NEWS2Strategy(IScoringStrategy):
    """
    Thang điểm Cảnh báo Sớm Quốc gia 2 (NEWS2 - Royal College of Physicians).
    Tiêu chuẩn vàng theo dõi bệnh nhân nội trú để phát hiện sớm suy thoái sinh hiệu.
    """

    @property
    def score_id(self) -> str:
        return "NEWS2"

    @property
    def name_vi(self) -> str:
        return "Thang điểm Cảnh báo Sớm Quốc gia (NEWS2)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return []  # Áp dụng cho mọi bệnh nhân nội trú

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor", "nurse"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        ctx = context or {}
        breakdown = []
        total_score = 0
        has_single_three = False

        # 1. Nhịp thở (Respiration Rate - breaths/min)
        rr = vitals.get("rr") or vitals.get("respiratory_rate") or vitals.get("breathing_rate")
        if rr is not None:
            rr = float(rr)
            if rr <= 8:
                pts = 3
            elif 9 <= rr <= 11:
                pts = 1
            elif 12 <= rr <= 20:
                pts = 0
            elif 21 <= rr <= 24:
                pts = 2
            else:  # >= 25
                pts = 3
            if pts == 3:
                has_single_three = True
            total_score += pts
            breakdown.append({"parameter": "Nhịp thở", "value": f"{int(rr)} l/p", "points": pts})

        # 2. Độ bão hòa Oxy (SpO2)
        spo2 = vitals.get("spo2") or vitals.get("oxygen_saturation")
        is_hypercapnic = bool(ctx.get("hypercapnic_respiratory_failure") or ctx.get("is_copd"))
        if spo2 is not None:
            spo2 = float(spo2)
            pts = 0
            if not is_hypercapnic:
                # Scale 1 (Tiêu chuẩn)
                if spo2 <= 91:
                    pts = 3
                elif 92 <= spo2 <= 93:
                    pts = 2
                elif 94 <= spo2 <= 95:
                    pts = 1
                else:
                    pts = 0
            else:
                # Scale 2 (COPD / Nguy cơ tăng CO2)
                on_o2 = bool(vitals.get("on_supplemental_oxygen") or ctx.get("supplemental_oxygen"))
                if spo2 <= 83:
                    pts = 3
                elif 84 <= spo2 <= 85:
                    pts = 2
                elif 86 <= spo2 <= 87:
                    pts = 1
                elif 88 <= spo2 <= 92:
                    pts = 0
                elif 93 <= spo2 <= 94 and on_o2:
                    pts = 1
                elif 95 <= spo2 <= 96 and on_o2:
                    pts = 2
                elif spo2 >= 97 and on_o2:
                    pts = 3
                else:
                    pts = 0

            if pts == 3:
                has_single_three = True
            total_score += pts
            breakdown.append({"parameter": "SpO2 (Thang " + ("2-COPD" if is_hypercapnic else "1") + ")", "value": f"{int(spo2)}%", "points": pts})

        # 3. Thở oxy hỗ trợ (Air or Supplemental Oxygen)
        on_o2 = bool(vitals.get("on_supplemental_oxygen") or ctx.get("supplemental_oxygen") or vitals.get("o2_flow"))
        o2_pts = 2 if on_o2 else 0
        total_score += o2_pts
        breakdown.append({"parameter": "Liệu pháp Oxy", "value": "Thở Oxy" if on_o2 else "Khí phòng", "points": o2_pts})

        # 4. Huyết áp tâm thu (Systolic Blood Pressure - mmHg)
        sbp = vitals.get("sbp") or vitals.get("systolic_bp")
        if sbp is not None:
            sbp = float(sbp)
            if sbp <= 90:
                pts = 3
            elif 91 <= sbp <= 100:
                pts = 2
            elif 101 <= sbp <= 110:
                pts = 1
            elif 111 <= sbp <= 219:
                pts = 0
            else:  # >= 220
                pts = 3
            if pts == 3:
                has_single_three = True
            total_score += pts
            breakdown.append({"parameter": "Huyết áp tâm thu", "value": f"{int(sbp)} mmHg", "points": pts})

        # 5. Nhịp tim (Pulse / Heart Rate - bpm)
        hr = vitals.get("hr") or vitals.get("heart_rate") or vitals.get("pulse")
        if hr is not None:
            hr = float(hr)
            if hr <= 40:
                pts = 3
            elif 41 <= hr <= 50:
                pts = 1
            elif 51 <= hr <= 90:
                pts = 0
            elif 91 <= hr <= 110:
                pts = 1
            elif 111 <= hr <= 130:
                pts = 2
            else:  # >= 131
                pts = 3
            if pts == 3:
                has_single_three = True
            total_score += pts
            breakdown.append({"parameter": "Nhịp tim", "value": f"{int(hr)} l/p", "points": pts})

        # 6. Tri giác / Ý thức (AVPU / ACVPU)
        # Alert (A), New Confusion (C), Voice (V), Pain (P), Unresponsive (U)
        avpu = str(vitals.get("avpu") or ctx.get("consciousness") or "A").strip().upper()
        gcs = vitals.get("gcs") or vitals.get("glasgow")
        if avpu != "A" or (gcs is not None and float(gcs) < 15):
            pts = 3
            has_single_three = True
            desc = "Lú lẫn / Không tỉnh táo (C/V/P/U)"
        else:
            pts = 0
            desc = "Tỉnh táo hoàn toàn (Alert)"
        total_score += pts
        breakdown.append({"parameter": "Tri giác (AVPU)", "value": desc, "points": pts})

        # 7. Thân nhiệt (Temperature - °C)
        temp = vitals.get("temp") or vitals.get("temperature")
        if temp is not None:
            temp = float(temp)
            if temp <= 35.0:
                pts = 3
            elif 35.1 <= temp <= 36.0:
                pts = 1
            elif 36.1 <= temp <= 38.0:
                pts = 0
            elif 38.1 <= temp <= 39.0:
                pts = 1
            else:  # >= 39.1
                pts = 2
            if pts == 3:
                has_single_three = True
            total_score += pts
            breakdown.append({"parameter": "Thân nhiệt", "value": f"{temp:.1f}°C", "points": pts})

        # Phân loại mức nguy cơ và phản ứng lâm sàng
        if total_score >= 7:
            risk_tier = "CRITICAL"
            interpretation = "Nguy cơ lâm sàng RẤT CAO — Nguy kịch tính mạng."
            recommendation = "Kích hoạt khẩn Đội phản ứng nhanh lâm sàng (MET) hoặc Bác sĩ Hồi sức Cấp cứu (ICU). Theo dõi sinh hiệu liên tục."
            escalation = "BÁO ĐỘNG ĐỎ NỘI VIỆN: Gọi ngay Bác sĩ trực ICU và Điều dưỡng trưởng."
        elif total_score >= 5 or has_single_three:
            risk_tier = "HIGH" if total_score >= 5 else "MODERATE"
            if total_score >= 5:
                interpretation = "Nguy cơ lâm sàng TRUNG BÌNH — Diễn tiến xấu nhanh."
                recommendation = "Bác sĩ phụ trách đánh giá khẩn cấp tại giường trong vòng 30 phút. Theo dõi sinh hiệu tối thiểu mỗi 1 giờ."
                escalation = "Thông báo Bác sĩ điều trị kiểm tra tại giường và chuẩn bị can thiệp."
            else:
                interpretation = "Nguy cơ THẤP-TRUNG BÌNH do có 1 chỉ số đơn lẻ đạt mức đỏ (3 điểm)."
                recommendation = "Điều dưỡng trưởng đánh giá ngay lập tức. Tăng tần suất theo dõi sinh hiệu mỗi 1 giờ."
                escalation = "Báo Điều dưỡng trưởng và Bác sĩ phòng bệnh."
        else:
            risk_tier = "LOW"
            interpretation = "Nguy cơ lâm sàng THẤP — Sinh hiệu ổn định."
            recommendation = "Duy trì theo dõi sinh hiệu thường quy nội trú mỗi 4 đến 12 giờ."
            escalation = "Theo dõi điều dưỡng tiêu chuẩn."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(total_score),
            risk_tier=risk_tier,
            interpretation_vi=interpretation,
            recommendation_vi=recommendation,
            escalation_action=escalation,
            breakdown=breakdown,
            source_guideline="src-rcp-news2-2017",
            is_applicable=True,
        )


# =========================================================================
# 2. HEART Strategy (Chest Pain in ED)
# =========================================================================
class HEARTStrategy(IScoringStrategy):
    """Thang điểm HEART cho bệnh nhân đau ngực nghi Hội chứng vành cấp."""

    @property
    def score_id(self) -> str:
        return "HEART"

    @property
    def name_vi(self) -> str:
        return "Thang điểm HEART (Đau ngực & Hội chứng mạch vành cấp)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["I20", "I21", "I22", "I24", "I25", "R07"]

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
        breakdown = []
        score = 0

        # H - History (Tiền sử / Bệnh sử)
        h_val = ctx.get("history_suspicion", 1)  # 0: Low, 1: Moderate, 2: High
        score += h_val
        breakdown.append({"parameter": "Bệnh sử (History)", "points": h_val})

        # E - ECG
        ecg_finding = str(ctx.get("ecg_finding") or "").lower()
        if "st_elevation" in ecg_finding or "st_depression" in ecg_finding or "lbbb" in ecg_finding:
            e_val = 2
        elif "repolarization" in ecg_finding or "t_inversion" in ecg_finding:
            e_val = 1
        else:
            e_val = 0
        score += e_val
        breakdown.append({"parameter": "Điện tâm đồ (ECG)", "points": e_val})

        # A - Age
        age = ctx.get("age", 55)
        if age >= 65:
            a_val = 2
        elif age >= 45:
            a_val = 1
        else:
            a_val = 0
        score += a_val
        breakdown.append({"parameter": f"Tuổi ({age})", "points": a_val})

        # R - Risk Factors (HTN, DM, Dyslipidemia, Smoking, Family history)
        rf_count = int(ctx.get("cardiac_risk_factors_count", 1))
        if rf_count >= 3 or ctx.get("prior_cad"):
            r_val = 2
        elif rf_count in (1, 2):
            r_val = 1
        else:
            r_val = 0
        score += r_val
        breakdown.append({"parameter": f"Yếu tố nguy cơ ({rf_count} yếu tố)", "points": r_val})

        # T - Initial Troponin
        trop = labs.get("troponin") or labs.get("hs_troponin") or ctx.get("troponin_status")
        if trop == "high_3x" or (isinstance(trop, (int, float)) and trop > 3.0):
            t_val = 2
        elif trop in ("high", "borderline") or (isinstance(trop, (int, float)) and trop > 1.0):
            t_val = 1
        else:
            t_val = 0
        score += t_val
        breakdown.append({"parameter": "Men tim Troponin", "points": t_val})

        if score <= 3:
            tier = "LOW"
            interp = f"Điểm HEART: {score}/10 — Nguy cơ biến cố tim mạch (MACE) thấp (~1.7%)."
            recom = "Cân nhắc theo dõi ngắn hạn tại phòng lưu cấp cứu, làm lại Troponin 0/1h hoặc 0/3h. Có thể xuất viện an toàn."
        elif score <= 6:
            tier = "MODERATE"
            interp = f"Điểm HEART: {score}/10 — Nguy cơ biến cố tim mạch trung bình (~16.6%)."
            recom = "Nhập viện theo dõi Tim mạch, đo lặp lại Troponin, siêu âm tim và trắc nghiệm gắng sức/CT mạch vành."
        else:
            tier = "CRITICAL"
            interp = f"Điểm HEART: {score}/10 — Nguy cơ biến cố tim mạch RẤT CAO (~50-65%)."
            recom = "Hội chẩn khẩn Tim mạch can thiệp, chụp mạch vành cấp cứu, theo dõi sát tại Đơn vị Chăm sóc Mạch vành (CCU/ICU)."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            breakdown=breakdown,
            source_guideline="src-aha-heart-score-2021",
            is_applicable=True,
        )


# =========================================================================
# 3. Wells PE Strategy (Pulmonary Embolism)
# =========================================================================
class WellsPEStrategy(IScoringStrategy):
    """Thang điểm Wells đánh giá khả năng Thuyên tắc mạch phổi cấp (PE)."""

    @property
    def score_id(self) -> str:
        return "WELLS_PE"

    @property
    def name_vi(self) -> str:
        return "Thang điểm Wells Thuyên tắc phổi (PE)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["I26", "R07", "R06"]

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
        score = 0.0
        breakdown = []

        # 1. Triệu chứng lâm sàng DVT (sưng đau chân 1 bên) (+3.0)
        if ctx.get("dvt_signs"):
            score += 3.0
            breakdown.append({"item": "Dấu hiệu lâm sàng Huyết khối tĩnh mạch sâu (DVT)", "points": 3.0})

        # 2. Chẩn đoán khác ít khả năng hơn PE (+3.0)
        if ctx.get("pe_most_likely", True):
            score += 3.0
            breakdown.append({"item": "Thuyên tắc phổi là chẩn đoán nghi ngờ số 1", "points": 3.0})

        # 3. Nhịp tim > 100 lần/phút (+1.5)
        hr = vitals.get("hr") or vitals.get("heart_rate") or 0
        if float(hr) > 100:
            score += 1.5
            breakdown.append({"item": f"Nhịp tim nhanh ({int(hr)} l/p > 100)", "points": 1.5})

        # 4. Bất động >= 3 ngày hoặc phẫu thuật trong 4 tuần (+1.5)
        if ctx.get("immobilization_or_surgery"):
            score += 1.5
            breakdown.append({"item": "Bất động >= 3 ngày hoặc đại phẫu < 4 tuần", "points": 1.5})

        # 5. Tiền sử DVT hoặc PE (+1.5)
        if ctx.get("prior_dvt_pe"):
            score += 1.5
            breakdown.append({"item": "Tiền sử DVT hoặc PE trước đây", "points": 1.5})

        # 6. Ho ra máu (+1.0)
        if ctx.get("hemoptysis"):
            score += 1.0
            breakdown.append({"item": "Ho ra máu", "points": 1.0})

        # 7. Ung thư ác tính (+1.0)
        if ctx.get("active_malignancy"):
            score += 1.0
            breakdown.append({"item": "Ung thư đang tiến triển hoặc điều trị < 6 tháng", "points": 1.0})

        if score > 4.0:
            tier = "HIGH"
            interp = f"Điểm Wells: {score:.1f} — Nguy cơ thuyên tắc phổi CAO (PE Likely - xác suất > 28%)."
            recom = "Chỉ định chụp Cắt lớp vi tính mạch máu phổi có cản quang (CTPA) ngay. Không cần chờ xét nghiệm D-Dimer."
            escalation = "Y lệnh khẩn CTPA và chuẩn bị thuốc chống đông LMWH nếu không có chống chỉ định."
        else:
            tier = "LOW"
            interp = f"Điểm Wells: {score:.1f} — Nguy cơ thuyên tắc phổi THẤP (PE Unlikely - xác suất < 8%)."
            recom = "Chỉ định xét nghiệm D-Dimer độ nhạy cao. Nếu D-Dimer âm tính (< 500 ng/mL hoặc ngưỡng theo tuổi), có thể loại trừ PE an toàn."
            escalation = "Làm D-Dimer; chỉ chụp CTPA nếu D-Dimer dương tính."

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=score,
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=recom,
            escalation_action=escalation,
            breakdown=breakdown,
            source_guideline="src-esc-pe-guideline-2019",
            is_applicable=True,
        )


# =========================================================================
# 4. BISAP Strategy (Acute Pancreatitis Severity)
# =========================================================================


class qSOFAStrategy(IScoringStrategy):
    """Thang điểm qSOFA sàng lọc nhanh Nhiễm khuẩn huyết (Sepsis-3)."""

    @property
    def score_id(self) -> str:
        return "QSOFA"

    @property
    def name_vi(self) -> str:
        return "qSOFA (Quick Sepsis-related Organ Failure)"

    @property
    def applicable_icd_prefixes(self) -> List[str]:
        return ["A41", "R65", "J18", "N39"]

    @property
    def applicable_roles(self) -> List[str]:
        return ["doctor", "nurse"]

    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        rr = float(vitals.get("rr") or 18.0)
        sbp = float(vitals.get("sbp") or 120.0)
        gcs = float(vitals.get("gcs") or 15.0)
        avpu = str(vitals.get("avpu") or "A").upper()

        score = 0
        breakdown: List[Dict[str, Any]] = []
        if rr >= 22:
            score += 1
            breakdown.append({"criterion": f"Nhịp thở >= 22 ({rr})", "points": 1})
        if sbp <= 100:
            score += 1
            breakdown.append({"criterion": f"HATT <= 100 mmHg ({sbp})", "points": 1})
        if gcs < 15 or avpu in ("V", "P", "U"):
            score += 1
            breakdown.append({"criterion": "Rối loạn tri giác (GCS < 15)", "points": 1})

        if score >= 2:
            tier, interp, rec = "CRITICAL", "qSOFA >= 2 — Nghi ngờ Sepsis cao", "Cấy máu, đo Lactate & dùng kháng sinh IV trong 1 giờ"
        elif score == 1:
            tier, interp, rec = "MODERATE", "qSOFA = 1", "Theo dõi sát sinh hiệu mỗi 1-2 giờ và đánh giá SOFA"
        else:
            tier, interp, rec = "LOW", "qSOFA = 0", "Nguy cơ Sepsis thấp tại thời điểm đánh giá"

        return ClinicalScoreResult(
            score_id=self.score_id,
            name_vi=self.name_vi,
            score_value=float(score),
            risk_tier=tier,
            interpretation_vi=interp,
            recommendation_vi=rec,
            breakdown=breakdown,
            source_guideline="SRC_SSC_2021",
        )


# =========================================================================
# Scoring Registry (Singleton Manager)
# =========================================================================
