-- ============================================================================
-- CAREPULSE HOSPITAL PHARMACY & MEDICATION FORMULARY SCHEMA (DDL)
-- Tiêu chuẩn Quản lý Dược viện, Danh mục Biệt dược & Quy chế Kê đơn BHYT
-- ============================================================================

-- 1. BẢNG DANH MỤC THUỐC BỆNH VIỆN (HOSPITAL FORMULARY)
CREATE TABLE IF NOT EXISTS hospital_formulary (
    drug_id TEXT PRIMARY KEY,                -- Mã thuốc nội bộ bệnh viện (vd: D-VIN-001)
    brand_name TEXT NOT NULL,                -- Tên biệt dược (vd: Augmentin 1g, Cravit 500mg, Clexane 40mg/0.4ml)
    generic_name TEXT NOT NULL,              -- Tên hoạt chất quốc tế (vd: Amoxicillin/Clavulanate, Levofloxacin, Enoxaparin)
    atc_code TEXT NOT NULL,                  -- Mã ATC quốc tế liên kết trực tiếp với Knowledge Graph (vd: J01CR02)
    dosage_form TEXT NOT NULL,               -- Dạng bào chế: viên nén, viên nang, lọ bột pha tiêm, dung dịch truyền
    strength TEXT NOT NULL,                  -- Hàm lượng / Nồng độ (vd: 1000mg, 500mg/100ml, 40mg/0.4ml)
    route TEXT NOT NULL,                     -- Đường dùng: oral, iv_infusion, iv_bolus, sc, im, inhalation
    is_high_alert BOOLEAN DEFAULT 0,         -- Cờ thuốc nguy cơ cao (High-Alert Medication theo ISMP)
    is_lasa BOOLEAN DEFAULT 0,               -- Cờ thuốc nhìn giống/đọc giống (Look-Alike Sound-Alike)
    lasa_confused_pair TEXT,                 -- Tên thuốc dễ nhầm lẫn tương ứng
    requires_double_check BOOLEAN DEFAULT 0, -- Bắt buộc điều dưỡng kiểm tra chéo 2 người
    stock_quantity INTEGER DEFAULT 0,        -- Số lượng tồn kho khả dụng tại khoa Dược
    unit_price REAL DEFAULT 0.0,             -- Đơn giá trúng thầu bệnh viện
    is_active BOOLEAN DEFAULT 1,             -- Trạng thái sử dụng tại bệnh viện
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. BẢNG QUY ĐỊNH THANH TOÁN BHYT (BHYT REIMBURSEMENT CATALOGUE - TT 20/2022/TT-BYT)
CREATE TABLE IF NOT EXISTS bhyt_reimbursement (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atc_code TEXT NOT NULL,                  -- Mã ATC hoạt chất
    generic_name TEXT NOT NULL,              -- Tên hoạt chất theo Thông tư 20/2022/TT-BYT
    hospital_rank_eligibility TEXT,          -- Hạng bệnh viện được chỉ định (Đặc biệt, Hạng I, Hạng II, Hạng III)
    reimbursement_rate REAL NOT NULL,        -- Tỷ lệ thanh toán BHYT (1.0 = 100%, 0.7 = 70%, 0.5 = 50%)
    clinical_conditions TEXT,                -- Điều kiện chỉ định thanh toán (vd: Chỉ dùng khi kháng sinh bậc 1 thất bại)
    notes TEXT
);

-- 3. BẢNG TRA CỨU CẶP TƯƠNG TÁC THUỐC MỞ RỘNG (DDINTER EXTENDED LOOKUP)
CREATE TABLE IF NOT EXISTS ddinter_interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drug_a TEXT NOT NULL,                    -- Tên hoạt chất A
    drug_b TEXT NOT NULL,                    -- Tên hoạt chất B
    severity TEXT NOT NULL,                  -- Major, Moderate, Minor, Unknown
    mechanism TEXT,                          -- Cơ chế tương tác
    management_advice TEXT,                  -- Khuyến cáo xử trí lâm sàng
    source_ref TEXT DEFAULT 'DDInter v1.0'
);

-- 4. BẢNG TRA CỨU CHỐNG CHỈ ĐỊNH PHỐI HỢP THUỐC (QĐ 5948/QĐ-BYT)
CREATE TABLE IF NOT EXISTS qd5948_contraindications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pair_id TEXT UNIQUE,
    drug_a TEXT NOT NULL,
    drug_b TEXT NOT NULL,
    severity_level TEXT DEFAULT 'CONTRAINDICATED',
    clinical_consequence TEXT,               -- Hậu quả lâm sàng (vd: xoắn đỉnh, độc tính trên thận)
    action_required TEXT DEFAULT 'DO_NOT_COMBINE'
);

-- CHỈ MỤC TỐI ƯU
CREATE INDEX IF NOT EXISTS idx_formulary_atc ON hospital_formulary(atc_code);
CREATE INDEX IF NOT EXISTS idx_formulary_generic ON hospital_formulary(generic_name);
CREATE INDEX IF NOT EXISTS idx_bhyt_atc ON bhyt_reimbursement(atc_code);
CREATE INDEX IF NOT EXISTS idx_ddinter_pair ON ddinter_interactions(drug_a, drug_b);

