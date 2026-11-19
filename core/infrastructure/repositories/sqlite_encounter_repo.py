"""
SQLite Encounter Repository.
Lưu trữ hồ sơ đợt khám (Encounter) cục bộ trong cơ sở dữ liệu SQLite,
tuân thủ cổng giao tiếp Hexagonal Driven Port `EncounterRepository`.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    LabValue,
    VitalSigns,
)
from core.domain.ports import EncounterRepository


class SqliteEncounterRepository(EncounterRepository):
    """Adapter lưu trữ Encounter cục bộ bằng SQLite."""

    def __init__(self, db_path: str = "encounter_store.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS encounters (
                    encounter_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    patient_name TEXT,
                    age INTEGER,
                    gender TEXT,
                    current_stage TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT data_json FROM encounters WHERE encounter_id = ?",
                (encounter_id,)
            )
            row = cursor.fetchone()
            if not row:
                return None
            data = json.loads(row["data_json"])
            return self._dict_to_encounter(data)

    def get_by_patient_id(self, patient_id: str) -> List[Encounter]:
        """Truy xuất toàn bộ các đợt khám của bệnh nhân theo thứ tự thời gian."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT data_json FROM encounters WHERE patient_id = ? ORDER BY updated_at ASC",
                (patient_id,)
            )
            rows = cursor.fetchall()
            return [self._dict_to_encounter(json.loads(r["data_json"])) for r in rows]

    def save(self, encounter: Encounter) -> None:
        data = encounter.model_dump() if hasattr(encounter, "model_dump") else encounter.to_dict()
        data_json = json.dumps(data, ensure_ascii=False)
        stage = getattr(encounter, "stage", None) or getattr(encounter, "current_stage", "intake")
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO encounters (encounter_id, patient_id, patient_name, age, gender, current_stage, data_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (
                encounter.encounter_id,
                encounter.patient_id,
                encounter.patient_name,
                encounter.age,
                encounter.gender,
                stage,
                data_json
            ))
            conn.commit()

    def list_encounters(self, limit: int = 50) -> List[Encounter]:
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT data_json FROM encounters ORDER BY updated_at DESC LIMIT ?",
                (limit,)
            )
            rows = cursor.fetchall()
            return [self._dict_to_encounter(json.loads(r["data_json"])) for r in rows]

    @staticmethod
    def _dict_to_encounter(d: Dict) -> Encounter:
        """Khôi phục đối tượng Encounter từ dictionary."""
        gender = d.get("gender", "male")
        if gender not in ("male", "female", "other"):
            gender = "male"
        stage = d.get("stage") or d.get("current_stage", "intake")

        enc = Encounter(
            encounter_id=d.get("encounter_id", ""),
            patient_id=d.get("patient_id", ""),
            patient_name=d.get("patient_name", ""),
            age=d.get("age", 0),
            gender=gender,
            chief_complaint=d.get("chief_complaint", ""),
            symptoms=d.get("symptoms", []),
            vitals=d.get("vitals", {}),
            active_medications=d.get("active_medications", []),
            allergies=d.get("allergies", []),
            lab_results=d.get("lab_results", {}),
            stage=stage,
            treatment_day=d.get("treatment_day", 1),
            metadata=d.get("metadata") or d.get("gate_states", {})
        )
        # Restore primary diagnosis if present
        if d.get("primary_diagnosis"):
            pd = d["primary_diagnosis"]
            enc.primary_diagnosis = ClinicalDiagnosis(
                icd10=pd.get("icd10", ""),
                title=pd.get("title", ""),
                is_primary=pd.get("is_primary", True),
                probability=pd.get("probability", 1.0),
                source_id=pd.get("source_id", "")
            )
        # Restore differential diagnoses
        for dd in d.get("differential_diagnoses", []):
            enc.differential_diagnoses.append(
                ClinicalDiagnosis(
                    icd10=dd.get("icd10", ""),
                    title=dd.get("title", ""),
                    is_primary=dd.get("is_primary", False),
                    probability=dd.get("probability", 0.0),
                    source_id=dd.get("source_id", "")
                )
            )
        # Restore orders
        for o in d.get("orders", []):
            enc.orders.append(
                ClinicalOrder(
                    id=o.get("id") or o.get("order_id"),
                    item_name=o.get("item_name") or o.get("order_name", ""),
                    order_type=o.get("order_type", "medication"),
                    dose=o.get("dose") or o.get("dosage"),
                    route=o.get("route"),
                    frequency=o.get("frequency"),
                    instructions=o.get("instructions"),
                    prescribed_by=o.get("prescribed_by"),
                    is_verified=o.get("is_verified", False)
                )
            )
        return enc

