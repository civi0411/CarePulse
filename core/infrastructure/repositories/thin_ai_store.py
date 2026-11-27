"""
Thin AI Store Repository (v4.1 — System of Intelligence Overlay).
Chỉ quản lý đúng 4 bảng: tenant_mappings, ai_proposals (TTL ngắn + purge),
ai_audit_events (SHA-256 hash, append-only, Zero-PHI), ai_feedback_metrics.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class ThinAIStore:
    """Kho lưu trữ Thin AI State trên SQLite (WAL mode an toàn đa tiến trình)."""

    def __init__(self, db_path: str | Path = ":memory:"):
        self.db_path = str(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=10.0)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA busy_timeout=5000;")
        self._init_schema()

    def _init_schema(self) -> None:
        ddl_path = Path(__file__).resolve().parents[3] / "data" / "ai_state" / "thin_ai_state.sql"
        if ddl_path.exists():
            with self._lock:
                self._conn.executescript(ddl_path.read_text(encoding="utf-8"))
                self._conn.commit()

    @staticmethod
    def sha256_hash(data: Any) -> str:
        raw = json.dumps(data, sort_keys=True, ensure_ascii=False) if not isinstance(data, str) else data
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    # 1. Tenant Mappings
    def upsert_tenant_mapping(
        self,
        tenant_id: str,
        domain: str,
        local_code: str,
        standard_code: str,
        local_name: str = "",
        si_conversion_factor: float = 1.0,
        standard_unit: str = "",
    ) -> str:
        now = datetime.now(timezone.utc).isoformat()
        mid = f"map-{uuid.uuid4().hex[:12]}"
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO tenant_mappings (mapping_id, tenant_id, domain, local_code, local_name, standard_code, si_conversion_factor, standard_unit, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(tenant_id, domain, local_code) DO UPDATE SET
                    standard_code=excluded.standard_code,
                    si_conversion_factor=excluded.si_conversion_factor,
                    standard_unit=excluded.standard_unit,
                    updated_at=excluded.updated_at
                """,
                (mid, tenant_id, domain, local_code, local_name, standard_code, si_conversion_factor, standard_unit, now),
            )
            self._conn.commit()
        return mid

    def resolve_mapping(self, tenant_id: str, domain: str, local_code: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM tenant_mappings WHERE tenant_id=? AND domain=? AND local_code=?",
                (tenant_id, domain, local_code),
            ).fetchone()
            return dict(row) if row else None

    # 2. AI Proposals (Inpatient Lifecycle + Discharged TTL 24-72h + Stale Flagging)
    def save_proposal(
        self,
        tenant_id: str,
        encounter_id: str,
        gate_id: str,
        proposal_type: str,
        payload: Dict[str, Any],
        ttl_hours: int = 24,
        is_inpatient_active: bool = True,
    ) -> Dict[str, Any]:
        now_dt = datetime.now(timezone.utc)
        exp_dt = None if is_inpatient_active else (now_dt + timedelta(hours=ttl_hours))
        exp_str = exp_dt.isoformat() if exp_dt else None
        pid = f"prop-{uuid.uuid4().hex[:12]}"
        payload_str = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        payload_hash = self.sha256_hash(payload_str)
        # shortcut: lưu chuỗi JSON chuẩn hóa cho bản demo/test; triển khai production mã hóa AES-256-GCM bằng KMS trước khi ghi.
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO ai_proposals (proposal_id, tenant_id, encounter_id, gate_id, proposal_type, payload_encrypted, payload_sha256, status, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
                """,
                (pid, tenant_id, encounter_id, gate_id, proposal_type, payload_str, payload_hash, now_dt.isoformat(), exp_str),
            )
            self._conn.commit()
        return {"proposal_id": pid, "payload_sha256": payload_hash, "expires_at": exp_str}

    def mark_proposals_stale(self, encounter_id: str, reason: str = "LAB_CORRECTED") -> int:
        """Đánh dấu mọi bản nháp PENDING của ca bệnh thành STALE khi có sự kiện rút lại / cải chính cận lâm sàng."""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE ai_proposals SET status='STALE' WHERE encounter_id=? AND status='PENDING'",
                (encounter_id,),
            )
            self._conn.commit()
            return cur.rowcount

    def set_encounter_discharged(self, encounter_id: str, ttl_hours: int = 48) -> int:
        """Kích hoạt thời hạn hết hạn (TTL 24-72h) cho mọi bản nháp khi bệnh nhân xuất viện."""
        now_dt = datetime.now(timezone.utc)
        exp_str = (now_dt + timedelta(hours=ttl_hours)).isoformat()
        with self._lock:
            cur = self._conn.execute(
                "UPDATE ai_proposals SET expires_at=? WHERE encounter_id=? AND expires_at IS NULL",
                (exp_str, encounter_id),
            )
            self._conn.commit()
            return cur.rowcount

    def purge_encounter_derived_data(self, encounter_id: str) -> int:
        """Xóa toàn bộ bản nháp dẫn xuất của một ca bệnh khi HIS hủy hồ sơ hoặc bệnh nhân rút đồng ý."""
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM ai_proposals WHERE encounter_id=?",
                (encounter_id,),
            )
            self._conn.commit()
            return cur.rowcount

    def purge_expired_proposals(self, now: Optional[datetime] = None) -> int:
        ref = (now or datetime.now(timezone.utc)).isoformat()
        with self._lock:
            cur = self._conn.execute("DELETE FROM ai_proposals WHERE expires_at IS NOT NULL AND expires_at < ?", (ref,))
            self._conn.commit()
            return cur.rowcount

    # 3. AI Audit Events (Append-Only, SHA-256 Hash, Zero-PHI)
    def record_audit_event(
        self,
        tenant_id: str,
        encounter_id: str,
        gate_id: str,
        proposal_payload: Any,
        kg_version: str,
        rule_version: str,
        actor_role: str,
        decision: str,
        dwell_time_ms: int = 0,
    ) -> Dict[str, Any]:
        eid = f"aud-{uuid.uuid4().hex[:12]}"
        enc_hash = self.sha256_hash(encounter_id)
        prop_hash = self.sha256_hash(proposal_payload)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO ai_audit_events (event_id, tenant_id, encounter_hash, gate_id, proposal_hash, kg_version, rule_version, actor_role, decision, dwell_time_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (eid, tenant_id, enc_hash, gate_id, prop_hash, kg_version, rule_version, actor_role, decision, dwell_time_ms, now),
            )
            self._conn.commit()
        return {
            "event_id": eid,
            "encounter_hash": enc_hash,
            "proposal_hash": prop_hash,
            "kg_version": kg_version,
            "rule_version": rule_version,
            "decision": decision,
            "dwell_time_ms": dwell_time_ms,
        }

    def list_audit_events(self, tenant_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ai_audit_events WHERE tenant_id=? ORDER BY created_at DESC",
                (tenant_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # 4. AI Feedback Metrics
    def record_metric(
        self,
        tenant_id: str,
        metric_name: str,
        metric_value: float,
        sample_size: int = 1,
        notes: str = "",
    ) -> str:
        now = datetime.now(timezone.utc)
        mid = f"met-{uuid.uuid4().hex[:12]}"
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO ai_feedback_metrics (metric_id, tenant_id, metric_date, metric_name, metric_value, sample_size, notes, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (mid, tenant_id, now.date().isoformat(), metric_name, metric_value, sample_size, notes, now.isoformat()),
            )
            self._conn.commit()
        return mid

    # 5. Idempotency Keys (Multi-worker safe TTL cache)
    def get_idempotency(self, key: Optional[str]) -> Optional[Any]:
        """Lấy response đã lưu nếu chưa hết hạn TTL; tự động dọn khóa quá hạn."""
        if not key:
            return None
        now = time.time()
        with self._lock:
            self._conn.execute("DELETE FROM idempotency_keys WHERE expires_at < ?", (now,))
            row = self._conn.execute(
                "SELECT payload_json FROM idempotency_keys WHERE idempotency_key = ?",
                (key,),
            ).fetchone()
            self._conn.commit()
            return json.loads(row["payload_json"]) if row else None

    def set_idempotency(self, key: Optional[str], data: Any, ttl_seconds: float = 300.0) -> None:
        """Lưu response gắn với Idempotency-Key kèm TTL vào SQLite."""
        if not key:
            return
        now = time.time()
        exp = now + max(1.0, float(ttl_seconds))
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO idempotency_keys (idempotency_key, payload_json, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(idempotency_key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (key, json.dumps(data, ensure_ascii=False, default=str), now, exp),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

