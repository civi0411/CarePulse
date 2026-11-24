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
    patient_name TEXT,                       -- Họ tên người bệnh
    age INTEGER,                             -- Tuổi tại thời điểm khám
    gender TEXT,                             -- Giới tính (male/female/other)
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

-- 4. BẢNG KẾT QUẢ XÉT NGHIỆM CẬN LÂM SÀNG ĐA MÔ THỨC (PATIENT LAB RESULTS)
-- Hỗ trợ Xét nghiệm Máu, Nước tiểu, Dịch cơ thể (màng phổi, não tủy, màng bụng), Đờm, Phân
CREATE TABLE IF NOT EXISTS patient_labs (
    lab_id INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    request_id TEXT REFERENCES service_requests(request_id),
    loinc_code TEXT NOT NULL,                -- Mã LOINC quốc tế (vd: 1988-5 cho CRP, 2888-6 cho Protein niệu)
    test_name TEXT NOT NULL,                 -- Tên xét nghiệm (vd: CRP, WBC, eGFR, UPCR, Ceton niệu)
    value REAL,                              -- Giá trị định lượng (có thể NULL nếu là định tính)
    text_value TEXT,                         -- Kết quả định tính / bán định lượng (vd: "Dương tính (3+)", "Song cầu Gram dương")
    unit TEXT,                               -- Đơn vị đo (mg/L, 10^9/L, mg/mg, mmol/L)
    reference_range TEXT,                    -- Khoảng tham chiếu bình thường
    flag TEXT CHECK(flag IN ('normal', 'high', 'low', 'critical')) DEFAULT 'normal',
    modality TEXT CHECK(modality IN ('blood_lab', 'urine_lab', 'fluid_lab', 'microbiology')) DEFAULT 'blood_lab',
    specimen_type TEXT DEFAULT 'blood',      -- blood, urine, sputum, pleural_fluid, csf, ascitic_fluid, stool
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4b. BẢNG PHIẾU CHỈ ĐỊNH CẬN LÂM SÀNG CỦA BÁC SĨ (PHYSICIAN SERVICE REQUESTS / CPOE)
-- Mọi xét nghiệm, CĐHA, thăm dò chức năng đều phải xuất phát từ một chỉ định có lý do lâm sàng
CREATE TABLE IF NOT EXISTS service_requests (
    request_id TEXT PRIMARY KEY,             -- Mã phiếu chỉ định (vd: req-0042-cxr-01, req-0042-bc-01)
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    service_code TEXT NOT NULL,              -- Mã dịch vụ kỹ thuật bệnh viện / LOINC
    service_name TEXT NOT NULL,              -- Tên kỹ thuật chỉ định (vd: "X-quang ngực thẳng", "Cấy máu 2 vị trí")
    modality TEXT CHECK(modality IN ('blood_lab', 'urine_lab', 'fluid_lab', 'microbiology', 'imaging', 'functional')) NOT NULL,
    category TEXT,                           -- Phân nhóm (vd: 'Biomarker STAT', 'Cấy vi sinh trước KS', 'Chẩn đoán hình ảnh')
    priority TEXT CHECK(priority IN ('STAT', 'URGENT', 'ROUTINE')) DEFAULT 'ROUTINE',
    specimen_source TEXT,                    -- Bệnh phẩm: Máu tĩnh mạch, Máu động mạch, Nước tiểu giữa dòng, Đờm...
    clinical_indication TEXT,                -- Lý do chỉ định lâm sàng (vd: "Sốt cao, ho đờm đục, nghi ngờ viêm phổi")
    ordered_by TEXT,                         -- Bác sĩ ra chỉ định
    ordered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT CHECK(status IN ('ORDERED', 'COLLECTED', 'PROCESSING', 'REPORTED', 'CANCELLED')) DEFAULT 'ORDERED'
);

-- 4c. BẢNG BÁO CÁO KẾT QUẢ CHẨN ĐOÁN HÌNH ẢNH & THĂM DÒ CHỨC NĂNG (DIAGNOSTIC REPORTS)
-- Hỗ trợ X-quang, Siêu âm Doppler, CT Scanner, MRI, Điện tim (ECG), Hô hấp ký, Nội soi tiêu hóa
CREATE TABLE IF NOT EXISTS diagnostic_reports (
    report_id TEXT PRIMARY KEY,              -- Mã báo cáo (vd: rep-0042-cxr-01, rep-0042-ecg-01)
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    request_id TEXT REFERENCES service_requests(request_id),
    modality TEXT CHECK(modality IN ('imaging', 'functional', 'microbiology', 'fluid_lab')) NOT NULL,
    report_title TEXT NOT NULL,              -- Tiêu đề: "Kết quả X-quang ngực thẳng", "Báo cáo Điện tim 12 cần"
    technique TEXT,                          -- Kỹ thuật thực hiện (vd: "Chụp X-quang kỹ thuật số tư thế PA đứng")
    findings TEXT NOT NULL,                  -- Mô tả chi tiết hình ảnh / sóng điện tim
    impression TEXT NOT NULL,                -- Kết luận chẩn đoán hình ảnh / thăm dò
    recommendation TEXT,                     -- Đề nghị chuyên môn kèm theo
    performer_name TEXT,                     -- Bác sĩ chuyên khoa thực hiện và ký duyệt
    reported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    data_json TEXT                           -- Chi tiết cấu trúc bổ sung (thông số ECG, chỉ số tim thai,...)
);

-- 4d. BẢNG KHÁNG SINH ĐỒ VI SINH CHUYÊN SÂU (MICROBIOLOGY & ANTIMICROBIAL SUSCEPTIBILITY - AST)
-- Lưu trữ định danh vi khuẩn, số lượng khuẩn lạc, nồng độ ức chế tối thiểu (MIC) và xếp loại S/I/R theo CLSI/EUCAST
CREATE TABLE IF NOT EXISTS microbiology_ast (
    ast_id INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id TEXT NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    request_id TEXT REFERENCES service_requests(request_id),
    specimen TEXT NOT NULL,                  -- Mẫu bệnh phẩm: 'Đờm', 'Máu', 'Nước tiểu', 'Mủ vết thương'
    organism_name TEXT NOT NULL,             -- Vi khuẩn định danh: 'Streptococcus pneumoniae', 'Escherichia coli'
    colony_count TEXT,                       -- Số lượng khuẩn lạc: '> 10^5 CFU/mL'
    antibiotic_name TEXT NOT NULL,           -- Kháng sinh thử nghiệm: 'Ceftriaxone', 'Levofloxacin', 'Meropenem'
    mic_value REAL,                          -- Nồng độ ức chế tối thiểu MIC (vd: 0.5, 1.0, 4.0)
    mic_unit TEXT DEFAULT 'mg/L',            -- Đơn vị đo MIC (mg/L hoặc ug/mL)
    interpretation TEXT CHECK(interpretation IN ('S', 'I', 'R')) NOT NULL, -- S: Nhạy, I: Trung gian, R: Đề kháng
    guideline_standard TEXT DEFAULT 'CLSI M100', -- Tiêu chuẩn phiên giải (CLSI hoặc EUCAST)
    reported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
CREATE INDEX IF NOT EXISTS idx_requests_encounter ON service_requests(encounter_id);
CREATE INDEX IF NOT EXISTS idx_reports_encounter ON diagnostic_reports(encounter_id);
CREATE INDEX IF NOT EXISTS idx_ast_encounter ON microbiology_ast(encounter_id);

