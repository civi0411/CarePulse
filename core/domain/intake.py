"""Normalized Clinical Intake Value Object & Normalizer (Phase 1 — Clean OOP).

Chuẩn hóa toàn vẹn 4 chiều dữ liệu đầu vào lâm sàng (Thông tin cá nhân, Triệu chứng S+/S-,
Cận lâm sàng định lượng + định tính, Tổn thương hình ảnh FIND_*) tại một điểm duy nhất,
bảo đảm không rơi dữ liệu trước khi đưa vào tầng suy luận.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class NormalizedClinicalIntake(BaseModel):
    """Value Object bất biến chứa toàn bộ dữ liệu đầu vào lâm sàng đã chuẩn hóa."""

    model_config = ConfigDict(frozen=True)

    patient_id: str = ""
    encounter_id: str = ""
    age: int = 0
    sex: str = "ALL"
    weight_kg: Optional[float] = None
    height_cm: Optional[float] = None
    bmi: Optional[float] = None
    is_pregnant: bool = False
    trimester: Optional[int] = None
    is_lactating: bool = False
    positive_symptoms: List[str] = Field(default_factory=list)
    negated_symptoms: List[str] = Field(default_factory=list)
    numeric_labs: Dict[str, float] = Field(default_factory=dict)
    qualitative_labs: Dict[str, str] = Field(default_factory=dict)
    imaging_findings: List[str] = Field(default_factory=list)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    allergies: List[str] = Field(default_factory=list)
    allergy_details: List[Dict[str, Any]] = Field(default_factory=list)
    comorbidities: List[str] = Field(default_factory=list)
    active_medications: List[str] = Field(default_factory=list)
    genetic_traits: Dict[str, Any] = Field(default_factory=dict)


class ClinicalIntakeNormalizer:
    """Bộ chuẩn hóa đầu vào lâm sàng đa phương thức (Pure Domain Service)."""

    @staticmethod
    def _normalize_sex(gender: str) -> str:
        g = (gender or "").strip().lower()
        if g in ("m", "male", "nam"):
            return "M"
        if g in ("f", "female", "nu", "nữ"):
            return "F"
        return "ALL"

    @staticmethod
    def _extract_labs(raw_labs: Dict[str, Any]) -> tuple[Dict[str, float], Dict[str, str]]:
        numeric: Dict[str, float] = {}
        qualitative: Dict[str, str] = {}
        for k, v in (raw_labs or {}).items():
            key = str(k).strip()
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                numeric[key] = float(v)
            elif isinstance(v, dict):
                if v.get("value") is not None:
                    try:
                        numeric[key] = float(v["value"])
                    except (ValueError, TypeError):
                        pass
                if v.get("text_value"):
                    qualitative[key] = str(v["text_value"]).strip()
            elif hasattr(v, "value") or hasattr(v, "text_value"):
                val = getattr(v, "value", None)
                tval = getattr(v, "text_value", None)
                if val is not None:
                    try:
                        numeric[key] = float(val)
                    except (ValueError, TypeError):
                        pass
                if tval:
                    qualitative[key] = str(tval).strip()
            elif isinstance(v, str) and v.strip():
                try:
                    numeric[key] = float(v.strip())
                except ValueError:
                    qualitative[key] = v.strip()
        return numeric, qualitative

    @staticmethod
    def _extract_imaging_findings(metadata: Dict[str, Any]) -> List[str]:
        findings: List[str] = []
        raw_finds = (metadata or {}).get("imaging_findings", [])
        if isinstance(raw_finds, list):
            for item in raw_finds:
                code = item.get("finding_code") if isinstance(item, dict) else getattr(item, "finding_code", item)
                if code and str(code) not in findings:
                    findings.append(str(code))
        for rep in (metadata or {}).get("diagnostic_reports", []) or []:
            s_finds = rep.get("structured_findings", []) if isinstance(rep, dict) else getattr(rep, "structured_findings", [])
            for sf in s_finds or []:
                code = sf.get("finding_code") if isinstance(sf, dict) else getattr(sf, "finding_code", sf)
                if code and str(code) not in findings:
                    findings.append(str(code))
        return findings

    @classmethod
    def normalize(
        cls,
        context: Any,
        nlp_extractor: Optional[Any] = None,
        narrative_extractor: Optional[Any] = None,
    ) -> NormalizedClinicalIntake:
        """Chuẩn hóa ClinicalContext thành NormalizedClinicalIntake, bảo toàn S+, S-, lab định tính và FIND_*."""
        pos_symps = list(getattr(context, "symptoms", []) or [])
        neg_symps: List[str] = list((getattr(context, "metadata", {}) or {}).get("negated_symptoms", []) or [])

        chief = getattr(context, "chief_complaint", "") or ""
        if chief and nlp_extractor is not None:
            nlp_res = nlp_extractor.extract(chief)
            for s in getattr(nlp_res, "positive_symptoms", []) or []:
                if s not in pos_symps:
                    pos_symps.append(s)
            for ns in getattr(nlp_res, "negated_symptoms", []) or []:
                if ns not in neg_symps:
                    neg_symps.append(ns)
                if ns in pos_symps:
                    pos_symps.remove(ns)

        numeric_labs, qualitative_labs = cls._extract_labs(getattr(context, "lab_results", {}) or {})
        vitals_dict: Dict[str, Any] = dict(getattr(context, "vitals", {}) or {})
        allergies_list: List[str] = list(getattr(context, "allergies", []) or [])
        comorb_list: List[str] = list(getattr(context, "comorbidities", []) or [])
        meds_list: List[str] = list(getattr(context, "active_medications", []) or [])

        # Bóc tách thêm sinh hiệu, xét nghiệm, bệnh nền, dị ứng và thuốc nội dòng qua cổng narrative_extractor truyền vào
        if chief and narrative_extractor is not None:
            nar = narrative_extractor.parse_note(chief)
            for vk, vv in (nar.get("inline_vitals") or {}).items():
                vitals_dict.setdefault(vk, vv)
            for lk, lv in (nar.get("inline_labs") or {}).items():
                numeric_labs.setdefault(lk, float(lv))
            for cm in nar.get("comorbidities") or []:
                if cm not in comorb_list:
                    comorb_list.append(cm)
            for al in nar.get("allergies") or []:
                if al not in allergies_list:
                    allergies_list.append(al)
            for hm in nar.get("home_medications_atc") or []:
                m_name = hm.get("drug") if isinstance(hm, dict) else str(hm)
                if m_name and m_name not in meds_list:
                    meds_list.append(m_name)

        meta = getattr(context, "metadata", {}) or {}
        imaging_findings = cls._extract_imaging_findings(meta)

        weight = meta.get("weight_kg")
        height = meta.get("height_cm")
        bmi = None
        if isinstance(weight, (int, float)) and isinstance(height, (int, float)) and height > 0:
            bmi = round(float(weight) / ((float(height) / 100.0) ** 2), 1)

        return NormalizedClinicalIntake(
            patient_id=getattr(context, "patient_id", "") or "",
            encounter_id=getattr(context, "encounter_id", "") or "",
            age=int(getattr(context, "age", 0) or 0),
            sex=cls._normalize_sex(getattr(context, "gender", "")),
            weight_kg=float(weight) if isinstance(weight, (int, float)) else None,
            height_cm=float(height) if isinstance(height, (int, float)) else None,
            bmi=bmi,
            is_pregnant=bool(getattr(context, "is_pregnant", False)),
            trimester=getattr(context, "trimester", None),
            is_lactating=bool(getattr(context, "is_lactating", False)),
            positive_symptoms=pos_symps,
            negated_symptoms=neg_symps,
            numeric_labs=numeric_labs,
            qualitative_labs=qualitative_labs,
            imaging_findings=imaging_findings,
            vitals=vitals_dict,
            allergies=allergies_list,
            allergy_details=list(getattr(context, "allergy_details", []) or []),
            comorbidities=comorb_list,
            active_medications=meds_list,
            genetic_traits=dict(getattr(context, "genetic_traits", {}) or {}),
        )

