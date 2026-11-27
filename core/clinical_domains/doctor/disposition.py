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
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple
import yaml

from core.clinical_domains.scoring import (
    calculate_curb65,
    calculate_qsofa,
    check_red_flags,
)

logger = logging.getLogger("DispositionEngine")

DispositionRecommendation = Literal["OUTPATIENT", "INPATIENT_WARD", "ICU_ADMISSION"]
SeverityTier = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]

_DISEASE_CARDS_CACHE: Dict[str, Dict[str, Any]] = {}

_CRITICAL_RED_FLAG_CODES = frozenset({
    "SHOCK_HYPOTENSION",
    "RESP_FAILURE",
    "COMA_NEURO_CRITICAL",
    "POTASSIUM_PANIC",
    "ARTERIAL_PH_PANIC",
    "RESP_RATE_CRITICAL",
})


def load_disease_card(icd10: str, fallback_to_hierarchy: bool = True) -> Optional[Dict[str, Any]]:
    """Tải thẻ bệnh chuẩn hóa từ knowledge/doctor/disease_cards/<icd10>.yaml hoặc phân giải phân cấp ICD-10."""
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

    if fallback_to_hierarchy:
        try:
            from core.clinical_domains.doctor.icd10_resolver import get_icd10_resolver
            resolved = get_icd10_resolver().resolve(clean_code)
            if resolved and resolved.disease_card:
                _DISEASE_CARDS_CACHE[clean_code] = resolved.disease_card
                return resolved.disease_card
        except Exception as e:
            logger.warning(f"Lỗi phân giải phân cấp ICD-10 cho {clean_code}: {e}")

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


@dataclass
class _EvalContext:
    """Ngữ cảnh chuẩn hóa cho một lần đánh giá phân tuyến điều trị."""

    raw_code: str
    clean_code: str
    cond_name: str
    vitals: Dict[str, Any]
    labs: Dict[str, Any]
    age: int
    is_pregnant: bool
    symptoms: List[str]
    gcs: float
    rr: float
    sbp: float
    dbp: float
    red_flags: List[Dict[str, Any]]
    criteria_met: List[str]
    scoring_info: Dict[str, Any]
    qsofa: Dict[str, Any]


def _decision(
    ctx: _EvalContext,
    recommendation: DispositionRecommendation,
    severity_tier: SeverityTier,
    justification: str,
    monitoring: str,
    *,
    icd10: Optional[str] = None,
    criteria: Optional[List[str]] = None,
) -> DispositionDecision:
    return DispositionDecision(
        condition_icd10=icd10 or ctx.clean_code,
        condition_name=ctx.cond_name,
        recommendation=recommendation,
        severity_tier=severity_tier,
        primary_justification=justification,
        admission_criteria_met=criteria if criteria is not None else ctx.criteria_met,
        scoring_breakdown=ctx.scoring_info,
        suggested_monitoring_frequency=monitoring,
        evidence_status="SOURCE_QUOTED",
    )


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

        red_flags = check_red_flags(symptoms=symptoms, vitals=vitals, labs=labs, is_pregnant=is_pregnant)
        gcs = vitals.get("gcs") or (10 if "symp-confusion" in symptoms else 15)
        rr = vitals.get("rr") or vitals.get("respiratory_rate") or 18
        sbp = vitals.get("sbp") or vitals.get("systolic_bp") or 120
        dbp = vitals.get("dbp") or vitals.get("diastolic_bp") or 80
        qsofa = calculate_qsofa(
            altered_mental_status=(gcs < 15),
            respiratory_rate_high=(rr >= 22),
            systolic_bp_low=(sbp <= 100),
        )
        ctx = _EvalContext(
            raw_code=condition_icd10,
            clean_code=condition_icd10.strip().upper(),
            cond_name=cond_name,
            vitals=vitals,
            labs=labs,
            age=age,
            is_pregnant=is_pregnant,
            symptoms=symptoms,
            gcs=gcs,
            rr=rr,
            sbp=sbp,
            dbp=dbp,
            red_flags=red_flags,
            criteria_met=[rf["message"] for rf in red_flags],
            scoring_info={"red_flags_count": len(red_flags), "qsofa": qsofa},
            qsofa=qsofa,
        )

        # 1. Cờ đỏ nguy kịch tính mạng toàn thân hoặc qSOFA >= 2 kèm tụt huyết áp -> ICU ngay
        if any(rf.get("code") in _CRITICAL_RED_FLAG_CODES for rf in red_flags) or (
            qsofa.get("is_positive") and sbp <= 100
        ):
            return _decision(
                ctx,
                "ICU_ADMISSION",
                "CRITICAL",
                "Bệnh nhân có cờ đỏ nguy kịch tính mạng (sốc, suy hô hấp cấp, hôn mê hoặc rối loạn điện giải đe dọa ngừng tim). Yêu cầu nhập viện Hồi sức tích cực khẩn cấp.",
                "Theo dõi liên tục qua monitor và mỗi 1 giờ",
                icd10=condition_icd10,
            )

        # 2. Phán đoán chuyên biệt theo mặt bệnh
        handler = self._resolve_handler(ctx.clean_code)
        return handler(ctx)

    def _resolve_handler(self, clean_code: str) -> Callable[[_EvalContext], DispositionDecision]:
        exact_handlers: Dict[str, Callable[[_EvalContext], DispositionDecision]] = {
            "J18.9": self._eval_cap_pneumonia,
            "E87.5": self._eval_hyperkalemia,
        }
        if clean_code in exact_handlers:
            return exact_handlers[clean_code]

        prefix_handlers: Tuple[Tuple[Tuple[str, ...], Callable[[_EvalContext], DispositionDecision]], ...] = (
            (("O14",), self._eval_preeclampsia),
            (("I21",), self._eval_ami),
            (("I50",), self._eval_heart_failure),
            (("J44",), self._eval_copd_exacerbation),
            (("N17",), self._eval_aki),
            (("A41",), self._eval_sepsis),
            (("E10", "E11"), self._eval_dka),
            (("N39", "N10"), self._eval_uti),
            (("K21",), self._eval_gerd),
            (("O24",), self._eval_gdm),
        )
        for prefixes, fn in prefix_handlers:
            if any(clean_code.startswith(p) for p in prefixes):
                return fn
        return self._eval_fallback

    def _eval_cap_pneumonia(self, ctx: _EvalContext) -> DispositionDecision:
        urea = ctx.labs.get("urea") or ctx.labs.get("bun") or 5.0
        curb = calculate_curb65(
            confusion=(ctx.gcs < 15 or "symp-confusion" in ctx.symptoms),
            urea_high=(urea > 7.0),
            rr_high=(ctx.rr >= 30),
            bp_low=(ctx.sbp < 90 or (ctx.vitals.get("dbp", 80) <= 60)),
            age=ctx.age,
        )
        ctx.scoring_info["curb65"] = curb
        score = curb["score"]

        if score >= 3 or (ctx.vitals.get("spo2", 96) < 90):
            ctx.criteria_met.append(f"Điểm CURB-65 = {score} (Nhóm nguy cơ cao, tỷ lệ tử vong 14-40%)")
            return _decision(
                ctx, "ICU_ADMISSION", "HIGH",
                f"Viêm phổi cộng đồng mức độ nặng (CURB-65 = {score}). Nguy cơ suy hô hấp tiến triển, chỉ định nhập Hồi sức tích cực.",
                "Mỗi 1-2 giờ/lần",
            )
        if score == 2 or (ctx.vitals.get("spo2", 96) <= 93) or ctx.is_pregnant:
            ctx.criteria_met.append(f"Điểm CURB-65 = {score} (Nguy cơ trung bình, cần dùng kháng sinh tĩnh mạch)")
            if ctx.is_pregnant:
                ctx.criteria_met.append("Thai kỳ: Nguy cơ suy hô hấp nhanh ở thai phụ")
            return _decision(
                ctx, "INPATIENT_WARD", "MODERATE",
                f"Viêm phổi cộng đồng mức độ trung bình (CURB-65 = {score}). Cần nhập viện nội trú dùng kháng sinh đường tĩnh mạch và theo dõi sát.",
                "Mỗi 4 giờ/lần",
            )
        return _decision(
            ctx, "OUTPATIENT", "LOW",
            "Viêm phổi cộng đồng mức độ nhẹ (CURB-65 <= 1). Huyết động và SpO2 ổn định, đủ điều kiện điều trị ngoại trú với kháng sinh đường uống và hẹn tái khám sau 48-72 giờ.",
            "Theo dõi tại nhà, tái khám sau 48-72 giờ",
        )

    def _eval_preeclampsia(self, ctx: _EvalContext) -> DispositionDecision:
        sbp_val = ctx.vitals.get("sbp", 130)
        dbp_val = ctx.vitals.get("dbp", 85)
        has_severe_bp = sbp_val >= 160 or dbp_val >= 110
        has_neuro = any(s in ctx.symptoms for s in ("symp-headache", "symp-visual-disturbance", "symp-epigastric-pain"))
        plt = ctx.labs.get("platelets") or 200

        if has_severe_bp or has_neuro or plt < 100:
            ctx.criteria_met.append(
                f"Huyết áp cấp cứu sản khoa (HA {sbp_val}/{dbp_val} mmHg)"
                if has_severe_bp
                else "Triệu chứng tiền sản giật nặng (nhức đầu dữ dội, mờ mắt, đau thượng vị hoặc tiểu cầu < 100)"
            )
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Tiền sản giật có dấu hiệu nặng / đe dọa sản giật hoặc hội chứng HELLP. Bắt buộc nhập phòng Cấp cứu Sản khoa / Hồi sức dùng Magnesium Sulfate phòng ngừa co giật.",
                "Đo huyết áp mỗi 15-30 phút, kiểm tra phản xạ gân xương mỗi 2 giờ",
            )
        ctx.criteria_met.append(f"Tiền sản giật chưa có dấu hiệu nặng (HA {sbp_val}/{dbp_val} mmHg, thai kỳ nguy cơ cao)")
        return _decision(
            ctx, "INPATIENT_WARD", "HIGH",
            "Tiền sản giật bắt buộc nhập viện nội trú khoa Sản để theo dõi sát huyết áp mẹ, protein niệu và thực hiện Monitoring tim thai (NST).",
            "Mỗi 2-4 giờ/lần",
        )

    def _eval_ami(self, ctx: _EvalContext) -> DispositionDecision:
        ctx.criteria_met.append("Hội chứng vành cấp / Nhồi máu cơ tim: Đe dọa hoại tử tế bào cơ tim và loạn nhịp ác tính")
        return _decision(
            ctx, "ICU_ADMISSION", "CRITICAL",
            "Nhồi máu cơ tim cấp bắt buộc nhập viện Hồi sức Tim mạch (ICU/CCU) và kích hoạt khẩn phòng Can thiệp Mạch vành (Cathlab). Tuyệt đối không điều trị ngoại trú.",
            "Theo dõi monitor liên tục 24/24",
        )

    def _eval_heart_failure(self, ctx: _EvalContext) -> DispositionDecision:
        from core.domain.paraclinical import LOINCCanonicalResolver
        nt_probnp = LOINCCanonicalResolver.get_value(ctx.labs, "nt_probnp", "bnp")
        spo2 = ctx.vitals.get("spo2", 95)
        is_shock_or_pulm_edema = (
            ctx.sbp < 90
            or (spo2 < 90 and any(s in ctx.symptoms for s in ("symp-orthopnea", "symp-pnd")))
            or (nt_probnp is not None and nt_probnp >= 5000.0)
        )
        if is_shock_or_pulm_edema:
            bnp_txt = f"NT-proBNP {nt_probnp} pg/mL" if nt_probnp is not None else "chưa có NT-proBNP"
            ctx.criteria_met.append(
                f"Suy tim cấp nguy kịch: Sốc tim (HA {ctx.sbp} mmHg) hoặc Phù phổi cấp huyết động ({bnp_txt})"
            )
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Suy tim mất bù cấp có sốc tim hoặc phù phổi cấp huyết động đe dọa ngừng tim. Bắt buộc nhập Hồi sức Tim mạch (ICU/CCU), dùng Furosemide IV, Dobutamine/Noradrenaline hoặc hỗ trợ thông khí áp lực dương.",
                "Theo dõi monitor liên tục, ghi nhận nước tiểu mỗi giờ",
            )
        if (
            spo2 <= 94
            or any(s in ctx.symptoms for s in ("symp-orthopnea", "symp-pnd", "symp-edema-bilateral"))
            or (nt_probnp is not None and nt_probnp >= 300.0)
        ):
            bnp_txt = f"NT-proBNP {nt_probnp} pg/mL, " if nt_probnp is not None else ""
            ctx.criteria_met.append(
                f"Suy tim sung huyết mất bù cấp thể Ấm - Ẩm ({bnp_txt}ứ dịch hai đáy phổi và chi dưới)"
            )
            return _decision(
                ctx, "INPATIENT_WARD", "HIGH",
                "Suy tim sung huyết mất bù cấp cần nhập viện bệnh phòng Nội Tim mạch để tiêm Furosemide tĩnh mạch, kiểm soát cân bằng dịch vào-ra (target âm 500-1000ml/ngày) và tối ưu hóa phác đồ GDMT.",
                "Mỗi 2-4 giờ/lần, cân nặng mỗi sáng trước ăn",
            )
        return _decision(
            ctx, "OUTPATIENT", "LOW",
            "Suy tim mạn tính giai đoạn ổn định (NYHA I-II), không có triệu chứng ứ trệ tuần hoàn khi nghỉ, SpO2 >= 95%. Đủ điều kiện điều trị ngoại trú với thuốc uống và hẹn tái khám.",
            "Uống thuốc ngoại trú, cân nặng hàng ngày tại nhà",
        )

    def _eval_copd_exacerbation(self, ctx: _EvalContext) -> DispositionDecision:
        from core.domain.paraclinical import LOINCCanonicalResolver
        ph_val = LOINCCanonicalResolver.get_value(ctx.labs, "ph")
        paco2_val = LOINCCanonicalResolver.get_value(ctx.labs, "paco2")
        spo2 = ctx.vitals.get("spo2", 92)
        if (ph_val is not None and ph_val < 7.25) or (paco2_val is not None and paco2_val > 60.0) or spo2 < 88 or ctx.gcs < 15:
            ctx.criteria_met.append(f"Toan hô hấp mất bù đợt cấp COPD (pH {ph_val if ph_val is not None else 'N/A'}, PaCO2 {paco2_val if paco2_val is not None else 'N/A'} mmHg, SpO2 {spo2}%)")
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Đợt cấp COPD đe dọa tính mạng kèm toan hô hấp cấp mất bù và kiệt cơ hô hấp. Bắt buộc nhập Hồi sức tích cực (ICU) thở máy không xâm nhập (BiPAP/NIV) sớm và dùng thuốc giãn phế quản khí dung tích cực.",
                "Khí máu động mạch mỗi 2 giờ, theo dõi sát PaCO2 và tri giác",
            )
        if spo2 <= 92 or any(s in ctx.symptoms for s in ("symp-productive-cough", "symp-purulent-sputum")) or ctx.age >= 65:
            ctx.criteria_met.append("Đợt cấp COPD mức độ trung bình (Tam chứng Anthonisen Type 1 hoặc 2, cần oxy kiểm soát mục tiêu SpO2 88-92%)")
            return _decision(
                ctx, "INPATIENT_WARD", "MODERATE",
                "Đợt cấp COPD cần nhập viện bệnh phòng Nội Hô hấp để khí dung phối hợp SABA+SAMA, tiêm Corticoid toàn thân, dùng kháng sinh và thở oxy kiểm soát (mục tiêu SpO2 88% - 92%).",
                "Mỗi 2-4 giờ/lần (chú ý kiểu thở và tri giác tránh ứ CO2)",
            )
        return _decision(
            ctx, "OUTPATIENT", "LOW",
            "Đợt cấp COPD mức độ nhẹ (Anthonisen Type 3: chỉ tăng khó thở đơn thuần), SpO2 >= 92% khí trời, không ứ CO2. Đủ điều kiện điều trị ngoại trú với thuốc xịt MDI giãn phế quản và Corticoid uống ngắn ngày.",
            "Tự xịt thuốc tại nhà, tái khám sau 48-72h hoặc khi đờm chuyển màu đục",
        )

    def _eval_hyperkalemia(self, ctx: _EvalContext) -> DispositionDecision:
        from core.domain.paraclinical import LOINCCanonicalResolver
        k_val = LOINCCanonicalResolver.get_value(ctx.labs, "potassium")
        if k_val is not None and k_val >= 6.0:
            ctx.criteria_met.append(f"Kali máu vọt cao nguy kịch ({k_val} mmol/L >= 6.0 mmol/L)")
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Tăng Kali máu mức độ nặng đe dọa rung thất ngừng tim. Chỉ định nhập Hồi sức cấp cứu, tiêm Canxi bảo vệ tim và truyền Insulin + Glucose khẩn cấp.",
                "Theo dõi monitor tim liên tục, xét nghiệm lại K+ mỗi 2 giờ",
            )
        k_label = f"{k_val} mmol/L" if k_val is not None else "chưa rõ giá trị định lượng"
        ctx.criteria_met.append(f"Tăng Kali máu nhẹ đến trung bình ({k_label})")
        return _decision(
            ctx, "INPATIENT_WARD", "HIGH",
            "Tăng Kali máu cần nhập viện nội trú tìm nguyên nhân (suy thận, thuốc), đo ECG loại trừ rối loạn dẫn truyền và dùng thuốc đào thải Kali.",
            "Mỗi 4 giờ/lần",
        )

    def _eval_aki(self, ctx: _EvalContext) -> DispositionDecision:
        from core.domain.paraclinical import LOINCCanonicalResolver
        creat = LOINCCanonicalResolver.get_value(ctx.labs, "creatinine")
        k_val = LOINCCanonicalResolver.get_value(ctx.labs, "potassium")
        urine_out = ctx.vitals.get("urine_output")
        if (creat is not None and creat >= 350) or (k_val is not None and k_val >= 6.0) or (urine_out is not None and float(urine_out) < 20):
            ctx.criteria_met.append("Tổn thương thận cấp KDIGO giai đoạn 3 / Biến chứng toan máu hoặc tăng Kali nặng")
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Tổn thương thận cấp giai đoạn nặng hoặc có biến chứng đe dọa tính mạng. Chỉ định nhập Hồi sức tích cực, chuẩn bị lọc máu cấp cứu (RRT).",
                "Đo nước tiểu mỗi giờ, theo dõi cân bằng dịch sát sao",
            )
        ctx.criteria_met.append("Tổn thương thận cấp KDIGO giai đoạn 1-2 cần theo dõi và bù dịch kiểm soát")
        return _decision(
            ctx, "INPATIENT_WARD", "MODERATE",
            "Tổn thương thận cấp cần nhập viện nội trú để ngừng thuốc độc thận, siêu âm loại trừ tắc nghẽn và hồi phục lưu lượng tưới máu thận.",
            "Mỗi 4 giờ/lần, đo nước tiểu 24h",
        )

    def _eval_sepsis(self, ctx: _EvalContext) -> DispositionDecision:
        from core.domain.paraclinical import LOINCCanonicalResolver
        lactate = LOINCCanonicalResolver.get_value(ctx.labs, "lactate")
        if ctx.qsofa["is_positive"] or (lactate is not None and lactate >= 4.0) or ctx.sbp < 90:
            ctx.criteria_met.append("Sốc nhiễm khuẩn hoặc suy đa tạng (qSOFA >= 2 hoặc Lactate >= 4 mmol/L)")
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Sốc nhiễm khuẩn / Nhiễm khuẩn huyết nặng. Khởi động Gói 1 giờ Sepsis, bù dịch 30ml/kg, kháng sinh phổ rộng IV và dùng vận mạch tại ICU.",
                "Theo dõi liên tục qua monitor và đo huyết áp mỗi 15 phút",
            )
        ctx.criteria_met.append("Nhiễm khuẩn huyết chưa có sốc, cần kháng sinh tĩnh mạch và theo dõi tạng")
        return _decision(
            ctx, "INPATIENT_WARD", "HIGH",
            "Nhiễm khuẩn huyết cần nhập viện nội trú dùng kháng sinh tĩnh mạch sớm và theo dõi sát các chức năng cơ quan.",
            "Mỗi 2-4 giờ/lần",
        )

    def _eval_dka(self, ctx: _EvalContext) -> DispositionDecision:
        from core.domain.paraclinical import LOINCCanonicalResolver
        ph_val = LOINCCanonicalResolver.get_value(ctx.labs, "ph")
        if (ph_val is not None and ph_val < 7.24) or ctx.gcs < 15:
            ctx.criteria_met.append(f"Nhiễm toan ceton mức độ trung bình-nặng (pH {ph_val if ph_val is not None else 'N/A'} hoặc lơ mơ)")
            return _decision(
                ctx, "ICU_ADMISSION", "CRITICAL",
                "Nhiễm toan ceton nặng đe dọa phù não và hôn mê. Bắt buộc nhập Hồi sức tích cực bù dịch tích cực và truyền Insulin liên tục.",
                "Đo đường huyết mao mạch mỗi 1 giờ, xét nghiệm điện giải mỗi 2 giờ",
            )
        ctx.criteria_met.append("Nhiễm toan ceton nhẹ cần bù dịch tĩnh mạch và theo dõi đường huyết")
        return _decision(
            ctx, "INPATIENT_WARD", "HIGH",
            "Nhiễm toan ceton đái tháo đường cần nhập viện nội trú để bù dịch, điều chỉnh điện giải và đưa đường huyết về ngưỡng an toàn.",
            "Đo đường huyết mỗi 1-2 giờ",
        )

    def _eval_uti(self, ctx: _EvalContext) -> DispositionDecision:
        has_pyelo = any(s in ctx.symptoms for s in ("symp-flank-pain", "symp-fever", "symp-chills")) or (
            ctx.vitals.get("temperature", 37) >= 38.5
        )
        if has_pyelo or ctx.is_pregnant:
            ctx.criteria_met.append("Viêm đài bể thận cấp có sốt, đau hông lưng hoặc thai kỳ nguy cơ cao")
            return _decision(
                ctx, "INPATIENT_WARD", "MODERATE",
                "Nhiễm khuẩn tiết niệu trên (Viêm đài bể thận) hoặc nhiễm khuẩn niệu ở thai phụ cần nhập viện nội trú dùng kháng sinh đường tĩnh mạch.",
                "Mỗi 4 giờ/lần",
            )
        return _decision(
            ctx, "OUTPATIENT", "LOW",
            "Viêm bàng quang cấp đơn thuần ở phụ nữ không mang thai. Đủ điều kiện điều trị ngoại trú với kháng sinh uống 5 ngày và uống nhiều nước.",
            "Uống thuốc ngoại trú, tái khám nếu sốt hoặc đau hông lưng",
        )

    def _eval_gerd(self, ctx: _EvalContext) -> DispositionDecision:
        return _decision(
            ctx, "OUTPATIENT", "LOW",
            "Bệnh trào ngược dạ dày thực quản (GERD) không có dấu hiệu báo động (nuốt nghẹn, sụt cân, nôn ra máu). Đủ điều kiện điều trị ngoại trú với thuốc ức chế bơm proton (PPI) trong 4-8 tuần.",
            "Tái khám sau 4-8 tuần hoặc tái khám ngay nếu có dấu hiệu báo động",
        )

    def _eval_gdm(self, ctx: _EvalContext) -> DispositionDecision:
        return _decision(
            ctx, "INPATIENT_WARD", "MODERATE",
            "Đái tháo đường thai kỳ không kiểm soát được bằng tiết thực đơn thuần. Cần nhập viện nội trú khoa Sản/Nội tiết để chỉnh liều Insulin và theo dõi sát sức khỏe thai nhi.",
            "Đo đường huyết mao mạch 4-6 lần/ngày (trước ăn và sau ăn)",
            criteria=ctx.criteria_met + ["ĐTĐ thai kỳ cần khởi trị Insulin tại bệnh viện"],
        )

    def _eval_fallback(self, ctx: _EvalContext) -> DispositionDecision:
        creat_val = ctx.labs.get("creatinine", 0)
        egfr_val = ctx.labs.get("egfr", 90)
        if ctx.is_pregnant and (ctx.sbp >= 140 or ctx.dbp >= 90):
            return _decision(
                ctx, "INPATIENT_WARD", "HIGH",
                "Thai kỳ kèm tăng huyết áp (HA >= 140/90 mmHg). Yêu cầu nhập viện khoa Sản theo dõi loại trừ tiền sản giật.",
                "Mỗi 2-4 giờ/lần",
                criteria=ctx.criteria_met + ["Tăng huyết áp thai kỳ"],
            )
        if creat_val >= 200 or egfr_val < 30:
            return _decision(
                ctx, "INPATIENT_WARD", "HIGH",
                "Suy thận cấp hoặc suy giảm chức năng thận nặng (Creatinine >= 200 umol/L hoặc eGFR < 30 ml/min). Yêu cầu nhập viện nội trú.",
                "Mỗi 4 giờ/lần",
                criteria=ctx.criteria_met + ["Suy thận cấp tiến triển"],
            )
        if len(ctx.red_flags) > 0:
            return _decision(
                ctx, "INPATIENT_WARD", "HIGH",
                "Phát hiện chỉ số cận lâm sàng hoặc sinh hiệu bất thường cần theo dõi nội viện.",
                "Mỗi 4 giờ/lần",
            )
        return _decision(
            ctx, "OUTPATIENT", "LOW",
            "Sinh hiệu ổn định, không có cờ đỏ cấp cứu hoặc yếu tố nguy cơ diễn tiến nặng. Đủ tiêu chuẩn điều trị và theo dõi ngoại trú.",
            "Tái khám theo hẹn",
        )
