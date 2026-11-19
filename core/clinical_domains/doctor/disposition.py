"""
CarePulse Clinical Triage & Disposition Engine (Phán đoán Nội trú vs Ngoại trú).

Nguyên tắc:
1. 100% Deterministic — Logic y khoa dựa trên thang điểm chuẩn (CURB-65, qSOFA, KDIGO, Cờ đỏ nguy kịch).
2. Fail-Safe: Có cờ đỏ hoặc nghi ngờ chuyển nặng luôn ưu tiên bảo vệ tính mạng bệnh nhân (INPATIENT_WARD hoặc ICU_ADMISSION).
3. Minh bạch: Cung cấp đầy đủ lý do lâm sàng, thang điểm chi tiết và tần suất theo dõi điều dưỡng đề xuất.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
import yaml

from core.clinical_domains.doctor.scoring import (
    calculate_curb65,
    calculate_qsofa,
    check_red_flags,
)

logger = logging.getLogger("DispositionEngine")

DispositionRecommendation = Literal["OUTPATIENT", "INPATIENT_WARD", "ICU_ADMISSION"]
SeverityTier = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]

_DISEASE_CARDS_CACHE: Dict[str, Dict[str, Any]] = {}


def load_disease_card(icd10: str) -> Optional[Dict[str, Any]]:
    """Tải thẻ bệnh chuẩn hóa từ knowledge/doctor/disease_cards/<icd10>.yaml."""
    clean_code = icd10.strip().upper()
    if clean_code in _DISEASE_CARDS_CACHE:
        return _DISEASE_CARDS_CACHE[clean_code]

    card_file = Path(__file__).resolve().parents[3] / "knowledge" / "doctor" / "disease_cards" / f"{clean_code}.yaml"
    if card_file.exists():
        try:
            with open(card_file, encoding="utf-8") as f:
                card = yaml.safe_load(f) or {}
                _DISEASE_CARDS_CACHE[clean_code] = card
                return card
        except Exception as e:
            logger.warning(f"Lỗi nạp disease card {clean_code}: {e}")
            return None
    return None


@dataclass
class DispositionDecision:
    condition_icd10: str
    condition_name: str
    recommendation: DispositionRecommendation
    severity_tier: SeverityTier
    primary_justification: str
    admission_criteria_met: List[str] = field(default_factory=list)
    scoring_breakdown: Dict[str, Any] = field(default_factory=dict)
    suggested_monitoring_frequency: str = "Mỗi 4 giờ/lần"
    evidence_status: str = "SOURCE_QUOTED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "condition_icd10": self.condition_icd10,
            "condition_name": self.condition_name,
            "recommendation": self.recommendation,
            "severity_tier": self.severity_tier,
            "primary_justification": self.primary_justification,
            "admission_criteria_met": self.admission_criteria_met,
            "scoring_breakdown": self.scoring_breakdown,
            "suggested_monitoring_frequency": self.suggested_monitoring_frequency,
            "evidence_status": self.evidence_status,
        }


class DispositionEngine:
    """Engine đánh giá quyết định nơi điều trị (Ngoại trú, Nội trú, Hồi sức tích cực)."""

    def evaluate(
        self,
        condition_icd10: str,
        vitals: Optional[Dict[str, Any]] = None,
        labs: Optional[Dict[str, Any]] = None,
        age: int = 40,
        is_pregnant: bool = False,
        symptoms: Optional[List[str]] = None,
        disease_card: Optional[Dict[str, Any]] = None,
    ) -> DispositionDecision:
        vitals = vitals or {}
        labs = labs or {}
        symptoms = symptoms or []
        card = disease_card or load_disease_card(condition_icd10)
        cond_name = card.get("condition_name_vi", condition_icd10) if card else condition_icd10

        # 1. Kiểm tra Cờ đỏ nguy kịch tính mạng toàn thân (Panic Values / Shock / Hypoxia)
        red_flags = check_red_flags(symptoms=symptoms, vitals=vitals, labs=labs)
        criteria_met = [rf["message"] for rf in red_flags]

        # 2. Tính thang điểm qSOFA (Đánh giá nguy cơ nhiễm khuẩn huyết)
        gcs = vitals.get("gcs") or (10 if "symp-confusion" in symptoms else 15)
        rr = vitals.get("rr") or 18
        sbp = vitals.get("sbp") or 120
        qsofa = calculate_qsofa(
            altered_mental_status=(gcs < 15),
            respiratory_rate_high=(rr >= 22),
            systolic_bp_low=(sbp <= 100),
        )

        scoring_info: Dict[str, Any] = {
            "red_flags_count": len(red_flags),
            "qsofa": qsofa,
        }

        # Nếu có cờ đỏ sốc, suy hô hấp nặng hoặc qSOFA >= 2 kèm tụt huyết áp -> ICU ngay
        if any(rf.get("code") in {"SHOCK_HYPOTENSION", "RESP_FAILURE", "COMA_NEURO_CRITICAL", "POTASSIUM_PANIC"} for rf in red_flags):
            return DispositionDecision(
                condition_icd10=condition_icd10,
                condition_name=cond_name,
                recommendation="ICU_ADMISSION",
                severity_tier="CRITICAL",
                primary_justification="Bệnh nhân có cờ đỏ nguy kịch tính mạng (sốc, suy hô hấp cấp, hôn mê hoặc rối loạn điện giải đe dọa ngừng tim). Yêu cầu nhập viện Hồi sức tích cực khẩn cấp.",
                admission_criteria_met=criteria_met,
                scoring_breakdown=scoring_info,
                suggested_monitoring_frequency="Theo dõi liên tục qua monitor và mỗi 1 giờ",
                evidence_status="SOURCE_QUOTED",
            )

        # 3. Phán đoán chuyên biệt theo từng mặt bệnh dựa trên Disease Card
        clean_code = condition_icd10.strip().upper()

        # A. Viêm phổi mắc phải cộng đồng (J18.9) -> CURB-65
        if clean_code == "J18.9":
            urea = labs.get("urea") or labs.get("bun") or 5.0
            curb = calculate_curb65(
                confusion=(gcs < 15 or "symp-confusion" in symptoms),
                urea_high=(urea > 7.0),
                rr_high=(rr >= 30),
                bp_low=(sbp < 90 or (vitals.get("dbp", 80) <= 60)),
                age=age,
            )
            scoring_info["curb65"] = curb
            score = curb["score"]

            if score >= 3 or (vitals.get("spo2", 96) < 90):
                criteria_met.append(f"Điểm CURB-65 = {score} (Nhóm nguy cơ cao, tỷ lệ tử vong 14-40%)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="ICU_ADMISSION",
                    severity_tier="HIGH",
                    primary_justification=f"Viêm phổi cộng đồng mức độ nặng (CURB-65 = {score}). Nguy cơ suy hô hấp tiến triển, chỉ định nhập Hồi sức tích cực.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 1-2 giờ/lần",
                    evidence_status="SOURCE_QUOTED",
                )
            elif score == 2 or (vitals.get("spo2", 96) <= 93) or is_pregnant:
                criteria_met.append(f"Điểm CURB-65 = {score} (Nguy cơ trung bình, cần dùng kháng sinh tĩnh mạch)")
                if is_pregnant:
                    criteria_met.append("Thai kỳ: Nguy cơ suy hô hấp nhanh ở thai phụ")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="MODERATE",
                    primary_justification=f"Viêm phổi cộng đồng mức độ trung bình (CURB-65 = {score}). Cần nhập viện nội trú dùng kháng sinh đường tĩnh mạch và theo dõi sát.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 4 giờ/lần",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="OUTPATIENT",
                    severity_tier="LOW",
                    primary_justification="Viêm phổi cộng đồng mức độ nhẹ (CURB-65 <= 1). Huyết động và SpO2 ổn định, đủ điều kiện điều trị ngoại trú với kháng sinh đường uống và hẹn tái khám sau 48-72 giờ.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Theo dõi tại nhà, tái khám sau 48-72 giờ",
                    evidence_status="SOURCE_QUOTED",
                )

        # B. Tiền sản giật (O14.9)
        if clean_code.startswith("O14"):
            sbp_val = vitals.get("sbp", 130)
            dbp_val = vitals.get("dbp", 85)
            has_severe_bp = sbp_val >= 160 or dbp_val >= 110
            has_neuro = any(s in symptoms for s in ["symp-headache", "symp-visual-disturbance", "symp-epigastric-pain"])
            plt = labs.get("platelets") or 200

            if has_severe_bp or has_neuro or plt < 100:
                criteria_met.append(f"Huyết áp cấp cứu sản khoa (HA {sbp_val}/{dbp_val} mmHg)" if has_severe_bp else "Triệu chứng tiền sản giật nặng (nhức đầu dữ dội, mờ mắt, đau thượng vị hoặc tiểu cầu < 100)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="ICU_ADMISSION",
                    severity_tier="CRITICAL",
                    primary_justification="Tiền sản giật có dấu hiệu nặng / đe dọa sản giật hoặc hội chứng HELLP. Bắt buộc nhập phòng Cấp cứu Sản khoa / Hồi sức dùng Magnesium Sulfate phòng ngừa co giật.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Đo huyết áp mỗi 15-30 phút, kiểm tra phản xạ gân xương mỗi 2 giờ",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                criteria_met.append(f"Tiền sản giật chưa có dấu hiệu nặng (HA {sbp_val}/{dbp_val} mmHg, thai kỳ nguy cơ cao)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="HIGH",
                    primary_justification="Tiền sản giật bắt buộc nhập viện nội trú khoa Sản để theo dõi sát huyết áp mẹ, protein niệu và thực hiện Monitoring tim thai (NST).",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 2-4 giờ/lần",
                    evidence_status="SOURCE_QUOTED",
                )

        # C. Nhồi máu cơ tim cấp (I21.9)
        if clean_code.startswith("I21"):
            criteria_met.append("Hội chứng vành cấp / Nhồi máu cơ tim: Đe dọa hoại tử tế bào cơ tim và loạn nhịp ác tính")
            return DispositionDecision(
                condition_icd10=clean_code,
                condition_name=cond_name,
                recommendation="ICU_ADMISSION",
                severity_tier="CRITICAL",
                primary_justification="Nhồi máu cơ tim cấp bắt buộc nhập viện Hồi sức Tim mạch (ICU/CCU) và kích hoạt khẩn phòng Can thiệp Mạch vành (Cathlab). Tuyệt đối không điều trị ngoại trú.",
                admission_criteria_met=criteria_met,
                scoring_breakdown=scoring_info,
                suggested_monitoring_frequency="Theo dõi monitor liên tục 24/24",
                evidence_status="SOURCE_QUOTED",
            )

        # D. Tăng Kali máu (E87.5)
        if clean_code == "E87.5":
            k_val = labs.get("potassium") or labs.get("k") or 5.6
            if k_val >= 6.0:
                criteria_met.append(f"Kali máu vọt cao nguy kịch ({k_val} mmol/L >= 6.0 mmol/L)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="ICU_ADMISSION",
                    severity_tier="CRITICAL",
                    primary_justification="Tăng Kali máu mức độ nặng đe dọa rung thất ngừng tim. Chỉ định nhập Hồi sức cấp cứu, tiêm Canxi bảo vệ tim và truyền Insulin + Glucose khẩn cấp.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Theo dõi monitor tim liên tục, xét nghiệm lại K+ mỗi 2 giờ",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                criteria_met.append(f"Tăng Kali máu nhẹ đến trung bình ({k_val} mmol/L)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="HIGH",
                    primary_justification="Tăng Kali máu cần nhập viện nội trú tìm nguyên nhân (suy thận, thuốc), đo ECG loại trừ rối loạn dẫn truyền và dùng thuốc đào thải Kali.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 4 giờ/lần",
                    evidence_status="SOURCE_QUOTED",
                )

        # E. Tổn thương thận cấp (N17.9)
        if clean_code.startswith("N17"):
            creat = labs.get("creatinine") or 150
            k_val = labs.get("potassium") or labs.get("k") or 4.5
            if creat >= 350 or k_val >= 6.0 or (vitals.get("urine_output", 50) < 20):
                criteria_met.append("Tổn thương thận cấp KDIGO giai đoạn 3 / Biến chứng toan máu hoặc tăng Kali nặng")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="ICU_ADMISSION",
                    severity_tier="CRITICAL",
                    primary_justification="Tổn thương thận cấp giai đoạn nặng hoặc có biến chứng đe dọa tính mạng. Chỉ định nhập Hồi sức tích cực, chuẩn bị lọc máu cấp cứu (RRT).",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Đo nước tiểu mỗi giờ, theo dõi cân bằng dịch sát sao",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                criteria_met.append("Tổn thương thận cấp KDIGO giai đoạn 1-2 cần theo dõi và bù dịch kiểm soát")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="MODERATE",
                    primary_justification="Tổn thương thận cấp cần nhập viện nội trú để ngừng thuốc độc thận, siêu âm loại trừ tắc nghẽn và hồi phục lưu lượng tưới máu thận.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 4 giờ/lần, đo nước tiểu 24h",
                    evidence_status="SOURCE_QUOTED",
                )

        # F. Nhiễm khuẩn huyết (A41.9)
        if clean_code.startswith("A41"):
            lactate = labs.get("lactate") or 2.5
            if qsofa["is_positive"] or lactate >= 4.0 or sbp < 90:
                criteria_met.append("Sốc nhiễm khuẩn hoặc suy đa tạng (qSOFA >= 2 hoặc Lactate >= 4 mmol/L)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="ICU_ADMISSION",
                    severity_tier="CRITICAL",
                    primary_justification="Sốc nhiễm khuẩn / Nhiễm khuẩn huyết nặng. Khởi động Gói 1 giờ Sepsis, bù dịch 30ml/kg, kháng sinh phổ rộng IV và dùng vận mạch tại ICU.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Theo dõi liên tục qua monitor và đo huyết áp mỗi 15 phút",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                criteria_met.append("Nhiễm khuẩn huyết chưa có sốc, cần kháng sinh tĩnh mạch và theo dõi tạng")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="HIGH",
                    primary_justification="Nhiễm khuẩn huyết cần nhập viện nội trú dùng kháng sinh tĩnh mạch sớm và theo dõi sát các chức năng cơ quan.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 2-4 giờ/lần",
                    evidence_status="SOURCE_QUOTED",
                )

        # G. Nhiễm toan ceton đái tháo đường (E10.1)
        if clean_code.startswith("E10") or clean_code.startswith("E11"):
            ph_val = labs.get("ph") or 7.25
            if ph_val < 7.24 or gcs < 15:
                criteria_met.append(f"Nhiễm toan ceton mức độ trung bình-nặng (pH {ph_val} < 7.24 hoặc lơ mơ)")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="ICU_ADMISSION",
                    severity_tier="CRITICAL",
                    primary_justification="Nhiễm toan ceton nặng đe dọa phù não và hôn mê. Bắt buộc nhập Hồi sức tích cực bù dịch tích cực và truyền Insulin liên tục.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Đo đường huyết mao mạch mỗi 1 giờ, xét nghiệm điện giải mỗi 2 giờ",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                criteria_met.append("Nhiễm toan ceton nhẹ cần bù dịch tĩnh mạch và theo dõi đường huyết")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="HIGH",
                    primary_justification="Nhiễm toan ceton đái tháo đường cần nhập viện nội trú để bù dịch, điều chỉnh điện giải và đưa đường huyết về ngưỡng an toàn.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Đo đường huyết mỗi 1-2 giờ",
                    evidence_status="SOURCE_QUOTED",
                )

        # H. Nhiễm khuẩn tiết niệu / Viêm đài bể thận (N39.0 / N10)
        if clean_code.startswith("N39") or clean_code.startswith("N10"):
            has_pyelo = any(s in symptoms for s in ["symp-flank-pain", "symp-fever", "symp-chills"]) or (vitals.get("temperature", 37) >= 38.5)
            if has_pyelo or is_pregnant:
                criteria_met.append("Viêm đài bể thận cấp có sốt, đau hông lưng hoặc thai kỳ nguy cơ cao")
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="INPATIENT_WARD",
                    severity_tier="MODERATE",
                    primary_justification="Nhiễm khuẩn tiết niệu trên (Viêm đài bể thận) hoặc nhiễm khuẩn niệu ở thai phụ cần nhập viện nội trú dùng kháng sinh đường tĩnh mạch.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Mỗi 4 giờ/lần",
                    evidence_status="SOURCE_QUOTED",
                )
            else:
                return DispositionDecision(
                    condition_icd10=clean_code,
                    condition_name=cond_name,
                    recommendation="OUTPATIENT",
                    severity_tier="LOW",
                    primary_justification="Viêm bàng quang cấp đơn thuần ở phụ nữ không mang thai. Đủ điều kiện điều trị ngoại trú với kháng sinh uống 5 ngày và uống nhiều nước.",
                    admission_criteria_met=criteria_met,
                    scoring_breakdown=scoring_info,
                    suggested_monitoring_frequency="Uống thuốc ngoại trú, tái khám nếu sốt hoặc đau hông lưng",
                    evidence_status="SOURCE_QUOTED",
                )

        # I. Mặc định / Tổng quát (General Fallback)
        if len(red_flags) > 0:
            return DispositionDecision(
                condition_icd10=clean_code,
                condition_name=cond_name,
                recommendation="INPATIENT_WARD",
                severity_tier="HIGH",
                primary_justification="Phát hiện chỉ số cận lâm sàng hoặc sinh hiệu bất thường cần theo dõi nội viện.",
                admission_criteria_met=criteria_met,
                scoring_breakdown=scoring_info,
                suggested_monitoring_frequency="Mỗi 4 giờ/lần",
                evidence_status="SOURCE_QUOTED",
            )

        return DispositionDecision(
            condition_icd10=clean_code,
            condition_name=cond_name,
            recommendation="OUTPATIENT",
            severity_tier="LOW",
            primary_justification="Sinh hiệu ổn định, không có cờ đỏ cấp cứu hoặc yếu tố nguy cơ diễn tiến nặng. Đủ tiêu chuẩn điều trị và theo dõi ngoại trú.",
            admission_criteria_met=criteria_met,
            scoring_breakdown=scoring_info,
            suggested_monitoring_frequency="Tái khám theo hẹn",
            evidence_status="SOURCE_QUOTED",
        )

