"""
Append-Only Event Store Implementation with SQLite Persistence & In-Memory Cache (Bất biến số 5).
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from core.domain.events import Actor, DomainEvent, Provenance

logger = logging.getLogger("EventStore")
DEFAULT_EVENTS_DB_PATH = str(Path(__file__).resolve().parents[3] / "data" / "ai_state" / "thin_ai_state.db")


class EventStore:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DEFAULT_EVENTS_DB_PATH
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._memory_store: List[DomainEvent] = []
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def _init_db(self) -> None:
        try:
            with self._get_connection() as conn:
                conn.execute("""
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
                    )
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_events_aggregate ON clinical_events(aggregate_id)")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_events_type ON clinical_events(event_type)")
                # SQLite triggers enforcing append-only audit invariant (prevent UPDATE and DELETE)
                conn.execute("""
                    CREATE TRIGGER IF NOT EXISTS trg_prevent_clinical_events_update
                    BEFORE UPDATE ON clinical_events
                    BEGIN
                        SELECT RAISE(ABORT, 'clinical_events is append-only: UPDATE is prohibited');
                    END;
                """)
                conn.execute("""
                    CREATE TRIGGER IF NOT EXISTS trg_prevent_clinical_events_delete
                    BEFORE DELETE ON clinical_events
                    BEGIN
                        SELECT RAISE(ABORT, 'clinical_events is append-only: DELETE is prohibited');
                    END;
                """)
                # Tải các sự kiện sẵn có lên bộ nhớ
                rows = conn.execute("SELECT * FROM clinical_events ORDER BY occurred_at ASC").fetchall()
                for r in rows:
                    try:
                        p_data = json.loads(r["payload_json"])
                        raw_occ = r["occurred_at"]
                        occ = datetime.fromisoformat(raw_occ) if isinstance(raw_occ, str) else raw_occ
                        ev = DomainEvent(
                            event_id=r["event_id"],
                            event_type=r["event_type"],
                            aggregate_id=r["aggregate_id"],
                            aggregate_type=r["aggregate_type"],
                            occurred_at=occ,
                            actor=Actor(user_id=r["actor_id"] or "system", role=r["actor_role"] or "system"),
                            payload=p_data.get("payload", p_data),
                            provenance=Provenance(**p_data["provenance"]) if p_data.get("provenance") else None
                        )
                        self._memory_store.append(ev)
                    except Exception as e:
                        logger.debug("Failed parsing row in SQLite event store: %s", e)
        except Exception as e:
            logger.warning(f"Could not initialize clinical_events in SQLite: {e}")

    def append(self, event: DomainEvent) -> None:
        """Thêm một DomainEvent bất biến vào Event Store (chỉ INSERT, không UPDATE/DELETE)."""
        p_json = json.dumps({
            "payload": event.payload,
            "provenance": event.provenance.model_dump() if event.provenance else None
        }, ensure_ascii=False)
        with self._lock:
            try:
                with self._get_connection() as conn:
                    conn.execute("""
                        INSERT INTO clinical_events (
                            event_id, event_type, aggregate_id, aggregate_type, actor_id, actor_role, payload_json, occurred_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        event.event_id,
                        event.event_type,
                        event.aggregate_id,
                        event.aggregate_type,
                        event.actor.user_id if event.actor else None,
                        event.actor.role if event.actor else None,
                        p_json,
                        event.occurred_at.isoformat() if hasattr(event.occurred_at, "isoformat") else str(event.occurred_at)
                    ))
                    conn.commit()
            except Exception as e:
                logger.error(f"Failed to persist DomainEvent to SQLite: {e}")
            self._memory_store.append(event)

        actor_role = event.actor.role if event.actor else "unknown"
        logger.info(f"Event Appended: {event.event_type} on {event.aggregate_id} by {actor_role}")

    def get_by_aggregate(self, aggregate_id: str) -> List[DomainEvent]:
        """Lấy toàn bộ chuỗi sự kiện theo aggregate_id."""
        with self._lock:
            return [e for e in self._memory_store if e.aggregate_id == aggregate_id]

    def query(self, event_type: Optional[str] = None, since: Optional[datetime] = None) -> List[DomainEvent]:
        """Truy vấn các sự kiện theo bộ lọc."""
        with self._lock:
            results = list(self._memory_store)
        if event_type:
            if event_type.endswith("*"):
                prefix = event_type[:-1]
                results = [e for e in results if e.event_type.startswith(prefix)]
            else:
                results = [e for e in results if e.event_type == event_type]
        if since:
            results = [e for e in results if e.occurred_at >= since]
        return results


# Singleton instance
event_store = EventStore()
