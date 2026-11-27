"""
Unified Paraclinical (5 CLS Blocks) & Body System (9+1 Hệ cơ quan) Domain Contracts.
Thuộc Tầng 4 (Pure Domain Layer) — 0 phụ thuộc framework ngoài.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


BODY_SYSTEMS: List[Dict[str, str]] = [
    {"id": "CARDIOVASCULAR", "label_vi": "Tim mạch – Tuần hoàn", "short_vi": "Tim mạch"},
    {"id": "RESPIRATORY", "label_vi": "Hô hấp – Phổi & Màng phổi", "short_vi": "Hô hấp"},
    {"id": "GASTRO_HEPATIC", "label_vi": "Tiêu hóa – Gan mật", "short_vi": "Tiêu hóa · Gan"},
    {"id": "RENAL_GU", "label_vi": "Thận – Tiết niệu & Điện giải", "short_vi": "Thận · Tiết niệu"},
    {"id": "NEUROLOGICAL", "label_vi": "Thần kinh – Não bộ", "short_vi": "Thần kinh"},
    {"id": "ENDOCRINE_METABOLIC", "label_vi": "Nội tiết – Chuyển hóa", "short_vi": "Nội tiết"},
    {"id": "HEMA_IMMUNE_MSK", "label_vi": "Huyết học – Miễn dịch – CXK", "short_vi": "Huyết học · CXK"},
    {"id": "INFECTION_SYSTEMIC", "label_vi": "Nhiễm trùng toàn thân – Truyền nhiễm", "short_vi": "Truyền nhiễm"},
    {"id": "OB_NEONATAL", "label_vi": "Sản khoa & Sơ sinh", "short_vi": "Sản · Sơ sinh"},
    {"id": "OTHER_GENERAL", "label_vi": "Ngoại chấn thương – Ung bướu – Khác", "short_vi": "Khác"},
]

_SYSTEM_BY_ID: Dict[str, Dict[str, str]] = {s["id"]: s for s in BODY_SYSTEMS}


def classify_icd10_body_system(icd10: str) -> Dict[str, str]:
    """Ánh xạ mã ICD-10 về một trong 9+1 Hệ cơ quan / Bộ phận cơ thể."""
    code = str(icd10 or "").strip().upper()
    if not code:
        return _SYSTEM_BY_ID["OTHER_GENERAL"]
    letter = code[0]
    num = 0
    digits = "".join(ch for ch in code[1:3] if ch.isdigit())
    if digits:
        num = int(digits)

    if letter == "I":
        sys_id = "NEUROLOGICAL" if 60 <= num <= 69 else "CARDIOVASCULAR"
    elif letter == "J":
        sys_id = "RESPIRATORY"
    elif letter == "K":
        sys_id = "GASTRO_HEPATIC"
    elif letter == "N":
        sys_id = "RENAL_GU"
    elif letter == "G":
        sys_id = "NEUROLOGICAL"
    elif letter == "E":
        sys_id = "ENDOCRINE_METABOLIC"
    elif letter in ("D", "M"):
        sys_id = "HEMA_IMMUNE_MSK" if (letter == "M" or num >= 50) else "OTHER_GENERAL"
    elif letter in ("A", "B"):
        sys_id = "INFECTION_SYSTEMIC"
    elif letter in ("O", "P"):
        sys_id = "OB_NEONATAL"
    else:
        sys_id = "OTHER_GENERAL"
    return _SYSTEM_BY_ID[sys_id]


def resolve_case_body_systems(diagnoses: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Trả về Hệ cơ quan chính và các Hệ cơ quan phối hợp cho một danh sách chẩn đoán."""
    dx_list = diagnoses or []
    primary_dx = next((d for d in dx_list if d.get("primary") or d.get("is_primary")), dx_list[0] if dx_list else {})
    primary = classify_icd10_body_system(str(primary_dx.get("icd10") or ""))
    secondary: List[Dict[str, str]] = []
    seen = {primary["id"]}
    for d in dx_list:
        sys_info = classify_icd10_body_system(str(d.get("icd10") or ""))
        if sys_info["id"] not in seen:
            seen.add(sys_info["id"])
            secondary.append(sys_info)
    return {"primary": primary, "secondary": secondary}


# Bộ giải mã hai chiều LOINC <-> Tên xét nghiệm chuẩn hóa (tránh bỏ sót cảnh báo khi lệch key)
CANONICAL_LAB_ALIASES: Dict[str, tuple[str, ...]] = {
    "creatinine": ("2160-0", "creatinine", "creat", "cre"),
    "egfr": ("33914-3", "egfr", "gfr", "clcr"),
    "bun": ("3094-0", "bun", "urea"),
    "potassium": ("2823-3", "k", "k+", "potassium", "kali"),
    "sodium": ("2951-2", "na", "na+", "sodium", "natri"),
    "chloride": ("2075-0", "cl", "cl-", "chloride"),
    "crp": ("1988-5", "crp"),
    "procalcitonin": ("33959-8", "pct", "procalcitonin"),
    "wbc": ("6690-2", "wbc", "leukocytes"),
    "platelets": ("777-3", "plt", "platelets", "tiểu cầu"),
    "hemoglobin": ("718-7", "hb", "hgb", "hemoglobin"),
    "hematocrit": ("4544-3", "hct", "hematocrit"),
    "inr": ("6301-6", "inr", "pt_inr"),
    "lactate": ("2524-7", "lactate", "acid lactic"),
    "ast": ("1920-8", "ast", "got"),
    "alt": ("1742-6", "alt", "gpt"),
    "bilirubin": ("1975-2", "bilirubin", "tbil"),
    "albumin": ("1751-7", "albumin", "alb"),
    "troponin": ("49563-0", "10839-9", "troponin", "hs_ctnt", "hs-ctnt", "ctnt"),
    "nt_probnp": ("33762-6", "nt_probnp", "nt-probnp", "bnp"),
    "ph": ("2744-1", "ph"),
    "paco2": ("2019-8", "paco2"),
    "pao2": ("2703-7", "pao2"),
    "hco3": ("1960-4", "hco3", "bicarbonate"),
    "glucose": ("2345-7", "2339-0", "15074-8", "glucose", "glu"),
    "qtc": ("ecg_qtc", "qtc", "qtc_ms", "find_ecg_prolonged_qt"),
}

_ALIAS_TO_CANONICAL: Dict[str, str] = {
    alias: canonical
    for canonical, aliases in CANONICAL_LAB_ALIASES.items()
    for alias in aliases
}


class LOINCCanonicalResolver:
    """Bộ giải mã hai chiều giữa mã LOINC và tên định danh xét nghiệm."""

    @staticmethod
    def to_canonical(code_or_name: str) -> str:
        low = str(code_or_name or "").strip().lower()
        return _ALIAS_TO_CANONICAL.get(low, low)

    @staticmethod
    def matches(code_or_name: str, *targets: str) -> bool:
        low = str(code_or_name or "").strip().lower()
        canon = _ALIAS_TO_CANONICAL.get(low, low)
        target_norms = {t.lower().strip() for t in targets}
        target_canons = {_ALIAS_TO_CANONICAL.get(t, t) for t in target_norms}
        if canon in target_canons or low in target_norms:
            return True
        return any(len(t) >= 3 and t in low for t in target_norms)

    @staticmethod
    def get_value(labs: Optional[Dict[str, Any]], *targets: str) -> Optional[float]:
        if not isinstance(labs, dict):
            return None
        wanted: List[str] = []
        for t in targets:
            canon = _ALIAS_TO_CANONICAL.get(t.lower(), t.lower())
            wanted.extend(CANONICAL_LAB_ALIASES.get(canon, (t.lower(),)))
        lower_map = {str(k).strip().lower(): v for k, v in labs.items()}
        for w in wanted:
            if w in lower_map and lower_map[w] is not None:
                raw = lower_map[w]
                if isinstance(raw, dict):
                    raw = raw.get("value")
                elif hasattr(raw, "value"):
                    raw = raw.value
                try:
                    return float(raw) if raw is not None else None
                except (TypeError, ValueError):
                    return None
        return None


class ParaclinicalContextPacket(BaseModel):
    """Gói ngữ cảnh Cận lâm sàng chuẩn hóa 5 lớp truyền thống nhất giữa Làn 1 và Làn 2."""

    coded_findings: List[Dict[str, Any]] = Field(default_factory=list)
    temporal_delta: List[Dict[str, Any]] = Field(default_factory=list)
    discordance_with_tier_a: List[str] = Field(default_factory=list)
    reasoning_hints: Dict[str, List[str]] = Field(default_factory=dict)
    quality_status: Literal["GOOD", "SUBOPTIMAL", "ABSTAIN"] = "GOOD"
    recommended_followup_cls: List[str] = Field(default_factory=list)


ORGAN_SYSTEMS_12: List[Dict[str, str]] = [
    {"id": "CARDIOVASCULAR", "label_vi": "Tim mạch – Tuần hoàn"},
    {"id": "RESPIRATORY", "label_vi": "Hô hấp – Phổi & Màng phổi"},
    {"id": "GASTRO_HEPATIC", "label_vi": "Tiêu hóa – Gan mật"},
    {"id": "RENAL_ELECTROLYTE", "label_vi": "Thận – Điện giải & Toan kiềm"},
    {"id": "NEURO_PSYCH", "label_vi": "Thần kinh – Tâm thần & Mê sảng"},
    {"id": "ENDOCRINE_METABOLIC", "label_vi": "Nội tiết – Chuyển hóa"},
    {"id": "HEMATOLOGY_COAG", "label_vi": "Huyết học – Đông máu"},
    {"id": "INFECTION_IMMUNE", "label_vi": "Nhiễm khuẩn – Miễn dịch"},
    {"id": "MSK_SPINE", "label_vi": "Cơ xương khớp – Cột sống"},
    {"id": "DERM_SCAR", "label_vi": "Da liễu – Dị ứng thuốc nặng (SCAR)"},
    {"id": "OBGYN_PEDIATRIC", "label_vi": "Sản khoa – Nhi & Sơ sinh"},
    {"id": "ONCOLOGY_PARANEOPLASTIC", "label_vi": "Ung bướu – Hội chứng cận u"},
]


class ParaclinicalInputBundle(BaseModel):
    """Đầu vào Cận lâm sàng Đa phương thức hợp nhất 6 phân hệ cho IParaclinicalPlugin."""

    labs: Dict[str, Any] = Field(default_factory=dict)
    imaging_reports: List[Dict[str, Any]] = Field(default_factory=list)
    functional_endoscopy_reports: List[Dict[str, Any]] = Field(default_factory=list)
    microbiology_ast: List[Dict[str, Any]] = Field(default_factory=list)
    pathology_reports: List[Dict[str, Any]] = Field(default_factory=list)
    bedside_streams: Dict[str, Any] = Field(default_factory=dict)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    active_medications: List[str] = Field(default_factory=list)
    icd10: str = ""
    age: Optional[int] = None
    is_pregnant: bool = False




