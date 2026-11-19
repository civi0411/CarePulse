"""Ca minh họa HƯ CẤU cho luồng theo người bệnh (PRD F2). Không có họ tên, mã thật hay ngày sinh.

Mỗi ca là một lần nằm viện. Mã ICD-10 và LOINC phải có trong knowledge/shared_standards/ (test kiểm tra).
- ca-01: viêm phổi cộng đồng ngày 1, rung nhĩ đang dùng warfarin, dị ứng Penicillin, eGFR 48.
- ca-02: viêm phổi cộng đồng ngày 3, đủ tiêu chuẩn chuyển kháng sinh uống, đang dùng metformin.
- ca-03: đợt cấp COPD: kho tri thức chưa có phác đồ → AI không soạn nháp (Safe Mode), bác sĩ tự kê.
- ca-04: viêm phổi cộng đồng ngày 2 trên nền bệnh thận mạn giai đoạn 3 (eGFR 32), 81 tuổi, nguy cơ té ngã.
- ca-05: suy tim mất bù + rung nhĩ, dị ứng Sulfonamide: chưa có phác đồ → Safe Mode, bác sĩ tự kê.
"""

DEMO_CASES: list[dict] = [
    {
        "id": "ca-01", "label": "Ca minh họa 01", "room": "P.312", "bed": "G.05", "sex": "nam", "age": 67,
        "treatmentDay": 1, "admittedAt": "2026-11-18T07:40:00+07:00",
        "chiefComplaint": "Sốt, ho khạc đờm vàng 3 ngày, khó thở khi gắng sức",
        "history": "Rung nhĩ đang dùng warfarin, tăng huyết áp. Lần đầu nằm viện vì viêm phổi.",
        "diagnoses": [{"icd10": "J18.9", "primary": True}, {"icd10": "I48"}, {"icd10": "I10"}],
        "vitals": {"temp": 38.8, "hr": 102, "sbp": 118, "dbp": 72, "rr": 26, "spo2": 93},
        "labs": {"1988-5": 86.0, "6690-2": 14.2, "33914-3": 48.0, "3094-0": 7.8, "6301-6": 2.45, "777-3": 210.0},
        "confused": False,
        "allergies": ["Penicillin"],
        "homeMeds": ["Warfarin 2mg uống 18:00", "Amlodipine 5mg uống sáng"],
        "nursing": {"braden": 17, "morse": 35, "notes": "ho khạc đờm nhiều, khó thở, lo lắng, chưa biết về bệnh"},
    },
    {
        "id": "ca-02", "label": "Ca minh họa 02", "room": "P.314", "bed": "G.02", "sex": "nữ", "age": 58,
        "treatmentDay": 3, "admittedAt": "2026-11-16T10:15:00+07:00",
        "chiefComplaint": "Viêm phổi cộng đồng ngày điều trị thứ 3, hết sốt 30 giờ, ăn uống được",
        "history": "Đái tháo đường type 2 đang dùng metformin.",
        "diagnoses": [{"icd10": "J18.9", "primary": True}],
        "vitals": {"temp": 37.2, "hr": 84, "sbp": 124, "dbp": 78, "rr": 18, "spo2": 96},
        "labs": {"1988-5": 31.0, "6690-2": 8.1, "33914-3": 72.0, "3094-0": 5.1, "2823-3": 4.1},
        "previousLabs": {"1988-5": 92.0, "6690-2": 15.6},
        "admission": {"vitals": {"temp": 39.1, "hr": 112, "sbp": 108, "dbp": 66, "rr": 31, "spo2": 91},
                      "labs": {"3094-0": 7.6, "1988-5": 92.0}},
        "confused": False,
        "allergies": [],
        "homeMeds": ["Metformin 500mg uống 2 lần/ngày"],
        "nursing": {"braden": 20, "morse": 25, "notes": "ho ít đờm, tiền sử đái tháo đường"},
    },
    {
        "id": "ca-03", "label": "Ca minh họa 03", "room": "P.316", "bed": "G.07", "sex": "nam", "age": 72,
        "treatmentDay": 1, "admittedAt": "2026-11-18T05:20:00+07:00",
        "chiefComplaint": "Khó thở tăng, ho khạc đờm đục 2 ngày trên nền COPD",
        "history": "COPD 8 năm, đang dùng theophylline và salbutamol xịt.",
        "diagnoses": [{"icd10": "J44.1", "primary": True}],
        "vitals": {"temp": 37.9, "hr": 108, "sbp": 136, "dbp": 82, "rr": 28, "spo2": 88},
        "labs": {"1988-5": 42.0, "6690-2": 12.6, "33914-3": 38.0, "3094-0": 8.4, "2823-3": 3.6},
        "confused": False,
        "allergies": [],
        "homeMeds": ["Theophylline 100mg uống 2 lần/ngày", "Salbutamol xịt khi khó thở"],
        "nursing": {"braden": 15, "morse": 50, "notes": "COPD đợt cấp, ho khạc đờm nhiều, khó thở, hạn chế vận động, lo lắng"},
    },
    {
        "id": "ca-04", "label": "Ca minh họa 04", "room": "P.318", "bed": "G.03", "sex": "nữ", "age": 81,
        "treatmentDay": 2, "admittedAt": "2026-11-17T21:05:00+07:00",
        "chiefComplaint": "Viêm phổi cộng đồng ngày điều trị thứ 2, còn sốt nhẹ, ăn kém",
        "history": "Bệnh thận mạn giai đoạn 3, tăng huyết áp. Đi lại cần người hỗ trợ.",
        "diagnoses": [{"icd10": "J18.9", "primary": True}, {"icd10": "N18.3"}, {"icd10": "I10"}],
        "vitals": {"temp": 38.1, "hr": 96, "sbp": 132, "dbp": 74, "rr": 22, "spo2": 94},
        "labs": {"1988-5": 64.0, "6690-2": 12.9, "33914-3": 32.0, "2160-0": 148.0, "3094-0": 9.1, "2823-3": 5.2, "2951-2": 134.0},
        "previousLabs": {"1988-5": 88.0, "2160-0": 139.0},
        "confused": False,
        "allergies": [],
        "homeMeds": ["Amlodipine 5mg uống sáng"],
        "nursing": {"braden": 14, "morse": 55, "notes": "ăn kém, mệt, nguy cơ té ngã, ho khạc đờm, lo lắng"},
    },
    {
        "id": "ca-05", "label": "Ca minh họa 05", "room": "P.320", "bed": "G.01", "sex": "nam", "age": 76,
        "treatmentDay": 1, "admittedAt": "2026-11-18T14:30:00+07:00",
        "chiefComplaint": "Khó thở khi nằm, phù hai chân tăng 5 ngày",
        "history": "Suy tim, rung nhĩ. Tự ý bỏ thuốc lợi tiểu 1 tuần.",
        "diagnoses": [{"icd10": "I50.9", "primary": True}, {"icd10": "I48"}],
        "vitals": {"temp": 36.8, "hr": 112, "sbp": 148, "dbp": 88, "rr": 26, "spo2": 91},
        "labs": {"33914-3": 44.0, "2160-0": 136.0, "2823-3": 3.3, "2951-2": 131.0, "6301-6": 1.4},
        "confused": False,
        "allergies": ["Sulfonamide"],
        "homeMeds": ["Furosemide 40mg uống sáng", "Bisoprolol 2.5mg uống sáng", "Apixaban 5mg uống 2 lần/ngày"],
        "nursing": {"braden": 16, "morse": 45, "notes": "suy tim, khó thở, phù, hạn chế vận động, lo lắng, thiếu kiến thức về bệnh"},
    },
]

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
