-- ============================================================================
-- CAREPULSE HOSPITAL EMR & PATIENT DATABASE SCHEMA (DDL)
-- Tiêu chuẩn Cơ sở Dữ liệu Bệnh nhân & Hồ sơ Nội trú Chuẩn hóa
-- ============================================================================

-- 1. BẢNG BỆNH NHÂN (PATIENT DEMOGRAPHICS & CHRONIC PROFILE)
CREATE TABLE IF NOT EXISTS patients (
    patient_id TEXT PRIMARY KEY,             -- Mã định danh bệnh nhân (vd: P-VN-0042)
    national_id_hash TEXT,                   -- Mã băm CCCD/Định danh (Zero-PHI)
    full_name TEXT NOT NULL,                 -- Họ và tên bệnh nhân
    dob_year INTEGER NOT NULL,               -- Năm sinh
    gender TEXT CHECK(gender IN ('male', 'female', 'other')) DEFAULT 'male',
    blood_type TEXT DEFAULT 'O+',            -- Nhóm máu (vd: A+, B+, O+, AB+)
    chronic_conditions TEXT,                 -- JSON array: [{"icd10": "I10", "title": "Tăng huyết áp"}]
    known_allergies TEXT,                    -- JSON array: ["Penicillin", "Aspirin"]
    home_medications TEXT,                   -- JSON array: ["Amlodipine 5mg", "Metformin 500mg"]
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. BẢNG ĐỢT KHÁM & ĐIỀU TRỊ NỘI TRÚ (ENCOUNTERS)
CREATE TABLE IF NOT EXISTS encounters (
    encounter_id TEXT PRIMARY KEY,           -- Mã đợt khám (vd: enc-V2611-0042-01)
    patient_id TEXT NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    ward_id TEXT,                            -- Mã khoa phòng (vd: WARD-INTERNAL-01)
    bed_number TEXT,                         -- Số giường bệnh (vd: B-302)
    encounter_type TEXT CHECK(encounter_type IN ('inpatient', 'outpatient', 'emergency')) DEFAULT 'inpatient',
    admitted_at TIMESTAMP NOT NULL,          -- Thời gian nhập viện
    discharged_at TIMESTAMP,                 -- Thời gian xuất viện (NULL nếu đang nằm viện)
    current_stage TEXT NOT NULL DEFAULT 'intake', -- intake, diagnosis, orders, monitoring, discharge
    treatment_day INTEGER DEFAULT 1,         -- Ngày điều trị thứ N
    attending_physician TEXT,                -- Bác sĩ điều trị phụ trách
    primary_nurse TEXT,                      -- Điều dưỡng trưởng ca
    gate_status TEXT,                        -- JSON: trạng thái 4 cổng Human Gate (GATE_3, GATE_4, GATE_6, GATE_5)
    data_json TEXT,                          -- Snapshot toàn văn phục vụ hoàn nguyên nhanh
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. BẢNG THEO DÕI SINH HIỆU LÂM SÀNG (PATIENT VITAL SIGNS)
CREATE TABLE IF NOT EXISTS patient_vitals (
    vital_id INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    recorded_by TEXT,                        -- Mã nhân viên y tế đo
    temp REAL,                               -- Thân nhiệt (°C)
    hr INTEGER,                              -- Nhịp tim (lần/phút)
    sbp INTEGER,                             -- Huyết áp tâm thu (mmHg)
    dbp INTEGER,                             -- Huyết áp tâm trương (mmHg)
    rr INTEGER,                              -- Nhịp thở (lần/phút)
    spo2 INTEGER                             -- Độ bão hòa oxy ngoại vi (%)
);

-- 4. BẢNG KẾT QUẢ XÉT NGHIỆM CẬN LÂM SÀNG (PATIENT LAB RESULTS)
CREATE TABLE IF NOT EXISTS patient_labs (
    lab_id INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    loinc_code TEXT NOT NULL,                -- Mã LOINC quốc tế (vd: 1988-5 cho CRP, 26464-8 cho WBC)
    test_name TEXT NOT NULL,                 -- Tên xét nghiệm (vd: CRP, WBC, eGFR, Creatinine, INR)
    value REAL NOT NULL,                     -- Giá trị định lượng
    unit TEXT,                               -- Đơn vị đo (mg/L, 10^9/L, mL/min/1.73m2)
    reference_range TEXT,                    -- Khoảng tham chiếu bình thường
    flag TEXT CHECK(flag IN ('normal', 'high', 'low', 'critical')) DEFAULT 'normal',
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. BẢNG CHẨN ĐOÁN LÂM SÀNG (PATIENT CLINICAL DIAGNOSES)
CREATE TABLE IF NOT EXISTS patient_diagnoses (
    diag_id INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    icd10_code TEXT NOT NULL,                -- Mã ICD-10 (vd: J18.9, I48, E11)
    title TEXT NOT NULL,                     -- Tên bệnh lý theo danh mục Bộ Y Tế
    is_primary BOOLEAN DEFAULT 0,            -- 1: Chẩn đoán chính; 0: Chẩn đoán phân biệt / kèm theo
    probability REAL DEFAULT 0.0,            -- Xác suất ước lượng từ AI Co-Pilot
    source_id TEXT,                          -- Mã y văn guideline dẫn chứng (vd: src-by-cap-2020)
    confirmed_by_doctor BOOLEAN DEFAULT 0,   -- Xác nhận bởi Bác sĩ tại GATE_3
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. BẢNG Y LỆNH ĐIỀU TRỊ (CLINICAL ORDERS - MEDICATIONS & INTERVENTIONS)
CREATE TABLE IF NOT EXISTS clinical_orders (
    order_id TEXT PRIMARY KEY,               -- Mã y lệnh (vd: ord-2611-001)
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    order_type TEXT CHECK(order_type IN ('medication', 'nursing', 'diet', 'lab', 'imaging')) DEFAULT 'medication',
    item_name TEXT NOT NULL,                 -- Tên thuốc / Dịch truyền / Thủ thuật
    dosage TEXT,                             -- Liều dùng (vd: 1g, 500mg, 40mg/0.4ml)
    route TEXT,                              -- Đường dùng (vd: IV, PO, SC, Khí dung)
    frequency TEXT,                          -- Tần suất (vd: q8h, q12h, q24h)
    instructions TEXT,                       -- Hướng dẫn dùng thuốc / pha truyền
    prescribed_by TEXT,                      -- Bác sĩ ra y lệnh
    status TEXT CHECK(status IN ('DRAFT', 'GATE4_SIGNED', 'DISPENSED', 'ADMINISTERED', 'CANCELLED')) DEFAULT 'DRAFT',
    safety_check_status TEXT DEFAULT 'PASSED', -- PASSED, WARNING, BLOCKED
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    signed_at TIMESTAMP
);

-- 7. BẢNG NHẬT KÝ THỰC HIỆN THUỐC 5 ĐÚNG (MEDICATION ADMINISTRATION RECORDS - MAR)
CREATE TABLE IF NOT EXISTS medication_administration_records (
    mar_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL REFERENCES clinical_orders(order_id) ON DELETE CASCADE,
    scheduled_time TIMESTAMP NOT NULL,       -- Thời điểm tiêm truyền dự kiến
    administered_time TIMESTAMP,             -- Thời điểm thực tế điều dưỡng tiêm truyền
    nurse_id TEXT NOT NULL,                  -- Mã điều dưỡng viên thực hiện
    status_5_rights TEXT CHECK(status_5_rights IN ('PASSED', 'OVERRIDDEN', 'MISMATCH')) DEFAULT 'PASSED',
    actual_dose TEXT,
    notes TEXT                               -- Ghi chú phản ứng thuốc hoặc hoãn dùng
);

-- 8. BẢNG PHIẾU CHĂM SÓC ĐIỀU DƯỠNG (NURSING CARE NOTES - MS: 09/BV-01)
CREATE TABLE IF NOT EXISTS nursing_care_notes (
    note_id TEXT PRIMARY KEY,                -- Mã phiếu chăm sóc (vd: note-09-001)
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    shift_date DATE NOT NULL,                -- Ngày trực
    shift_type TEXT CHECK(shift_type IN ('morning', 'afternoon', 'night')) DEFAULT 'morning',
    nurse_name TEXT NOT NULL,                -- Tên điều dưỡng viên lập phiếu
    dien_bien_benh TEXT NOT NULL,            -- Diễn biến người bệnh
    can_thiep_cham_soc TEXT NOT NULL,        -- Thực hiện can thiệp NANDA/NIC/SOP
    danh_gia_luong_gia TEXT NOT NULL,        -- Lượng giá kết quả người bệnh
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- CHỈ MỤC TỐI ƯU TRUY VẤN
CREATE INDEX IF NOT EXISTS idx_encounters_patient ON encounters(patient_id);
CREATE INDEX IF NOT EXISTS idx_vitals_encounter ON patient_vitals(encounter_id);
CREATE INDEX IF NOT EXISTS idx_labs_encounter ON patient_labs(encounter_id);
CREATE INDEX IF NOT EXISTS idx_orders_encounter ON clinical_orders(encounter_id);
CREATE INDEX IF NOT EXISTS idx_care_notes_encounter ON nursing_care_notes(encounter_id);

