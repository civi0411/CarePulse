"""
SQLite Persistence Store for Inpatient Ward State (WardService & NursingTasks).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

_DEFAULT_DB_PATH = Path(__file__).resolve().parents[3] / "data" / "patients" / "ward_state.db"


class WardStateStore:
    """Kho lưu trữ trạng thái bệnh phòng và nhiệm vụ điều dưỡng nội trú trên SQLite."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path or _DEFAULT_DB_PATH).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _init_db(self) -> None:
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS ward_sheets (
                    case_id TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS ward_tasks (
                    task_id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    scheduled_time TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_ward_tasks_cid ON ward_tasks(case_id);
                CREATE TABLE IF NOT EXISTS ward_plans (
                    case_id TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def save_sheet(self, case_id: str, sheet: Dict[str, Any]) -> None:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO ward_sheets (case_id, data_json, status, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(case_id) DO UPDATE SET
                    data_json = excluded.data_json,
                    status = excluded.status,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (case_id, json.dumps(sheet, ensure_ascii=False), sheet.get("status", "draft")),
            )

    def load_sheet(self, case_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute("SELECT data_json FROM ward_sheets WHERE case_id = ?", (case_id,)).fetchone()
            if row:
                return json.loads(row["data_json"])
        return None

    def save_tasks(self, case_id: str, tasks: List[Dict[str, Any]]) -> None:
        with self._get_conn() as conn:
            for t in tasks:
                tid = t.get("task_id")
                status = t.get("status", "PENDING")
                stime = t.get("scheduled_time", "")
                conn.execute(
                    """
                    INSERT INTO ward_tasks (task_id, case_id, data_json, status, scheduled_time, updated_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(task_id) DO UPDATE SET
                        data_json = excluded.data_json,
                        status = excluded.status,
                        scheduled_time = excluded.scheduled_time,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (tid, case_id, json.dumps(t, ensure_ascii=False), status, stime),
                )

    def load_tasks(self, case_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT data_json FROM ward_tasks WHERE case_id = ? ORDER BY scheduled_time ASC",
                (case_id,),
            ).fetchall()
            return [json.loads(r["data_json"]) for r in rows]

    def clear_tasks(self, case_id: Optional[str] = None) -> None:
        with self._get_conn() as conn:
            if case_id:
                conn.execute("DELETE FROM ward_tasks WHERE case_id = ?", (case_id,))
            else:
                conn.execute("DELETE FROM ward_tasks")

    def save_plan(self, case_id: str, plan: Dict[str, Any]) -> None:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO ward_plans (case_id, data_json, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(case_id) DO UPDATE SET
                    data_json = excluded.data_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (case_id, json.dumps(plan, ensure_ascii=False)),
            )

    def load_plan(self, case_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute("SELECT data_json FROM ward_plans WHERE case_id = ?", (case_id,)).fetchone()
            if row:
                return json.loads(row["data_json"])
        return None
