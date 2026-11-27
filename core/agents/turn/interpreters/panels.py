"""4 Representative MVP Panel Interpreters (Metabolic/ABG, Hematology/Coag, Endocrine, Urinalysis/Fluid)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.agents.turn.interpreters.base import (
    IPanelInterpreter,
    PanelInterpretation,
    PanelInterpreterRegistry,
)


def _pick(labs: Dict[str, float], *keys: str) -> Optional[float]:
    for k in keys:
        if k in labs:
            return labs[k]
    return None


class MetabolicRenalAbgInterpreter(IPanelInterpreter):
    """Panel 1: Điện giải đồ, Khí máu động mạch (ABG), Anion Gap, Delta-Delta & KDIGO AKI."""

    @property
    def panel_id(self) -> str:
        return "PANEL_METABOLIC_RENAL_ABG"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Chuyển hóa · Điện giải · Khí máu & Thận"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("na", "2951-2", "k", "2823-3", "ph", "2744-1", "creatinine", "2160-0", "lactate", "2524-7"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        na = _pick(labs, "na", "sodium", "2951-2")
        cl = _pick(labs, "cl", "chloride", "2075-0")
        hco3 = _pick(labs, "hco3", "1960-4")
        ph = _pick(labs, "ph", "2744-1")
        paco2 = _pick(labs, "paco2", "2019-8")
        alb = _pick(labs, "albumin", "1751-7")
        k = _pick(labs, "k", "potassium", "kali", "2823-3")
        lactate = _pick(labs, "lactate", "2524-7")
        glucose = _pick(labs, "glucose", "2345-7", "2339-0")

        calcs: Dict[str, Any] = {}
        syndromes: List[str] = []
        findings: List[str] = []
        next_checks: List[str] = []
        severity = "NORMAL"

        # 1. Anion Gap & Albumin-corrected AG
        if na is not None and cl is not None and hco3 is not None:
            ag = round(na - (cl + hco3), 1)
            calcs["anion_gap"] = ag
            if alb is not None and alb < 40.0:
                # Albumin g/L -> g/dL (/10): +2.5*(4 - alb_gdL)
                alb_gdl = alb / 10.0 if alb > 10.0 else alb
                ag_corr = round(ag + 2.5 * (4.0 - alb_gdl), 1)
                calcs["anion_gap_corrected"] = ag_corr
                ag = ag_corr
            if ag > 16.0:
                syndromes.append("HIGH_ANION_GAP_METABOLIC_ACIDOSIS")
                findings.append(f"Toan chuyển hóa tăng khoảng trống Anion (AG = {ag} mmol/L > 16).")
                severity = "WARNING"
                delta_delta = round((ag - 12.0) / max(24.0 - hco3, 0.5), 2) if hco3 < 24.0 else None
                if delta_delta is not None:
                    calcs["delta_delta_ratio"] = delta_delta
                    if delta_delta > 2.0:
                        findings.append(f"Delta-Delta = {delta_delta} (> 2.0): gợi ý kiềm chuyển hóa đi kèm hoặc toan hô hấp mạn.")

        # 2. ABG Acid-Base
        if ph is not None:
            if ph < 7.35:
                severity = "CRITICAL" if ph < 7.20 else "WARNING"
                if paco2 is not None and paco2 > 45.0:
                    syndromes.append("RESPIRATORY_ACIDOSIS")
                    findings.append(f"Toan hô hấp (pH={ph}, PaCO2={paco2} mmHg).")
                elif hco3 is not None and hco3 < 22.0:
                    syndromes.append("METABOLIC_ACIDOSIS")
                    findings.append(f"Toan chuyển hóa (pH={ph}, HCO3-={hco3} mmol/L).")
            elif ph > 7.45:
                severity = "WARNING"
                findings.append(f"Kiềm máu (pH={ph} > 7.45).")

        # 3. Corrected Na for Hyperglycemia
        if na is not None and glucose is not None and glucose > 10.0:
            # Glucose mmol/L -> mg/dL: * 18
            glu_mg = glucose * 18.0 if glucose < 80.0 else glucose
            na_corr = round(na + 0.016 * (glu_mg - 100.0), 1)
            calcs["na_corrected_for_glucose"] = na_corr
            findings.append(f"Natri hiệu chỉnh theo đường huyết = {na_corr} mmol/L (đo {na}).")

        if k is not None and k >= 6.0:
            severity = "CRITICAL"
            syndromes.append("HYPERKALEMIA_CRITICAL")
            findings.append(f"Tăng Kali máu nguy cấp K+ = {k} mmol/L.")
            next_checks.append("Điện tâm đồ 12 chuyển đạo STAT")

        if lactate is not None and lactate >= 2.0:
            severity = "CRITICAL" if lactate >= 4.0 else "WARNING"
            syndromes.append("HYPERLACTATEMIA")
            findings.append(f"Lactate máu tăng ({lactate} mmol/L) — theo dõi tưới máu mô / sốc / MALA nếu dùng Metformin.")

        # 4. Tỷ lệ SpO2/FiO2 (S/F ratio) thay thế P/F khi chưa có PaO2
        vitals = (patient_context or {}).get("vitals") or {}
        spo2 = _pick(labs, "spo2", "59408-5") or (float(vitals["spo2"]) if isinstance(vitals.get("spo2"), (int, float)) else None)
        fio2 = _pick(labs, "fio2", "3150-0") or (float(vitals["fio2"]) if isinstance(vitals.get("fio2"), (int, float)) else None)
        if spo2 is not None and fio2 is not None and fio2 > 0:
            fio2_frac = fio2 / 100.0 if fio2 > 1.0 else fio2
            if fio2_frac > 0:
                sf_ratio = round(spo2 / fio2_frac, 1)
                calcs["spo2_fio2_ratio"] = sf_ratio
                if sf_ratio < 235.0:
                    severity = "CRITICAL"
                    syndromes.append("SEVERE_HYPOXEMIA_SF_RATIO")
                    findings.append(f"SpO2/FiO2 = {sf_ratio} (< 235) — suy hô hấp giảm oxy máu nặng tương đương PaO2/FiO2 < 200.")
                elif sf_ratio < 315.0:
                    severity = "WARNING" if severity == "NORMAL" else severity
                    syndromes.append("HYPOXEMIA_SF_RATIO")
                    findings.append(f"SpO2/FiO2 = {sf_ratio} (< 315) — giảm oxy máu cần theo dõi sát và cân nhắc khí máu động mạch.")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            calculations=calcs,
            clinical_findings=findings or ["Điện giải và thăng bằng toan kiềm trong giới hạn theo dõi."],
            recommended_next_checks=next_checks,
            source_id="src-kdigo-aki-2012",
        )


class HematologyCoagInterpreter(IPanelInterpreter):
    """Panel 2: Huyết học & Đông máu (ISTH DIC Score, Tiểu cầu/Hct Dengue, Nguy cơ xuất huyết)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_HEMATOLOGY_COAG"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Huyết học & Đông máu (DIC / HIT / Dengue)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("plt", "platelets", "777-3", "inr", "6301-6", "d_dimer", "48065-7", "hct", "4544-3", "hb", "718-7"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        plt = _pick(labs, "plt", "platelets", "777-3")
        inr = _pick(labs, "inr", "pt_inr", "6301-6")
        ddimer = _pick(labs, "d_dimer", "ddimer", "48065-7")
        fib = _pick(labs, "fibrinogen", "3255-7")
        hb = _pick(labs, "hb", "hemoglobin", "718-7")
        hct = _pick(labs, "hct", "hematocrit", "4544-3")

        calcs: Dict[str, Any] = {}
        syndromes: List[str] = []
        findings: List[str] = []
        next_checks: List[str] = []
        severity = "NORMAL"

        ctx = patient_context or {}
        ddimer_unit = str(ctx.get("ddimer_unit") or "").strip().lower()
        ddimer_type = str(ctx.get("ddimer_type") or "feu").strip().lower()
        age = ctx.get("age")
        wells_score = ctx.get("wells_score")
        has_bleeding = bool(ctx.get("active_bleeding") or ctx.get("has_bleeding"))
        icd10 = str(ctx.get("icd10") or "").upper()

        # ISTH Overt DIC Score (partial/full)
        dic_score = 0
        if plt is not None:
            plt_k = plt / 1000.0 if plt > 1000.0 else plt
            if plt_k < 50.0:
                dic_score += 2
                severity = "CRITICAL"
            elif plt_k < 100.0:
                dic_score += 1
                severity = "WARNING"
        if ddimer is not None:
            # Quy đổi chuẩn về µg/L (ng/mL): tránh lỗi cộng oan khi đơn vị là ng/mL FEU (vd: 250 ng/mL)
            is_mg_l = ("mg" in ddimer_unit) or (not ddimer_unit and ddimer < 20.0)
            ddimer_ug_l = ddimer * 1000.0 if is_mg_l else ddimer
            calcs["ddimer_ug_l"] = round(ddimer_ug_l, 1)
            mod_cutoff = 500.0 if ddimer_type == "ddu" else 1000.0
            if ddimer_ug_l >= 2000.0:
                dic_score += 3
            elif ddimer_ug_l >= mod_cutoff:
                dic_score += 2

            # Age-adjusted D-dimer (FEU: tuổi * 10 µg/L; DDU: tuổi * 5 µg/L) khi tuổi > 50 & Wells không cao
            if isinstance(age, (int, float)) and age > 50:
                adj_cutoff = float(age) * (5.0 if ddimer_type == "ddu" else 10.0)
                calcs["ddimer_age_adjusted_cutoff_ug_l"] = round(adj_cutoff, 1)
                if wells_score is not None and float(wells_score) <= 4.0:
                    if ddimer_ug_l <= adj_cutoff:
                        findings.append(
                            f"D-dimer ({ddimer_ug_l:.0f} µg/L {ddimer_type.upper()}) <= ngưỡng hiệu chỉnh theo tuổi ({adj_cutoff:.0f} µg/L) và Wells <= 4: giúp loại trừ PE."
                        )
                    else:
                        findings.append(
                            f"D-dimer ({ddimer_ug_l:.0f} µg/L {ddimer_type.upper()}) vượt ngưỡng theo tuổi ({adj_cutoff:.0f} µg/L) — chỉ định CT mạch phổi loại trừ PE."
                        )
        if inr is not None and inr > 1.5:
            dic_score += 1 if inr <= 2.0 else 2
            if has_bleeding or icd10.startswith("K92") or icd10.startswith("I61"):
                severity = "CRITICAL"
                syndromes.append("COAGULOPATHY_WITH_BLEEDING")
                findings.append(f"INR tăng ({inr}) kèm xuất huyết hoạt động — đánh giá đảo ngược kháng đông khẩn cấp.")
            elif inr >= 4.0:
                severity = "CRITICAL"
                syndromes.append("SUPRATHERAPEUTIC_INR_NO_BLEEDING")
                findings.append(f"INR tăng cao ({inr} >= 4.0) chưa ghi nhận xuất huyết — tạm ngưng kháng đông & cân nhắc Vitamin K1 theo quy trình.")
            elif icd10.startswith("K74"):
                findings.append(f"INR tăng ({inr}) trên nền xơ gan (K74.6) phản ánh tổng hợp gan, không đồng nghĩa tự bảo vệ khỏi huyết khối.")
        if fib is not None and fib < 1.0:
            dic_score += 1

        calcs["isth_dic_partial_score"] = dic_score
        if dic_score >= 5:
            severity = "CRITICAL"
            syndromes.append("OVERT_DIC_SUSPECTED")
            findings.append(f"Nghi ngờ Đông máu nội mạch rải rác (ISTH DIC score = {dic_score} >= 5).")
            next_checks.append("Định lượng Fibrinogen, aPTT và hội chẩn Huyết học khẩn")

        if hct is not None and hct >= 46.0 and plt is not None and (plt < 100.0 or (plt > 1000.0 and plt < 100000.0)):
            severity = "CRITICAL"
            syndromes.append("HEMCONCENTRATION_THROMBOCYTOPENIA")
            findings.append(f"Cô đặc máu (Hct={hct}%) kèm giảm tiểu cầu (PLT={plt}) — cờ đỏ Sốt xuất huyết Dengue chuyển nặng.")

        if hb is not None and hb < 70.0 and hb > 10.0:
            severity = "CRITICAL"
            syndromes.append("SEVERE_ANEMIA")
            findings.append(f"Thiếu máu nặng (Hb = {hb} g/L < 70) — đánh giá chỉ định truyền hồng cầu lắng.")

        active_meds = [str(m).lower() for m in (patient_context or {}).get("active_medications", [])]
        if plt is not None and (plt < 150.0 or (plt > 1000.0 and plt < 150000.0)) and any(h in m for m in active_meds for h in ("heparin", "enoxaparin")):
            syndromes.append("POSSIBLE_HIT")
            findings.append("Giảm tiểu cầu trên bệnh nhân đang dùng Heparin/LMWH — đánh giá ngay 4Ts score (HIT).")
            next_checks.append("Tính 4Ts score & xét nghiệm kháng thể PF4-Heparin")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            calculations=calcs,
            clinical_findings=findings or ["Các chỉ số huyết học và đông máu chưa ghi nhận hội chứng nguy kịch."],
            recommended_next_checks=next_checks,
            source_id="SRC_BYT_DENGUE_2023" if "HEMCONCENTRATION_THROMBOCYTOPENIA" in syndromes else "src-clinical-kg",
        )


class EndocrineMetabolicInterpreter(IPanelInterpreter):
    """Panel 3: Nội tiết & Chuyển hóa (DKA / HHS / Euglycemic DKA do SGLT2i / Bão giáp)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_ENDOCRINE_METABOLIC"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Nội tiết (DKA / HHS / Tuyến giáp)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("glucose", "2345-7", "2339-0", "hba1c", "tsh", "ft4", "ketone", "beta_ohb"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        glu = _pick(labs, "glucose", "2345-7", "2339-0")
        ph = _pick(labs, "ph", "2744-1")
        hco3 = _pick(labs, "hco3", "1960-4")
        ketone = _pick(labs, "ketone", "beta_ohb")
        na = _pick(labs, "na", "2951-2")
        tsh = _pick(labs, "tsh")
        ft4 = _pick(labs, "ft4")
        hba1c = _pick(labs, "hba1c", "4548-4")

        syndromes: List[str] = []
        findings: List[str] = []
        calcs: Dict[str, Any] = {}
        severity = "NORMAL"

        if glu is not None and glu < 3.9:
            severity = "CRITICAL"
            syndromes.append("SEVERE_HYPOGLYCEMIA")
            findings.append(f"Hạ đường huyết (Glucose = {glu} mmol/L < 3.9) — xử trí Glucose ưu trương ngay nếu có triệu chứng thần kinh.")

        # Effective serum osmolality: 2*Na + Glucose (mmol/L)
        if na is not None and glu is not None:
            eff_osm = round(2.0 * na + glu, 1)
            calcs["effective_osmolality_mosm_kg"] = eff_osm
            if eff_osm >= 320.0 and glu >= 33.3:
                severity = "CRITICAL"
                syndromes.append("HHS_CRISIS")
                findings.append(f"Tăng áp lực thẩm thấu máu nặng ({eff_osm} mOsm/kg >= 320, Glucose={glu}) — nghi ngờ HHS.")

        # DKA / Euglycemic DKA (SGLT2i)
        acidotic = (ph is not None and ph < 7.30) or (hco3 is not None and hco3 < 18.0)
        active_meds = [str(m).lower() for m in (patient_context or {}).get("active_medications", [])]
        on_sglt2i = any(s in m for m in active_meds for s in ("dapagliflozin", "empagliflozin", "canagliflozin"))
        if acidotic and ((ketone is not None and ketone >= 3.0) or (glu is not None and glu >= 13.9) or on_sglt2i):
            severity = "CRITICAL"
            if on_sglt2i and (glu is None or glu < 13.9):
                syndromes.append("EUGLYCEMIC_DKA_SGLT2I")
                findings.append("Nghi ngờ Nhiễm toan ceton đường huyết bình thường (Euglycemic DKA) liên quan SGLT2i — ngừng SGLT2i và kiểm tra ceton máu!")
            else:
                syndromes.append("DKA_CRISIS")
                findings.append("Đủ tiêu chuẩn nghi ngờ Nhiễm toan ceton đái tháo đường (DKA).")

        if tsh is not None and ft4 is not None and tsh < 0.1 and ft4 > 25.0:
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("OVERT_HYPERTHYROIDISM")
            findings.append(f"Cường giáp rõ (TSH={tsh}, FT4={ft4}) — đánh giá nguy cơ bão giáp nếu có sốt/nhịp nhanh.")

        # ADA 2024: Khởi trị / cân nhắc Insulin sớm khi HbA1c > 10% hoặc Glucose >= 16.7 mmol/L (300 mg/dL)
        if (hba1c is not None and hba1c > 10.0) or (glu is not None and glu >= 16.7):
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("ADA_2024_INSULIN_INDICATION")
            findings.append(
                f"Đường huyết tăng nặng (Glucose={glu} mmol/L, HbA1c={hba1c}%): theo ADA 2024 cần cân nhắc khởi trị Insulin sớm nếu có triệu chứng dị hóa."
            )

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            calculations=calcs,
            clinical_findings=findings or ["Chỉ số nội tiết hiện tại chưa có dấu hiệu mất bù cấp."],
            source_id="SRC_ADA_2023",
        )


class UrinalysisFluidInterpreter(IPanelInterpreter):
    """Panel 4: Nước tiểu & Dịch chọc dò (SAAG tăng áp cửa, SBP dịch báng, Protein niệu / UTI)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_URINALYSIS_FLUID"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Nước tiểu & Dịch cơ thể (UTI / SAAG / SBP)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("urine_wbc", "urine_nitrite", "urine_protein", "ascites_pmn", "ascites_albumin"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        u_wbc = _pick(labs, "urine_wbc")
        u_nit = _pick(labs, "urine_nitrite")
        u_prot = _pick(labs, "urine_protein")
        asc_pmn = _pick(labs, "ascites_pmn")
        asc_alb = _pick(labs, "ascites_albumin")
        ser_alb = _pick(labs, "albumin", "1751-7")

        syndromes: List[str] = []
        findings: List[str] = []
        calcs: Dict[str, Any] = {}
        severity = "NORMAL"

        if (u_wbc is not None and u_wbc > 10.0) or (u_nit is not None and u_nit > 0):
            severity = "WARNING"
            syndromes.append("UTI_URINALYSIS_POSITIVE")
            findings.append("Tổng phân tích nước tiểu dương tính Bạch cầu/Nitrite — đánh giá nhiễm khuẩn tiết niệu và cấy nước tiểu.")

        if u_prot is not None and u_prot >= 2.0:
            syndromes.append("SIGNIFICANT_PROTEINURIA")
            findings.append(f"Protein niệu đáng kể ({u_prot}) — lưu ý hội chứng thận hư / tiền sản giật nếu thai kỳ.")
            severity = "WARNING"

        if asc_pmn is not None and asc_pmn >= 250.0:
            severity = "CRITICAL"
            syndromes.append("SBP_DIAGNOSED")
            findings.append(f"Bạch cầu đa nhân dịch báng = {asc_pmn}/mm³ (>= 250): Xác định Viêm phúc mạc nhiễm khuẩn tiên phát (SBP)!")

        if ser_alb is not None and asc_alb is not None:
            saag = round((ser_alb - asc_alb) / 10.0 if ser_alb > 10.0 else (ser_alb - asc_alb), 2)
            calcs["saag_g_dl"] = saag
            if saag >= 1.1:
                syndromes.append("PORTAL_HYPERTENSION_SAAG")
                findings.append(f"SAAG = {saag} g/dL (>= 1.1): Dịch thấm do tăng áp lực tĩnh mạch cửa (xơ gan / suy tim).")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            calculations=calcs,
            clinical_findings=findings or ["Nước tiểu và dịch sinh học chưa ghi nhận bất thường đặc hiệu."],
            source_id="src-clinical-kg",
        )


def build_default_panel_registry() -> PanelInterpreterRegistry:
    """Khởi tạo Registry chuẩn gồm đầy đủ 10 Panel Interpreters lâm sàng."""
    from core.agents.turn.interpreters.panels_extended import (
        CardiacSepsisInterpreter,
        HepaticBiliaryInterpreter,
        ImagingFunctionalInterpreter,
        ImmunologyTumorInterpreter,
        MicrobiologyWiscaInterpreter,
        PathologyCytologyInterpreter,
    )

    reg = PanelInterpreterRegistry()
    reg.register(MetabolicRenalAbgInterpreter())
    reg.register(HematologyCoagInterpreter())
    reg.register(EndocrineMetabolicInterpreter())
    reg.register(UrinalysisFluidInterpreter())
    reg.register(HepaticBiliaryInterpreter())
    reg.register(CardiacSepsisInterpreter())
    reg.register(ImmunologyTumorInterpreter())
    reg.register(MicrobiologyWiscaInterpreter())
    reg.register(ImagingFunctionalInterpreter())
    reg.register(PathologyCytologyInterpreter())
    return reg


default_panel_registry = build_default_panel_registry()
