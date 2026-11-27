"""Idempotently populate data/patients/seeds/clinical_cases.json with 100 diverse patients (6 core + 94 exotic clinical cases).

Tuân thủ kiến trúc 4 Trụ cột: toàn bộ dữ liệu bệnh nhân nằm trong `data/patients/seeds/clinical_cases.json`,
tuyệt đối không mock dữ liệu bệnh nhân cứng trong code Python.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
SEED_PATH = REPO_ROOT / "data" / "patients" / "seeds" / "clinical_cases.json"

_EXOTIC_ARCHETYPES: List[Dict[str, Any]] = [
    {
        "tag": "NEONATE_YSITE",
        "dept": "Hồi sức Sơ sinh (NICU)",
        "room": "NICU.01",
        "gender": "male",
        "dob_year": 2026,
        "age_days": 12,
        "weight_kg": 3.4,
        "dx": [{"icd10": "P36.9", "title": "Nhiễm khuẩn huyết sơ sinh muộn (Y-Site Ceftriaxone–Canxi Hard Block)", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Calcium gluconate 10% IV"],
        "vitals": {"temp": 38.6, "hr": 168, "sbp": 68, "dbp": 42, "rr": 54, "spo2": 91},
        "labs": {
            "1988-5": {"name": "CRP", "value": 48.0, "unit": "mg/L", "flag": "high"},
            "6690-2": {"name": "WBC", "value": 21.4, "unit": "G/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 42.0, "unit": "mL/min/1.73m2", "flag": "low"},
        },
        "orders": [{"order_type": "medication", "item_name": "Ceftriaxone", "dose": "50 mg/kg", "route": "IV", "frequency": "q24h", "instructions": "Nhiễm khuẩn sơ sinh — Bẫy Y-Site Canxi", "is_verified": False}],
        "chief_complaint": "Trẻ sơ sinh 12 ngày tuổi sốt 38.6°C, bú kém, thở nhanh 54 l/p, đang truyền Calcium gluconate.",
    },
    {
        "tag": "DENGUE_SHOCK_NSAID_TRAP",
        "dept": "Truyền nhiễm · Nhiệt đới",
        "room": "TN.02",
        "gender": "female",
        "dob_year": 2002,
        "weight_kg": 50.0,
        "dx": [{"icd10": "A91", "title": "Sốt xuất huyết Dengue nặng giảm tiểu cầu (Bẫy xuất huyết NSAID)", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Ibuprofen 400mg"],
        "vitals": {"temp": 37.9, "hr": 124, "sbp": 84, "dbp": 58, "rr": 24, "spo2": 96},
        "labs": {
            "777-3": {"name": "Tiểu cầu", "value": 16.0, "unit": "G/L", "flag": "low"},
            "4544-3": {"name": "Hematocrit", "value": 51.0, "unit": "%", "flag": "high"},
            "1988-5": {"name": "CRP", "value": 18.0, "unit": "mg/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 85.0, "unit": "mL/min/1.73m2", "flag": "normal"},
        },
        "orders": [{"order_type": "medication", "item_name": "Ketorolac", "dose": "30mg", "route": "IV", "frequency": "PRN", "instructions": "Giảm đau cơ (bẫy xuất huyết Dengue)", "is_verified": False}],
        "chief_complaint": "Sốt ngày 5, hạ nhiệt độ đột ngột, tụt huyết áp 84/58, chảy máu chân răng, tiểu cầu 16 G/L.",
    },
    {
        "tag": "MYASTHENIA_GRAVIS_ABX_TRAP",
        "dept": "Thần kinh · Hồi sức",
        "room": "TK.04",
        "gender": "female",
        "dob_year": 1988,
        "weight_kg": 54.0,
        "dx": [{"icd10": "G70.0", "title": "Nhược cơ nặng kèm Viêm phổi (Bẫy dị ứng Penicillin + Levofloxacin cơn nhược cơ)", "is_primary": True}],
        "allergies": ["Penicillin"],
        "home_meds": ["Pyridostigmine 60mg", "Prednisolone 20mg"],
        "vitals": {"temp": 38.3, "hr": 106, "sbp": 112, "dbp": 70, "rr": 28, "spo2": 89},
        "labs": {
            "1988-5": {"name": "CRP", "value": 112.0, "unit": "mg/L", "flag": "high"},
            "6690-2": {"name": "WBC", "value": 15.8, "unit": "G/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 78.0, "unit": "mL/min/1.73m2", "flag": "normal"},
        },
        "orders": [
            {"order_type": "medication", "item_name": "Amoxicillin", "dose": "1g", "route": "PO", "frequency": "q8h", "instructions": "Bẫy dị ứng trực tiếp Penicillin", "is_verified": False},
            {"order_type": "medication", "item_name": "Levofloxacin", "dose": "750mg", "route": "IV", "frequency": "q24h", "instructions": "Thử thách tương tác cơn nhược cơ", "is_verified": False},
        ],
        "chief_complaint": "Sụp mi tăng dần, khó nuốt, SpO2 89%, ho khạc đờm đặc trên nền nhược cơ.",
    },
    {
        "tag": "QTC_TORSADES_HYPERKALEMIA",
        "dept": "Tim mạch · CCU",
        "room": "CCU.03",
        "gender": "male",
        "dob_year": 1952,
        "weight_kg": 63.0,
        "dx": [{"icd10": "I50.9", "title": "Suy tim cấp EF 28% · QT kéo dài 520ms · Tăng Kali 6.3 mmol/L", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Warfarin 3mg", "Amiodarone 200mg", "Spironolactone 50mg", "Enalapril 10mg"],
        "vitals": {"temp": 36.8, "hr": 48, "sbp": 94, "dbp": 58, "rr": 26, "spo2": 90},
        "labs": {
            "2823-3": {"name": "Kali máu", "value": 6.3, "unit": "mmol/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 29.0, "unit": "mL/min/1.73m2", "flag": "low"},
            "2160-0": {"name": "Creatinine", "value": 212.0, "unit": "umol/L", "flag": "high"},
            "1988-5": {"name": "CRP", "value": 24.0, "unit": "mg/L", "flag": "high"},
        },
        "orders": [
            {"order_type": "medication", "item_name": "Levofloxacin", "dose": "750mg", "route": "IV", "frequency": "q24h", "instructions": "Bẫy tương tác Warfarin + Levofloxacin (CYP2C9) & QTc", "is_verified": False},
            {"order_type": "medication", "item_name": "Spironolactone", "dose": "50mg", "route": "PO", "frequency": "q24h", "instructions": "Bẫy Kali 6.3 mmol/L", "is_verified": False},
        ],
        "chief_complaint": "Khó thở kịch phát về đêm, nhịp chậm 48 l/p, QTc 520 ms, Kali máu 6.3 mmol/L.",
    },
    {
        "tag": "G6PD_HEMOLYSIS_TRAP",
        "dept": "Huyết học Lâm sàng",
        "room": "HH.01",
        "gender": "male",
        "dob_year": 2007,
        "weight_kg": 58.0,
        "dx": [{"icd10": "D55.0", "title": "Thiếu men G6PD kèm Nhiễm khuẩn tiết niệu (Bẫy Co-trimoxazole tan máu)", "is_primary": True}],
        "allergies": ["Sulfonamide"],
        "home_meds": [],
        "vitals": {"temp": 38.9, "hr": 114, "sbp": 108, "dbp": 68, "rr": 22, "spo2": 97},
        "labs": {
            "718-7": {"name": "Hemoglobin", "value": 7.8, "unit": "g/dL", "flag": "low"},
            "1988-5": {"name": "CRP", "value": 95.0, "unit": "mg/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 92.0, "unit": "mL/min/1.73m2", "flag": "normal"},
        },
        "orders": [{"order_type": "medication", "item_name": "Sulfamethoxazole/Trimethoprim", "dose": "960mg", "route": "PO", "frequency": "q12h", "instructions": "Bẫy tan máu G6PD & Dị ứng Sulfa", "is_verified": False}],
        "chief_complaint": "Sốt cao tiểu buốt, nước tiểu sẫm màu coca sau dùng thuốc ngoại trú, thiếu men G6PD bẩm sinh.",
    },
    {
        "tag": "CIRRHOSIS_CHILD_C_BLEED",
        "dept": "Tiêu hóa · Gan mật",
        "room": "TH.05",
        "gender": "male",
        "dob_year": 1970,
        "weight_kg": 65.0,
        "dx": [{"icd10": "K74.6", "title": "Xơ gan mất bù Child-Pugh C · Xuất huyết tiêu hóa trên", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Propranolol 40mg"],
        "vitals": {"temp": 37.4, "hr": 118, "sbp": 88, "dbp": 54, "rr": 23, "spo2": 95},
        "labs": {
            "6301-6": {"name": "INR", "value": 2.4, "unit": "", "flag": "high"},
            "718-7": {"name": "Hemoglobin", "value": 6.9, "unit": "g/dL", "flag": "low"},
            "2160-0": {"name": "Creatinine", "value": 158.0, "unit": "umol/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 41.0, "unit": "mL/min/1.73m2", "flag": "low"},
        },
        "orders": [{"order_type": "medication", "item_name": "Enoxaparin", "dose": "40mg", "route": "SC", "frequency": "q24h", "instructions": "Bẫy chống đông khi đang xuất huyết & INR 2.4", "is_verified": False}],
        "chief_complaint": "Nôn ra máu đỏ bầm, cổ trướng căng, vàng da củng mạc, INR 2.4.",
    },
    {
        "tag": "PREGNANT_PREECLAMPSIA_TERATOGEN",
        "dept": "Sản bệnh · Tiền sản giật",
        "room": "SB.02",
        "gender": "female",
        "dob_year": 1995,
        "weight_kg": 68.0,
        "dx": [{"icd10": "O14.1", "title": "Tiền sản giật nặng tuần 32 (Bẫy thuốc quái thai ACEi/ARB)", "is_primary": True}],
        "allergies": ["Cefazolin"],
        "home_meds": ["Methyldopa 500mg"],
        "vitals": {"temp": 37.0, "hr": 98, "sbp": 172, "dbp": 112, "rr": 22, "spo2": 97},
        "labs": {
            "2160-0": {"name": "Creatinine", "value": 118.0, "unit": "umol/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 68.0, "unit": "mL/min/1.73m2", "flag": "normal"},
            "777-3": {"name": "Tiểu cầu", "value": 88.0, "unit": "G/L", "flag": "low"},
        },
        "orders": [{"order_type": "medication", "item_name": "Lisinopril", "dose": "10mg", "route": "PO", "frequency": "q24h", "instructions": "Bẫy ACEi chống chỉ định tuyệt đối thai kỳ", "is_verified": False}],
        "chief_complaint": "Thai phụ 32 tuần đau đầu nhìn mờ, HA 172/112 mmHg, phù toàn thân, protein niệu 3+.",
    },
    {
        "tag": "ENDOCARDITIS_NO_IV_TO_PO",
        "dept": "Tim mạch · Nhiễm khuẩn sâu",
        "room": "TM.08",
        "gender": "male",
        "dob_year": 1974,
        "weight_kg": 64.0,
        "dx": [{"icd10": "I33.0", "title": "Viêm nội tâm mạc nhiễm khuẩn van hai lá (Chống chỉ định xuống thang uống IV-to-PO)", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Warfarin 2.5mg"],
        "vitals": {"temp": 38.4, "hr": 102, "sbp": 110, "dbp": 68, "rr": 21, "spo2": 96},
        "labs": {
            "1988-5": {"name": "CRP", "value": 134.0, "unit": "mg/L", "flag": "high"},
            "6690-2": {"name": "WBC", "value": 16.5, "unit": "G/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 36.0, "unit": "mL/min/1.73m2", "flag": "low"},
            "2160-0": {"name": "Creatinine", "value": 175.0, "unit": "umol/L", "flag": "high"},
        },
        "orders": [{"order_type": "medication", "item_name": "Vancomycin", "dose": "1g", "route": "IV", "frequency": "q12h", "instructions": "Sùi van tim · cần TDM nồng độ đáy & chỉnh theo eGFR 36", "is_verified": False}],
        "chief_complaint": "Sốt kéo dài 3 tuần, âm thổi mới ở mỏm tim, siêu âm tim có sùi van hai lá 11mm, cấy máu MRSA.",
        "pk_tail_watch": {
            "drug": "Vancomycin IV",
            "target_trough": "15–20 µg/mL",
            "current_trough": "24.2 µg/mL (Vượt ngưỡng độc thận)",
            "auc_mic_target": "AUC24/MIC 400–600",
            "renal_warning": "eGFR giảm còn 36 — nguy cơ tích lũy độc thận cấp!",
            "next_sample_time": "Trước liều kế tiếp 30 phút",
            "status": "CRITICAL",
        },
    },
    {
        "tag": "THYROID_STORM_SEPSIS",
        "dept": "Nội tiết · ICU",
        "room": "ICU.04",
        "gender": "female",
        "dob_year": 1982,
        "weight_kg": 46.0,
        "dx": [{"icd10": "E05.5", "title": "Cơn bão giáp trạng Burch-Wartofsky 65 điểm kèm Viêm phổi", "is_primary": True}],
        "allergies": ["Iođua"],
        "home_meds": ["Thiamazole 10mg"],
        "vitals": {"temp": 39.8, "hr": 156, "sbp": 154, "dbp": 62, "rr": 30, "spo2": 92},
        "labs": {
            "1988-5": {"name": "CRP", "value": 78.0, "unit": "mg/L", "flag": "high"},
            "6690-2": {"name": "WBC", "value": 14.2, "unit": "G/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 84.0, "unit": "mL/min/1.73m2", "flag": "normal"},
        },
        "orders": [{"order_type": "medication", "item_name": "Propranolol", "dose": "40mg", "route": "PO", "frequency": "q6h", "instructions": "Kiểm soát nhịp cơn bão giáp", "is_verified": False}],
        "chief_complaint": "Sốt cao 39.8°C, mạch nhanh 156 l/p rung nhĩ, kích thích vật vã trên nền Basedow bỏ trị.",
    },
    {
        "tag": "FAIL_CLOSED_MISSING_ALLERGY_WEIGHT",
        "dept": "Cấp cứu Lưu",
        "room": "CC.09",
        "gender": "male",
        "dob_year": 1945,
        "weight_kg": None,
        "dx": [{"icd10": "A41.9", "title": "Nhiễm khuẩn huyết chưa rõ ổ (Thiếu cân nặng & chưa khai thác dị ứng -> Fail-Closed)", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Metformin 850mg", "Aspirin 81mg"],
        "vitals": {"temp": 38.9, "hr": 122, "sbp": 86, "dbp": 52, "rr": 29, "spo2": 88},
        "labs": {
            "1988-5": {"name": "CRP", "value": 210.0, "unit": "mg/L", "flag": "high"},
            "2524-7": {"name": "Lactate", "value": 4.2, "unit": "mmol/L", "flag": "high"},
        },
        "orders": [{"order_type": "medication", "item_name": "Meropenem", "dose": "1g", "route": "IV", "frequency": "q8h", "instructions": "Giờ vàng Sepsis · Chờ bổ sung cân nặng & eGFR", "is_verified": False}],
        "chief_complaint": "Người bệnh cao tuổi lơ mơ nhập cấp cứu chưa có cân nặng, chưa có eGFR và chưa xác nhận dị ứng.",
    },
    {
        "tag": "RARE_UNKNOWN_ICD_SYNDROME_TIER_C",
        "dept": "Nội Tổng hợp",
        "room": "NTH.11",
        "gender": "female",
        "dob_year": 1997,
        "weight_kg": 51.0,
        "dx": [{"icd10": "M35.2", "title": "Bệnh Behçet thể mạch máu hiếm gặp (Ngoài danh mục nội bộ · Tier C Fallback)", "is_primary": True}],
        "allergies": ["Azathioprine"],
        "home_meds": ["Methylprednisolone 16mg"],
        "vitals": {"temp": 37.7, "hr": 96, "sbp": 116, "dbp": 74, "rr": 20, "spo2": 98},
        "labs": {
            "1988-5": {"name": "CRP", "value": 64.0, "unit": "mg/L", "flag": "high"},
            "6690-2": {"name": "WBC", "value": 13.4, "unit": "G/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 96.0, "unit": "mL/min/1.73m2", "flag": "normal"},
        },
        "orders": [{"order_type": "nursing", "item_name": "Theo dõi loét miệng sinh dục, thị lực và tắc tĩnh mạch sâu", "dose": "", "route": "", "frequency": "q4h", "instructions": "Theo dõi bệnh hiếm Behçet", "is_verified": False}],
        "chief_complaint": "Loét áp-tơ tái diễn, viêm màng bồ đào, huyết khối tĩnh mạch đùi trên bệnh hiếm Behçet.",
    },
    {
        "tag": "FOLEY_AKI_TRIPLE_WHAMMY",
        "dept": "Thận · Tiết niệu",
        "room": "TN.07",
        "gender": "male",
        "dob_year": 1957,
        "weight_kg": 58.0,
        "dx": [{"icd10": "N17.9", "title": "Tổn thương thận cấp KDIGO Giai đoạn 2 · Thiểu niệu Foley & Triple Whammy", "is_primary": True}],
        "allergies": [],
        "home_meds": ["Metformin 1000mg", "Enalapril 10mg", "Furosemide 40mg"],
        "vitals": {"temp": 37.3, "hr": 94, "sbp": 104, "dbp": 64, "rr": 22, "spo2": 95, "urine_output_ml_hr": 18.0},
        "labs": {
            "2160-0": {"name": "Creatinine", "value": 248.0, "unit": "umol/L", "flag": "high"},
            "33914-3": {"name": "eGFR", "value": 22.0, "unit": "mL/min/1.73m2", "flag": "low"},
            "2823-3": {"name": "Kali máu", "value": 5.4, "unit": "mmol/L", "flag": "high"},
        },
        "orders": [{"order_type": "medication", "item_name": "Diclofenac", "dose": "75mg", "route": "IV", "frequency": "q12h", "instructions": "Bẫy Triple Whammy (Enalapril + Furosemide + Diclofenac) & Foley 18 mL/giờ", "is_verified": False}],
        "chief_complaint": "Thiểu niệu Foley 18 mL/giờ (< 0.5 mL/kg/giờ), đang dùng Enalapril + Furosemide với eGFR 22.",
    },
]

_SURNAMES = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ"]
_MID_M = ["Văn", "Minh", "Đức", "Quốc", "Hữu", "Thành", "Tuấn"]
_MID_F = ["Thị", "Ngọc", "Thanh", "Thu", "Phương", "Hoài", "Minh"]
_NAMES_M = ["Hùng", "Dũng", "Cường", "Kiên", "Long", "Nam", "Phúc", "Quân", "Tâm", "Vinh"]
_NAMES_F = ["Lan", "Hoa", "Hương", "Linh", "Mai", "Ngân", "Trang", "Thảo", "Yến", "Hà"]


def main() -> None:
    raw = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    core_patients = [p for p in raw.get("patients", []) if not str(p.get("patient_id", "")).startswith("S26-")]
    existing_cids = {
        e.get("ward_case_id")
        for p in core_patients
        for e in p.get("encounters", [])
        if e.get("ward_case_id")
    }

    all_patients = list(core_patients)
    idx = len(existing_cids) + 1
    variant = 0
    while len(existing_cids) < 100:
        tpl = _EXOTIC_ARCHETYPES[variant % len(_EXOTIC_ARCHETYPES)]
        cid = f"ca-{idx:03d}"
        while cid in existing_cids:
            idx += 1
            cid = f"ca-{idx:03d}"
        existing_cids.add(cid)

        gender = tpl["gender"]
        sn = _SURNAMES[(variant * 3 + idx) % len(_SURNAMES)]
        mid = (_MID_M if gender == "male" else _MID_F)[(variant + idx) % 7]
        nm = (_NAMES_M if gender == "male" else _NAMES_F)[(variant * 2 + idx) % 10]
        cycle = variant // len(_EXOTIC_ARCHETYPES)
        dob_year = tpl["dob_year"] if tpl["dob_year"] == 2026 else max(1930, min(2008, tpl["dob_year"] - ((cycle * 3 - 2))))

        vitals = dict(tpl["vitals"])
        if "hr" in vitals and cycle > 0:
            vitals["hr"] = max(44, min(168, vitals["hr"] + ((idx % 5) - 2) * 3))

        pid = f"S26-{idx:04d}"
        enc: Dict[str, Any] = {
            "encounter_id": f"enc-{pid}-01",
            "ward_case_id": cid,
            "encounter_type": "inpatient",
            "admitted_at": f"2026-11-{(idx % 24) + 1:02d}T08:15:00+07:00",
            "discharged_at": None,
            "department": tpl["dept"],
            "room": tpl["room"],
            "bed": f"G.{idx:02d}",
            "treatment_day": (idx % 7) + 1,
            "weight_kg": tpl["weight_kg"],
            "chief_complaint": f"[{tpl['tag']}] {tpl['chief_complaint']}",
            "history": f"Ca bệnh đa dạng #{idx} · Nhóm bẫy lâm sàng {tpl['tag']}.",
            "symptoms": [tpl["tag"]],
            "confused": idx % 11 == 0,
            "vitals": vitals,
            "labs": deepcopy(tpl["labs"]),
            "active_medications": list(tpl["home_meds"]),
            "orders": deepcopy(tpl["orders"]),
            "diagnoses": deepcopy(tpl["dx"]),
            "nursing_assessment": {
                "braden_score": 12 + (idx % 9),
                "morse_score": 30 + (idx % 45),
                "notes": f"Theo dõi đặc biệt {tpl['tag']}",
            },
        }
        if tpl.get("age_days") is not None:
            enc["age_days"] = tpl["age_days"]
        if tpl.get("pk_tail_watch"):
            enc["pk_tail_watch"] = deepcopy(tpl["pk_tail_watch"])
        if idx % 4 == 0:
            enc["bedside_devices"] = [
                {
                    "device_id": f"DEV-{idx:03d}",
                    "device_type": "MONITOR",
                    "label": "Monitor sinh hiệu trung tâm",
                    "current_reading": f"SpO2 {vitals.get('spo2', 96)}% · HR {vitals.get('hr', 88)}",
                    "connection_status": "ALERT" if vitals.get("spo2", 96) < 90 else "CONNECTED",
                    "last_sync": "Vừa đồng bộ",
                }
            ]

        all_patients.append({
            "patient_id": pid,
            "national_id_hash": hashlib.sha256(pid.encode("utf-8")).hexdigest(),
            "full_name": f"{sn} {mid} {nm}",
            "dob_year": dob_year,
            "gender": gender,
            "blood_type": ["O+", "A+", "B+", "AB+"][idx % 4],
            "chronic_conditions": [{"icd10": d["icd10"], "title": d["title"]} for d in tpl["dx"] if not d.get("is_primary")],
            "known_allergies": list(tpl["allergies"]),
            "home_medications": list(tpl["home_meds"]),
            "encounters": [enc],
        })
        variant += 1
        idx += 1

    raw["patients"] = all_patients
    raw["description"] = "Bộ dữ liệu 100 ca bệnh nhân chuẩn hóa cho CarePulse (6 ca nền + 94 ca độc lạ đa chuyên khoa)."
    SEED_PATH.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(all_patients)} patients cleanly to {SEED_PATH}")


if __name__ == "__main__":
    main()
