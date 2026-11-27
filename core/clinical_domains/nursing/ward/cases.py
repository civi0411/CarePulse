"""Ca nội trú cho luồng theo người bệnh (PRD F2), nạp từ dữ liệu bệnh nhân chuẩn hóa của dự án.

Nguồn: data/patients/seeds/clinical_cases.json (cùng file InMemoryEncounterRepository đọc). Mỗi lần nằm viện nội trú có
`ward_case_id` là một ca. Không viết cứng ca nào trong code.

Bảo vệ định danh: thông tin đầy đủ chỉ hiển thị cho nhân viên y tế có thẩm quyền trên giao diện EMR;
luồng AI xử lý độc lập qua Zero-PHI Airlock (khử định danh trước khi đưa vào Agent/LLM).
"""
import json
from functools import lru_cache
from pathlib import Path

_here = Path(__file__).resolve()
ROOT = next((p for p in _here.parents if (p / "data" / "patients").exists()), _here.parents[4])
SEED_FILE = ROOT / "data" / "patients" / "seeds" / "clinical_cases.json"
SEX = {"male": "nam", "female": "nữ"}


def initials(full_name: str) -> str:
    parts = [w for w in str(full_name or "").split() if w]
    return ".".join(w[0].upper() for w in parts) if parts else "—"


def _case(p: dict, e: dict) -> dict:
    nursing = e.get("nursing_assessment") or {}
    year = int(str(e.get("admitted_at", ""))[:4] or 0)
    return {
        "id": e["ward_case_id"], "encounterId": e["encounter_id"], "patientId": p["patient_id"],
        "label": (p.get("full_name") or "").strip() or initials(p.get("full_name", "")), "room": e.get("room") or "", "bed": e.get("bed") or "",
        "sex": SEX.get(p.get("gender"), p.get("gender") or ""), "age": (year - int(p["dob_year"])) if year and p.get("dob_year") else None,
        "ageDays": e.get("age_days"), "weightKg": e.get("weight_kg") or p.get("weight_kg"),
        "treatmentDay": int(e.get("treatment_day") or 1), "admittedAt": e.get("admitted_at"), "dischargedAt": e.get("discharged_at"),
        "department": e.get("department") or "",
        "chiefComplaint": e.get("chief_complaint") or "", "history": e.get("history") or "",
        "diagnoses": [{"icd10": d["icd10"], "primary": bool(d.get("is_primary")), "dataTitle": d.get("title", "")} for d in e.get("diagnoses", [])],
        "vitals": dict(e.get("vitals") or {}),
        "labs": {code: float(v["value"]) for code, v in (e.get("labs") or {}).items() if isinstance(v, dict) and v.get("value") is not None},
        "previousLabs": dict(e.get("previous_labs") or {}),
        "labMeta": {code: {"name": v.get("name", code), "unit": v.get("unit", "")} for code, v in (e.get("labs") or {}).items() if isinstance(v, dict)},
        "confused": bool(e.get("confused")),
        "allergies": list(p.get("known_allergies") or []),
        "homeMeds": list(e.get("active_medications") or p.get("home_medications") or []),
        "nursing": {"braden": nursing.get("braden_score"), "morse": nursing.get("morse_score"), "notes": nursing.get("notes", "")},
        "orders": list(e.get("orders") or []),
        "pkTailWatch": e.get("pk_tail_watch"),
        "bedsideDevices": list(e.get("bedside_devices") or []),
        "diagnosticReports": list(e.get("diagnostic_reports") or []),
        "microbiologyAst": list(e.get("microbiology_ast") or []),
        "serviceRequests": list(e.get("service_requests") or []),
    }


@lru_cache(maxsize=1)
def load_cases() -> tuple[dict, ...]:
    """Các lần nằm viện nội trú có ward_case_id, theo thứ tự mã ca."""
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    out = [_case(p, e) for p in data.get("patients", []) for e in p.get("encounters", [])
           if e.get("ward_case_id") and e.get("encounter_type") == "inpatient"]
    return tuple(sorted(out, key=lambda c: c["id"]))


# Ngưỡng ổn định lâm sàng theo QĐ 4815 (knowledge/doctor/guidelines/cap_guideline_byt.yaml, step_down_criteria).
VITALS = [
    {"key": "temp", "label": "Nhiệt độ", "unit": "°C", "ref": "≤ 37,8", "bad": lambda v: v > 37.8},
    {"key": "hr", "label": "Mạch", "unit": "lần/phút", "ref": "< 100", "bad": lambda v: v >= 100},
    {"key": "sbp", "label": "Huyết áp tâm thu", "unit": "mmHg", "ref": "≥ 90", "bad": lambda v: v < 90},
    {"key": "dbp", "label": "Huyết áp tâm trương", "unit": "mmHg", "ref": "> 60", "bad": lambda v: v <= 60},
    {"key": "rr", "label": "Nhịp thở", "unit": "lần/phút", "ref": "≤ 24", "bad": lambda v: v > 24},
    {"key": "spo2", "label": "SpO₂", "unit": "%", "ref": "≥ 90", "bad": lambda v: v < 90},
]
VITALS_SOURCE = "src-by-cap-2020"
