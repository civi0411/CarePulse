-- CAREPULSE THIN AI STORE SCHEMA (v4.2 — SYSTEM OF INTELLIGENCE OVERLAY)
-- CarePulse KHÔNG lưu bản sao EMR dài hạn; chỉ duy trì 6 bảng Thin AI State & Event Store:
--   1. tenant_mappings: Ánh xạ mã xét nghiệm/thuốc từng bệnh viện -> LOINC/SI & ATC
--   2. ai_proposals: Bản nháp AI chờ duyệt (TTL ngắn 24h, hỗ trợ purge khi hủy/rút đồng ý)
--   3. ai_audit_events: Sổ kiểm toán bất biến (Append-only, SHA-256 hash, Zero-PHI)
--   4. ai_feedback_metrics: Chỉ số tổng hợp độ bám chuẩn và thời gian rà duyệt
--   5. idempotency_keys: Chống thực thi trùng lặp các thao tác y lệnh quan trọng
--   6. clinical_events: Nhật ký sự kiện nghiệp vụ bất biến (Append-Only Event Store)

CREATE TABLE IF NOT EXISTS tenant_mappings (
    mapping_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    domain TEXT NOT NULL CHECK (domain IN ('lab_loinc', 'drug_atc', 'ward_dept')),
    local_code TEXT NOT NULL,
    local_name TEXT,
    standard_code TEXT NOT NULL,
    si_conversion_factor REAL DEFAULT 1.0,
    standard_unit TEXT,
    version TEXT DEFAULT '1.0.0',
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, domain, local_code)
);

CREATE TABLE IF NOT EXISTS ai_proposals (
    proposal_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    encounter_id TEXT NOT NULL,
    gate_id TEXT NOT NULL,
    proposal_type TEXT NOT NULL,
    payload_encrypted TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'MODIFIED', 'REJECTED', 'EXPIRED', 'PURGED', 'STALE')),
    created_at TEXT NOT NULL,
    expires_at TEXT
);

CREATE INDEX IF NOT EXISTS ix_ai_proposals_enc ON ai_proposals (encounter_id, status);
CREATE INDEX IF NOT EXISTS ix_ai_proposals_exp ON ai_proposals (expires_at);

CREATE TABLE IF NOT EXISTS ai_audit_events (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    encounter_hash TEXT NOT NULL,
    gate_id TEXT NOT NULL,
    proposal_hash TEXT NOT NULL,
    kg_version TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('APPROVED', 'MODIFIED', 'REJECTED', 'BLOCKED_BY_SAFETY')),
    dwell_time_ms INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_ai_audit_tenant ON ai_audit_events (tenant_id, created_at);

-- SQLite triggers enforcing append-only audit invariant (prevent UPDATE and DELETE)
CREATE TRIGGER IF NOT EXISTS trg_prevent_ai_audit_events_update
BEFORE UPDATE ON ai_audit_events
BEGIN
    SELECT RAISE(ABORT, 'ai_audit_events is append-only: UPDATE is prohibited');
END;

CREATE TRIGGER IF NOT EXISTS trg_prevent_ai_audit_events_delete
BEFORE DELETE ON ai_audit_events
BEGIN
    SELECT RAISE(ABORT, 'ai_audit_events is append-only: DELETE is prohibited');
END;

CREATE TABLE IF NOT EXISTS ai_feedback_metrics (
    metric_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    metric_date TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    sample_size INTEGER DEFAULT 1,
    notes TEXT,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    idempotency_key TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_idempotency_exp ON idempotency_keys (expires_at);

CREATE TABLE IF NOT EXISTS clinical_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    aggregate_type TEXT NOT NULL,
    actor_id TEXT,
    actor_role TEXT,
    payload_json TEXT NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_events_aggregate ON clinical_events (aggregate_id);
CREATE INDEX IF NOT EXISTS idx_events_type ON clinical_events (event_type);

CREATE TRIGGER IF NOT EXISTS trg_prevent_clinical_events_update
BEFORE UPDATE ON clinical_events
BEGIN
    SELECT RAISE(ABORT, 'clinical_events is append-only: UPDATE is prohibited');
END;

CREATE TRIGGER IF NOT EXISTS trg_prevent_clinical_events_delete
BEFORE DELETE ON clinical_events
BEGIN
    SELECT RAISE(ABORT, 'clinical_events is append-only: DELETE is prohibited');
END;



