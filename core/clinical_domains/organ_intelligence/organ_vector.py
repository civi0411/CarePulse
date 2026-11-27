"""12-Organ System State Matrix (Tất định Làn 1).

Đánh giá trạng thái toàn thân theo đủ 12 hệ cơ quan chuẩn hóa trong
`core.domain.paraclinical.ORGAN_SYSTEMS_12` dựa trên Lab, Sinh hiệu,
Gói cận lâm sàng đa phương thức (`ParaclinicalContextPacket`), ICD-10 và Thuốc.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from core.domain.paraclinical import LOINCCanonicalResolver, ORGAN_SYSTEMS_12

OrganStatus = Literal["STABLE", "ABNORMAL", "CRITICAL", "UNKNOWN"]
_MarkFn = Callable[[str, str, str, Optional[str]], None]


class OrganStateItem(BaseModel):
    """Trạng thái của một hệ cơ quan trong 12 hệ cơ quan CarePulse."""

    organ_id: str
    label_vi: str
    status: OrganStatus = "UNKNOWN"
    signals: List[str] = Field(default_factory=list)
    active_alerts: List[str] = Field(default_factory=list)


def _eval_cardio_resp(
    lab_map: Dict[str, Any],
    vital_map: Dict[str, Any],
    meds_low: str,
    icd_up: str,
    sym_low: str,
    mark: _MarkFn,
    conds: List[str],
) -> None:
    hr = LOINCCanonicalResolver.get_value(vital_map, "heart_rate") or vital_map.get("hr") or vital_map.get("pulse")
    sbp = LOINCCanonicalResolver.get_value(vital_map, "sbp") or vital_map.get("bp_systolic")
    trop = LOINCCanonicalResolver.get_value(lab_map, "troponin")
    bnp = LOINCCanonicalResolver.get_value(lab_map, "nt_probnp") or LOINCCanonicalResolver.get_value(lab_map, "bnp")
    qtc, lvef = lab_map.get("qtc_ms"), lab_map.get("lvef")
    if any(x is not None for x in (hr, sbp, trop, bnp, qtc, lvef)):
        mark("CARDIOVASCULAR", "STABLE", "cardiac_monitored", None)
    if trop is not None and float(trop) > 50:
        mark("CARDIOVASCULAR", "CRITICAL", f"Troponin={trop}", "Tổn thương cơ tim cấp")
    if bnp is not None and float(bnp) >= 900:
        mark("CARDIOVASCULAR", "ABNORMAL", f"NT-proBNP={bnp}", None)
        conds.append("hfref_or_fluid_overload")
    if lvef is not None and float(lvef) <= 40:
        mark("CARDIOVASCULAR", "ABNORMAL", f"LVEF={lvef}%", None)
        conds.append("hfref_or_fluid_overload")
    if sbp is not None and float(sbp) < 90:
        mark("CARDIOVASCULAR", "CRITICAL", f"SBP={sbp}", "Tụt huyết áp < 90 mmHg")
    if qtc is not None and float(qtc) >= 500:
        mark("CARDIOVASCULAR", "CRITICAL", f"QTc={qtc}ms", "QTc kéo dài nguy kịch >= 500ms")
    if "propranolol" in meds_low or "carvedilol" in meds_low:
        conds.append("beta_blocker_nonselective")
    if any(k in meds_low for k in ("warfarin", "rivaroxaban", "apixaban", "dabigatran", "heparin", "enoxaparin", "aspirin", "clopidogrel")):
        conds.append("anticoagulant_or_dapt")
    if any(k in meds_low for k in ("enalapril", "lisinopril", "perindopril", "losartan", "valsartan", "spironolactone")):
        conds.append("hf_acei_arb_mra")

    spo2 = LOINCCanonicalResolver.get_value(vital_map, "spo2") or lab_map.get("spo2")
    rr = vital_map.get("rr") or vital_map.get("resp_rate")
    fev1_fvc = lab_map.get("fev1_fvc")
    if any(x is not None for x in (spo2, rr, fev1_fvc)):
        mark("RESPIRATORY", "STABLE", "resp_monitored", None)
    if spo2 is not None and float(spo2) < 90:
        mark("RESPIRATORY", "CRITICAL", f"SpO2={spo2}%", "Giảm oxy máu nặng SpO2 < 90%")
    if rr is not None and float(rr) >= 30:
        mark("RESPIRATORY", "CRITICAL", f"RR={rr}/ph", "Thở nhanh >= 30 lần/phút")
    if fev1_fvc is not None and float(fev1_fvc) < 0.70:
        mark("RESPIRATORY", "ABNORMAL", f"FEV1/FVC={fev1_fvc}", None)
        conds.append("copd_exacerbation")
    if "J44" in icd_up or "copd" in sym_low or "hen" in sym_low:
        mark("RESPIRATORY", "ABNORMAL", f"icd:{icd_up or 'COPD'}", None)
        conds.append("copd_exacerbation")


def _eval_gastro_renal(
    lab_map: Dict[str, Any],
    findings: List[Dict[str, Any]],
    icd_up: str,
    sym_low: str,
    foley_ml_kg_h: Optional[float],
    mark: _MarkFn,
    conds: List[str],
) -> None:
    alt = LOINCCanonicalResolver.get_value(lab_map, "alt")
    ast = LOINCCanonicalResolver.get_value(lab_map, "ast")
    bili = LOINCCanonicalResolver.get_value(lab_map, "bilirubin")
    alb = LOINCCanonicalResolver.get_value(lab_map, "albumin")
    if any(x is not None for x in (alt, ast, bili, alb)):
        mark("GASTRO_HEPATIC", "STABLE", "hepatic_monitored", None)
    if (alt is not None and float(alt) >= 120) or (bili is not None and float(bili) >= 35):
        mark("GASTRO_HEPATIC", "ABNORMAL", f"ALT={alt}/Bili={bili}", None)
    if "K70" in icd_up or "K74" in icd_up or "xơ gan" in sym_low or "cổ trướng" in sym_low:
        mark("GASTRO_HEPATIC", "ABNORMAL", "cirrhosis_ascites", None)
        conds.append("decompensated_cirrhosis_ascites")
    gi_codes = ("FIND_ENDO_FORREST_IA_IB", "FIND_ENDO_FORREST_IIA_IIB", "FIND_ENDO_ESOPHAGEAL_VARICES_BLEED")
    if any(str(f.get("code")) in gi_codes for f in findings) or any(k in sym_low for k in ("xuất huyết tiêu hóa", "nôn ra máu", "phân đen")):
        mark("GASTRO_HEPATIC", "CRITICAL", "gi_bleeding_active", "Xuất huyết tiêu hóa cấp")
        conds.append("gi_bleeding_active")

    cr = LOINCCanonicalResolver.get_value(lab_map, "creatinine")
    k_val = LOINCCanonicalResolver.get_value(lab_map, "k")
    na_val = LOINCCanonicalResolver.get_value(lab_map, "na")
    if any(x is not None for x in (cr, k_val, na_val, foley_ml_kg_h)):
        mark("RENAL_ELECTROLYTE", "STABLE", "renal_monitored", None)
    if cr is not None and float(cr) >= 150:
        mark("RENAL_ELECTROLYTE", "CRITICAL" if float(cr) >= 300 else "ABNORMAL", f"Creatinine={cr}", None)
        conds.extend(["aki_or_hyperkalemia", "creatinine_surge_or_hyponatremia"])
    if foley_ml_kg_h is not None and float(foley_ml_kg_h) < 0.5:
        mark("RENAL_ELECTROLYTE", "CRITICAL", f"Foley={foley_ml_kg_h}ml/kg/h", "Thiểu niệu KDIGO")
        conds.append("aki_or_hyperkalemia")
    if k_val is not None and (float(k_val) >= 5.5 or float(k_val) <= 3.0):
        mark("RENAL_ELECTROLYTE", "CRITICAL" if (float(k_val) >= 6.0 or float(k_val) <= 2.5) else "ABNORMAL", f"K+={k_val}", None)
        if float(k_val) >= 5.5:
            conds.append("aki_or_hyperkalemia")
    if na_val is not None and (float(na_val) <= 125 or float(na_val) >= 150):
        mark("RENAL_ELECTROLYTE", "CRITICAL", f"Na+={na_val}", "Rối loạn Natri nặng")
        if float(na_val) <= 125:
            conds.extend(["hyponatremia_severe", "creatinine_surge_or_hyponatremia"])


def _eval_neuro_endo_heme(
    lab_map: Dict[str, Any],
    vital_map: Dict[str, Any],
    findings: List[Dict[str, Any]],
    meds_low: str,
    sym_low: str,
    mark: _MarkFn,
    conds: List[str],
) -> None:
    gcs, nh3 = vital_map.get("gcs") or lab_map.get("gcs"), LOINCCanonicalResolver.get_value(lab_map, "nh3")
    if gcs is not None or nh3 is not None:
        mark("NEURO_PSYCH", "STABLE", "neuro_monitored", None)
    if gcs is not None and float(gcs) <= 12:
        mark("NEURO_PSYCH", "CRITICAL" if float(gcs) <= 8 else "ABNORMAL", f"GCS={gcs}", None)
        conds.extend(["neuro_altered_mental_status", "delirium_or_hypercapnia"])
    if any(k in sym_low for k in ("lú lẫn", "sảng", "hôn mê", "yếu liệt", "đột quỵ", "chóng mặt")):
        mark("NEURO_PSYCH", "ABNORMAL", "neuro_symptoms", None)
        conds.extend(["neuro_altered_mental_status", "delirium_or_hypercapnia"])
    if any(k in meds_low for k in ("diazepam", "lorazepam", "midazolam", "alprazolam", "morphine", "fentanyl")):
        conds.append("benzodiazepine_or_opioid")

    glu, hba1c = LOINCCanonicalResolver.get_value(lab_map, "glucose"), LOINCCanonicalResolver.get_value(lab_map, "hba1c")
    if glu is not None or hba1c is not None:
        mark("ENDOCRINE_METABOLIC", "STABLE", "endocrine_monitored", None)
    if glu is not None and (float(glu) < 3.9 or float(glu) >= 14.0):
        mark("ENDOCRINE_METABOLIC", "CRITICAL" if float(glu) < 3.0 or float(glu) >= 20 else "ABNORMAL", f"Glucose={glu}", None)
        if float(glu) >= 14.0:
            conds.append("glucose_high_or_hba1c_high")
    if hba1c is not None and float(hba1c) > 9.0:
        mark("ENDOCRINE_METABOLIC", "ABNORMAL", f"HbA1c={hba1c}%", None)
        conds.append("glucose_high_or_hba1c_high")
    if any(k in meds_low for k in ("methylprednisolone", "prednisolone", "dexamethasone", "hydrocortisone")):
        conds.append("systemic_steroid")

    plt = LOINCCanonicalResolver.get_value(lab_map, "plt") or LOINCCanonicalResolver.get_value(lab_map, "platelet")
    hb, inr = LOINCCanonicalResolver.get_value(lab_map, "hemoglobin") or lab_map.get("hb"), LOINCCanonicalResolver.get_value(lab_map, "inr")
    if any(x is not None for x in (plt, hb, inr)):
        mark("HEMATOLOGY_COAG", "STABLE", "hema_monitored", None)
    if plt is not None:
        plt_gl = float(plt) / 1000.0 if float(plt) >= 1000 else float(plt)
        if plt_gl < 50:
            mark("HEMATOLOGY_COAG", "CRITICAL", f"PLT={plt_gl:.1f}G/L", "Giảm tiểu cầu nặng < 50 G/L")
            conds.append("severe_thrombocytopenia")
    if hb is not None and float(hb) < 80:
        mark("HEMATOLOGY_COAG", "CRITICAL" if float(hb) < 70 else "ABNORMAL", f"Hb={hb}g/L", None)
    if inr is not None and float(inr) >= 4.0:
        mark("HEMATOLOGY_COAG", "CRITICAL", f"INR={inr}", "Quá liều kháng đông INR >= 4.0")
    if any(str(f.get("code")) in ("FIND_DVT_PROXIMAL", "FIND_PE_SADDLE_OR_SEGMENTAL") for f in findings):
        conds.append("vte_or_dvt")


def _eval_inf_msk_derm_onc(
    lab_map: Dict[str, Any],
    findings: List[Dict[str, Any]],
    meds_low: str,
    icd_up: str,
    sym_low: str,
    age: Optional[int],
    is_pregnant: bool,
    mark: _MarkFn,
    conds: List[str],
) -> None:
    lac = LOINCCanonicalResolver.get_value(lab_map, "lactate")
    pct = LOINCCanonicalResolver.get_value(lab_map, "pct")
    wbc = LOINCCanonicalResolver.get_value(lab_map, "wbc")
    if any(x is not None for x in (lac, pct, wbc)):
        mark("INFECTION_IMMUNE", "STABLE", "infection_monitored", None)
    if (lac is not None and float(lac) >= 2.0) or (pct is not None and float(pct) >= 2.0):
        mark("INFECTION_IMMUNE", "CRITICAL" if (lac and float(lac) >= 4.0) else "ABNORMAL", f"Lactate={lac}/PCT={pct}", None)
        conds.append("sepsis_or_lactate_high")

    ck = LOINCCanonicalResolver.get_value(lab_map, "ck") or lab_map.get("cpk")
    if ck is not None:
        mark("MSK_SPINE", "CRITICAL" if float(ck) >= 1000 else "STABLE", f"CK={ck}", None)
    if any(k in sym_low for k in ("đau lưng dữ dội", "liệt hai chân", "chèn ép tủy", "cauda equina")):
        mark("MSK_SPINE", "CRITICAL", "red_flag_spine", "Cảnh báo đỏ cột sống / chèn ép tủy")

    if any(k in sym_low for k in ("bóng nước", "tróc da", "stevens-johnson", "ban đỏ toàn thân", "mày đay", "phù mạch")):
        mark("DERM_SCAR", "CRITICAL", "scar_mucocutaneous", "Nghi phản ứng dị ứng thuốc nặng (SCAR/SJS/TEN)")
    elif "phát ban" in sym_low or "ngứa" in sym_low:
        mark("DERM_SCAR", "ABNORMAL", "skin_rash", None)

    if is_pregnant:
        mark("OBGYN_PEDIATRIC", "ABNORMAL", "pregnancy_active", "Phụ nữ mang thai — áp dụng bộ lọc chống chỉ định thai kỳ")
        conds.append("is_pregnant")
        if any(k in meds_low for k in ("warfarin", "enalapril", "losartan", "valproate", "methotrexate")):
            conds.append("teratogen_or_high_radiation")
    elif age is not None and age < 16:
        mark("OBGYN_PEDIATRIC", "STABLE", f"pediatric_age_{age}", None)

    has_malig = any(str(f.get("code")) == "FIND_PATH_MALIGNANCY" for f in findings)
    if icd_up.startswith("C") or has_malig:
        mark("ONCOLOGY_PARANEOPLASTIC", "CRITICAL" if has_malig else "ABNORMAL", "malignancy_evidence", None)
    elif any(k in sym_low for k in ("sụt cân không rõ nguyên nhân", "hạch to toàn thân")):
        mark("ONCOLOGY_PARANEOPLASTIC", "ABNORMAL", "constitutional_b_symptoms", None)


class OrganSystemStateVector(BaseModel):
    """Ma trận trạng thái 12 hệ cơ quan đồng bộ cho Làn 1 và GraphRAG."""

    organs: Dict[str, OrganStateItem] = Field(default_factory=dict)
    stressed_organs: List[str] = Field(default_factory=list)
    critical_organs: List[str] = Field(default_factory=list)
    triggered_conditions: List[str] = Field(default_factory=list)

    @classmethod
    def evaluate(
        cls,
        *,
        labs: Optional[Dict[str, Any]] = None,
        vitals: Optional[Dict[str, Any]] = None,
        coded_findings: Optional[List[Dict[str, Any]]] = None,
        active_medications: Optional[List[str]] = None,
        icd10: str = "",
        symptoms_text: str = "",
        age: Optional[int] = None,
        is_pregnant: bool = False,
        foley_ml_kg_h: Optional[float] = None,
    ) -> "OrganSystemStateVector":
        """Tổng hợp 12 hệ cơ quan hoàn toàn tất định (<5ms, 0% LLM)."""
        lab_map, vital_map, findings = labs or {}, vitals or {}, coded_findings or []
        meds_low = " ".join(str(m).lower() for m in (active_medications or []))
        icd_up, sym_low = (icd10 or "").upper(), (symptoms_text or "").lower()
        buckets = {o["id"]: {"signals": [], "alerts": [], "severity": "UNKNOWN"} for o in ORGAN_SYSTEMS_12}

        def _mark(organ_id: str, level: str, signal: str, alert: Optional[str] = None) -> None:
            b = buckets.get(organ_id)
            if not b:
                return
            rank = {"UNKNOWN": 0, "STABLE": 1, "ABNORMAL": 2, "CRITICAL": 3}
            if rank.get(level, 0) > rank.get(b["severity"], 0):
                b["severity"] = level
            if signal and signal not in b["signals"]:
                b["signals"].append(signal)
            if alert and alert not in b["alerts"]:
                b["alerts"].append(alert)

        for f in findings:
            org, sev = str(f.get("organ_system") or ""), str(f.get("severity") or "").lower()
            lvl = "CRITICAL" if sev == "critical" else ("ABNORMAL" if sev in ("high", "moderate") else "STABLE")
            if org in buckets:
                _mark(org, lvl, str(f.get("code") or ""), f.get("label_vi") if lvl == "CRITICAL" else None)

        conds: List[str] = []
        _eval_cardio_resp(lab_map, vital_map, meds_low, icd_up, sym_low, _mark, conds)
        _eval_gastro_renal(lab_map, findings, icd_up, sym_low, foley_ml_kg_h, _mark, conds)
        _eval_neuro_endo_heme(lab_map, vital_map, findings, meds_low, sym_low, _mark, conds)
        _eval_inf_msk_derm_onc(lab_map, findings, meds_low, icd_up, sym_low, age, is_pregnant, _mark, conds)

        organs_out = {
            o["id"]: OrganStateItem(
                organ_id=o["id"],
                label_vi=o["label_vi"],
                status=buckets[o["id"]]["severity"],  # type: ignore[arg-type]
                signals=buckets[o["id"]]["signals"],
                active_alerts=buckets[o["id"]]["alerts"],
            )
            for o in ORGAN_SYSTEMS_12
        }
        return cls(
            organs=organs_out,
            stressed_organs=[oid for oid, it in organs_out.items() if it.status in ("ABNORMAL", "CRITICAL")],
            critical_organs=[oid for oid, it in organs_out.items() if it.status == "CRITICAL"],
            triggered_conditions=list(dict.fromkeys(conds)),
        )
