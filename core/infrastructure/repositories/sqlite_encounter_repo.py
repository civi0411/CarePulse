"""
SQLite Encounter Repository.
Lưu trữ hồ sơ đợt khám (Encounter) cục bộ trong cơ sở dữ liệu SQLite,
tuân thủ cổng giao tiếp Hexagonal Driven Port `EncounterRepository`.
Hỗ trợ bộ nhớ đệm (Cache) để tránh truy xuất đĩa lặp lại (redundant retrieval avoidance).
"""
from __future__ import annotations

from collections import OrderedDict
import json
import logging
from pathlib import Path
import sqlite3
import threading
from typing import Dict, List, Optional

from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    DiagnosticReport,
    Encounter,
    LabValue,
    MicrobiologyAST,
    PriorTreatmentFailure,
    ServiceRequest,
    VitalSigns,
)
from core.domain.ports import EncounterRepository

logger = logging.getLogger(__name__)

DEFAULT_PATIENTS_DB_PATH = str(Path(__file__).resolve().parents[3] / "data" / "patients" / "patients.db")
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[3] / "data" / "patients" / "schema.sql"
DEFAULT_SEEDS_PATH = Path(__file__).resolve().parents[3] / "data" / "patients" / "seeds" / "clinical_cases.json"


class SqliteEncounterRepository(EncounterRepository):
    """Adapter lưu trữ Encounter cục bộ bằng SQLite với tính năng tránh truy xuất lặp lại."""

    def __init__(self, db_path: Optional[str] = None, max_cache_size: int = 500):
        self.db_path = db_path or DEFAULT_PATIENTS_DB_PATH
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.max_cache_size = max_cache_size
        self._lock = threading.RLock()
        self._cache: OrderedDict[str, Encounter] = OrderedDict()
        self.cache_hits: int = 0
        self.db_queries: int = 0
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _put_cache(self, encounter_id: str, encounter: Encounter) -> None:
        """Thêm hoặc cập nhật encounter vào LRU cache với kích thước giới hạn."""
        cached = encounter.model_copy(deep=True) if hasattr(encounter, "model_copy") else encounter
        with self._lock:
            if encounter_id in self._cache:
                self._cache.move_to_end(encounter_id)
            self._cache[encounter_id] = cached
            if len(self._cache) > self.max_cache_size:
                self._cache.popitem(last=False)

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            # Nếu có schema.sql thì thực thi schema đầy đủ
            if DEFAULT_SCHEMA_PATH.exists() and self.db_path == DEFAULT_PATIENTS_DB_PATH:
                with open(DEFAULT_SCHEMA_PATH, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())
            else:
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
            # Tự động nâng cấp cột cho bảng patient_labs nếu thiếu
            has_labs = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='patient_labs'").fetchone())
            has_orders = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='clinical_orders'").fetchone())
            has_mar = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='medication_administration_records'").fetchone())
            has_notes = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='nursing_care_notes'").fetchone())
            order_seq = 0
            if has_labs:
                lab_cols = [c[1] for c in conn.execute("PRAGMA table_info(patient_labs)").fetchall()]
                if "text_value" not in lab_cols:
                    conn.execute("ALTER TABLE patient_labs ADD COLUMN text_value TEXT")
                if "request_id" not in lab_cols:
                    conn.execute("ALTER TABLE patient_labs ADD COLUMN request_id TEXT")
                if "modality" not in lab_cols:
                    conn.execute("ALTER TABLE patient_labs ADD COLUMN modality TEXT DEFAULT 'blood_lab'")
                if "specimen_type" not in lab_cols:
                    conn.execute("ALTER TABLE patient_labs ADD COLUMN specimen_type TEXT DEFAULT 'blood'")
            conn.commit()

            # Tự động đồng bộ dữ liệu hạt giống nếu DB trống hoặc thiếu đợt khám / MAR chuẩn từ clinical_cases.json
            if self.db_path == DEFAULT_PATIENTS_DB_PATH and DEFAULT_SEEDS_PATH.exists():
                cnt = conn.execute("SELECT COUNT(*) as cnt FROM encounters").fetchone()["cnt"]
                has_mar_tbl = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='medication_administration_records'").fetchone())
                mar_cnt = conn.execute("SELECT COUNT(*) as cnt FROM medication_administration_records").fetchone()["cnt"] if has_mar_tbl else 10
                if cnt < 100 or mar_cnt < 10:
                    self._seed_from_json(conn)

    def _seed_from_json(self, conn: sqlite3.Connection) -> None:
        try:
            with open(DEFAULT_SEEDS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            has_patients = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='patients'").fetchone())
            has_sr = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_requests'").fetchone())
            has_dr = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='diagnostic_reports'").fetchone())
            has_ast = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='microbiology_ast'").fetchone())
            has_labs = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='patient_labs'").fetchone())
            has_orders = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='clinical_orders'").fetchone())
            has_mar = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='medication_administration_records'").fetchone())
            has_notes = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='nursing_care_notes'").fetchone())
            order_seq = 0

            for p in data.get("patients", []):
                pid = p.get("patient_id")
                pname = p.get("full_name")
                dob_year = p.get("dob_year", 1960)
                age = 2026 - dob_year
                gender = p.get("gender", "male")
                blood_type = p.get("blood_type", "O+")
                chronic_json = json.dumps(p.get("chronic_conditions", []), ensure_ascii=False)
                allergies_json = json.dumps(p.get("known_allergies", []), ensure_ascii=False)
                meds_json = json.dumps(p.get("home_medications", []), ensure_ascii=False)

                if has_patients:
                    conn.execute("""
                        INSERT OR REPLACE INTO patients (
                            patient_id, full_name, dob_year, gender, blood_type,
                            chronic_conditions, known_allergies, home_medications
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (pid, pname, dob_year, gender, blood_type, chronic_json, allergies_json, meds_json))

                for enc in p.get("encounters", []):
                    eid = enc.get("encounter_id")
                    stage = enc.get("stage", "intake")
                    enc_json = json.dumps(enc, ensure_ascii=False)
                    ward_id = enc.get("department", "Khoa Nội tổng hợp")
                    bed_number = enc.get("bed", "G.01")
                    enc_type = enc.get("encounter_type", "inpatient")
                    admitted_at = enc.get("admitted_at") or "2026-11-18 08:00:00"
                    t_day = enc.get("treatment_day", 1)

                    table_info = [c[1] for c in conn.execute("PRAGMA table_info(encounters)").fetchall()]
                    if "admitted_at" in table_info:
                        conn.execute("""
                            INSERT OR REPLACE INTO encounters (
                                encounter_id, patient_id, patient_name, age, gender,
                                ward_id, bed_number, encounter_type, admitted_at,
                                current_stage, treatment_day, data_json, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                        """, (eid, pid, pname, age, gender, ward_id, bed_number, enc_type, admitted_at, stage, t_day, enc_json))
                    else:
                        conn.execute("""
                            INSERT OR REPLACE INTO encounters (
                                encounter_id, patient_id, patient_name, age, gender,
                                current_stage, data_json, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                        """, (eid, pid, pname, age, gender, stage, enc_json))

                    # Xóa dữ liệu cũ nếu re-seed
                    if has_sr:
                        conn.execute("DELETE FROM service_requests WHERE encounter_id = ?", (eid,))
                    if has_dr:
                        conn.execute("DELETE FROM diagnostic_reports WHERE encounter_id = ?", (eid,))
                    if has_ast:
                        conn.execute("DELETE FROM microbiology_ast WHERE encounter_id = ?", (eid,))
                    if has_labs:
                        conn.execute("DELETE FROM patient_labs WHERE encounter_id = ?", (eid,))

                    # Seed service_requests
                    if has_sr:
                        for sr in enc.get("service_requests", []):
                            conn.execute("""
                                INSERT OR REPLACE INTO service_requests (
                                    request_id, encounter_id, service_code, service_name, modality,
                                    category, priority, specimen_source, clinical_indication,
                                    ordered_by, ordered_at, status
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                sr.get("request_id"),
                                eid,
                                sr.get("service_code", ""),
                                sr.get("service_name", ""),
                                sr.get("modality", "blood_lab"),
                                sr.get("category"),
                                sr.get("priority", "ROUTINE"),
                                sr.get("specimen_source"),
                                sr.get("clinical_indication"),
                                sr.get("ordered_by"),
                                sr.get("ordered_at"),
                                sr.get("status", "ORDERED")
                            ))

                    # Seed diagnostic_reports
                    if has_dr:
                        for dr in enc.get("diagnostic_reports", []):
                            dr_data = json.dumps(dr.get("data_json", {}), ensure_ascii=False) if dr.get("data_json") else None
                            conn.execute("""
                                INSERT OR REPLACE INTO diagnostic_reports (
                                    report_id, encounter_id, request_id, modality, report_title,
                                    technique, findings, impression, recommendation, performer_name,
                                    reported_at, data_json
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                dr.get("report_id"),
                                eid,
                                dr.get("request_id"),
                                dr.get("modality", "imaging"),
                                dr.get("report_title", ""),
                                dr.get("technique"),
                                dr.get("findings", ""),
                                dr.get("impression", ""),
                                dr.get("recommendation"),
                                dr.get("performer_name"),
                                dr.get("reported_at"),
                                dr_data
                            ))

                    # Seed microbiology_ast
                    if has_ast:
                        for ast in enc.get("microbiology_ast", []):
                            conn.execute("""
                                INSERT INTO microbiology_ast (
                                    encounter_id, request_id, specimen, organism_name, colony_count,
                                    antibiotic_name, mic_value, mic_unit, interpretation, guideline_standard
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                eid,
                                ast.get("request_id"),
                                ast.get("specimen", ""),
                                ast.get("organism_name", ""),
                                ast.get("colony_count"),
                                ast.get("antibiotic_name", ""),
                                ast.get("mic_value"),
                                ast.get("mic_unit", "mg/L"),
                                ast.get("interpretation", "S"),
                                ast.get("guideline_standard", "CLSI M100")
                            ))

                    # Seed patient_labs
                    if has_labs:
                        for lcode, lval in enc.get("labs", {}).items():
                            val_num = lval.get("value")
                            txt_val = lval.get("text_value")
                            tname = lval.get("name", lcode)
                            unit = lval.get("unit", "")
                            flag = lval.get("flag", "normal")
                            modality = lval.get("modality", "blood_lab")
                            specimen = lval.get("specimen", "blood")
                            conn.execute("""
                                INSERT INTO patient_labs (
                                    encounter_id, loinc_code, test_name, value, text_value,
                                    unit, reference_range, flag, modality, specimen_type
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (eid, lcode, tname, val_num, txt_val, unit, lval.get("reference_range"), flag, modality, specimen))

                    if has_orders:
                        date_prefix = str(admitted_at)[:10] if len(str(admitted_at)) >= 10 else "2026-11-18"
                        for ord_item in enc.get("orders", []):
                            order_seq += 1
                            oid = ord_item.get("id") or f"ord-{eid}-{order_seq}"
                            order_type = ord_item.get("order_type") or ord_item.get("kind", "medication")
                            item_name = ord_item.get("item_name") or ord_item.get("drug") or ord_item.get("item", "")
                            is_active = ord_item.get("status") == "active" or ord_item.get("is_verified", False) is True
                            order_status = "GATE4_SIGNED" if is_active else "DRAFT"
                            conn.execute("""
                                INSERT OR REPLACE INTO clinical_orders (
                                    order_id, encounter_id, order_type, item_name, dosage, route,
                                    frequency, instructions, status
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                oid,
                                eid,
                                order_type,
                                item_name,
                                ord_item.get("dose", ""),
                                ord_item.get("route", ""),
                                ord_item.get("frequency", ""),
                                ord_item.get("instructions") or ord_item.get("note", ""),
                                order_status,
                            ))
                            if has_mar and enc_type in ("inpatient", "emergency") and is_active and order_type == "medication":
                                conn.execute("DELETE FROM medication_administration_records WHERE order_id = ?", (oid,))
                                conn.execute("""
                                    INSERT INTO medication_administration_records (
                                        order_id, scheduled_time, administered_time, nurse_id, status_5_rights, actual_dose, notes
                                    ) VALUES (?, ?, ?, ?, 'PASSED', ?, 'Đã thực hiện đúng y lệnh 5 Đúng, người bệnh dung nạp tốt.')
                                """, (
                                    oid,
                                    f"{date_prefix}T08:00:00+07:00",
                                    f"{date_prefix}T08:05:00+07:00",
                                    enc.get("primary_nurse", "ĐD. Trưởng ca"),
                                    ord_item.get("dose", "1 liều"),
                                ))

                    if has_notes and enc_type == "inpatient":
                        date_prefix = str(admitted_at)[:10] if len(str(admitted_at)) >= 10 else "2026-11-18"
                        conn.execute("""
                            INSERT OR IGNORE INTO nursing_care_notes (
                                note_id, encounter_id, shift_date, shift_type, nurse_name,
                                dien_bien_benh, can_thiep_cham_soc, danh_gia_luong_gia
                            ) VALUES (?, ?, ?, 'morning', ?, ?, ?, ?)
                        """, (
                            f"note-{eid}-d1-m",
                            eid,
                            date_prefix,
                            enc.get("primary_nurse", "ĐD. Trưởng ca"),
                            "Người bệnh tỉnh, tiếp xúc tốt, theo dõi sát dấu hiệu sinh tồn.",
                            "Thực hiện y lệnh thuốc theo lịch MAR 24h (đảm bảo 5 Đúng), kiểm tra đường truyền và hướng dẫn nghỉ ngơi.",
                            "Người bệnh hợp tác tốt, chưa ghi nhận phản ứng bất thường.",
                        ))

            conn.commit()
        except Exception as e:
            logger.debug("Failed saving lab results to SQLite: %s", e)

    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        """Truy xuất chi tiết hồ sơ bệnh án. Tránh truy xuất đĩa nếu đã có trong cache."""
        with self._lock:
            if encounter_id in self._cache:
                self.cache_hits += 1
                self._cache.move_to_end(encounter_id)
                cached = self._cache[encounter_id]
                return cached.model_copy(deep=True) if hasattr(cached, "model_copy") else cached
            self.db_queries += 1
        with self._get_connection() as conn:
            has_patients_tbl = bool(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='patients'"
            ).fetchone())

            if has_patients_tbl:
                query = """
                    SELECT e.encounter_id, e.patient_id, e.patient_name, e.age, e.gender, e.current_stage, e.data_json,
                           p.chronic_conditions, p.known_allergies, p.home_medications
                    FROM encounters e
                    LEFT JOIN patients p ON e.patient_id = p.patient_id
                    WHERE e.encounter_id = ?
                """
            else:
                query = "SELECT * FROM encounters WHERE encounter_id = ?"

            cursor = conn.execute(query, (encounter_id,))
            row = cursor.fetchone()
            if not row:
                return None

            enc = self._row_to_encounter(row)
            self._put_cache(encounter_id, enc)
            return enc

    def get_by_patient_id(self, patient_id: str) -> List[Encounter]:
        """Truy xuất toàn bộ các đợt khám của bệnh nhân theo thứ tự thời gian."""
        self.db_queries += 1
        with self._get_connection() as conn:
            has_patients_tbl = bool(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='patients'"
            ).fetchone())

            if has_patients_tbl:
                query = """
                    SELECT e.encounter_id, e.patient_id, e.patient_name, e.age, e.gender, e.current_stage, e.data_json,
                           p.chronic_conditions, p.known_allergies, p.home_medications
                    FROM encounters e
                    LEFT JOIN patients p ON e.patient_id = p.patient_id
                    WHERE e.patient_id = ?
                    ORDER BY e.updated_at ASC
                """
            else:
                query = "SELECT * FROM encounters WHERE patient_id = ? ORDER BY updated_at ASC"

            cursor = conn.execute(query, (patient_id,))
            rows = cursor.fetchall()
            encounters = []
            for r in rows:
                eid = r["encounter_id"]
                with self._lock:
                    if eid in self._cache:
                        self.cache_hits += 1
                        self._cache.move_to_end(eid)
                        cached = self._cache[eid]
                        encounters.append(cached.model_copy(deep=True) if hasattr(cached, "model_copy") else cached)
                        continue
                enc = self._row_to_encounter(r)
                self._put_cache(eid, enc)
                encounters.append(enc)
            return encounters

    def save(self, encounter: Encounter) -> None:
        """Lưu hoặc cập nhật Encounter vào SQLite và đồng bộ vào bộ nhớ đệm."""
        data = encounter.model_dump() if hasattr(encounter, "model_dump") else encounter.to_dict()
        data_json = json.dumps(data, ensure_ascii=False)
        stage = getattr(encounter, "stage", None) or getattr(encounter, "current_stage", "intake")
        with self._get_connection() as conn:
            has_patients_tbl = bool(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='patients'"
            ).fetchone())

            if has_patients_tbl and encounter.patient_id:
                conn.execute("""
                    INSERT OR IGNORE INTO patients (patient_id, full_name, dob_year, gender)
                    VALUES (?, ?, ?, ?)
                """, (
                    encounter.patient_id,
                    encounter.patient_name or "Bệnh nhân",
                    2026 - (encounter.age or 50),
                    encounter.gender or "male"
                ))

            table_info = [c[1] for c in conn.execute("PRAGMA table_info(encounters)").fetchall()]
            if "admitted_at" in table_info:
                admitted_val = data.get("admitted_at")
                conn.execute("""
                    INSERT INTO encounters (
                        encounter_id, patient_id, patient_name, age, gender, admitted_at, current_stage, data_json, updated_at
                    ) VALUES (
                        ?, ?, ?, ?, ?,
                        COALESCE(?, (SELECT admitted_at FROM encounters WHERE encounter_id = ?), CURRENT_TIMESTAMP),
                        ?, ?, CURRENT_TIMESTAMP
                    )
                    ON CONFLICT(encounter_id) DO UPDATE SET
                        patient_id = excluded.patient_id,
                        patient_name = excluded.patient_name,
                        age = excluded.age,
                        gender = excluded.gender,
                        current_stage = excluded.current_stage,
                        data_json = excluded.data_json,
                        updated_at = CURRENT_TIMESTAMP
                """, (
                    encounter.encounter_id,
                    encounter.patient_id,
                    encounter.patient_name,
                    encounter.age,
                    encounter.gender,
                    admitted_val,
                    encounter.encounter_id,
                    stage,
                    data_json
                ))
            else:
                conn.execute("""
                    INSERT INTO encounters (encounter_id, patient_id, patient_name, age, gender, current_stage, data_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(encounter_id) DO UPDATE SET
                        patient_id = excluded.patient_id,
                        patient_name = excluded.patient_name,
                        age = excluded.age,
                        gender = excluded.gender,
                        current_stage = excluded.current_stage,
                        data_json = excluded.data_json,
                        updated_at = CURRENT_TIMESTAMP
                """, (
                    encounter.encounter_id,
                    encounter.patient_id,
                    encounter.patient_name,
                    encounter.age,
                    encounter.gender,
                    stage,
                    data_json
                ))

            # Đồng bộ bảng quan hệ service_requests & diagnostic_reports nếu tồn tại
            if bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_requests'").fetchone()):
                for sr in getattr(encounter, "service_requests", []):
                    sr_d = sr.model_dump() if hasattr(sr, "model_dump") else sr
                    conn.execute("""
                        INSERT OR REPLACE INTO service_requests (
                            request_id, encounter_id, service_code, service_name, modality,
                            category, priority, specimen_source, clinical_indication,
                            ordered_by, ordered_at, status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        sr_d.get("request_id"),
                        encounter.encounter_id,
                        sr_d.get("service_code", ""),
                        sr_d.get("service_name", ""),
                        sr_d.get("modality", "blood_lab"),
                        sr_d.get("category"),
                        sr_d.get("priority", "ROUTINE"),
                        sr_d.get("specimen_source"),
                        sr_d.get("clinical_indication"),
                        sr_d.get("ordered_by"),
                        sr_d.get("ordered_at"),
                        sr_d.get("status", "ORDERED")
                    ))

            if bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='diagnostic_reports'").fetchone()):
                for dr in getattr(encounter, "diagnostic_reports", []):
                    dr_d = dr.model_dump() if hasattr(dr, "model_dump") else dr
                    dr_data = json.dumps(dr_d.get("data_json", {}), ensure_ascii=False) if dr_d.get("data_json") else None
                    conn.execute("""
                        INSERT OR REPLACE INTO diagnostic_reports (
                            report_id, encounter_id, request_id, modality, report_title,
                            technique, findings, impression, recommendation, performer_name,
                            reported_at, data_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        dr_d.get("report_id"),
                        encounter.encounter_id,
                        dr_d.get("request_id"),
                        dr_d.get("modality", "imaging"),
                        dr_d.get("report_title", ""),
                        dr_d.get("technique"),
                        dr_d.get("findings", ""),
                        dr_d.get("impression", ""),
                        dr_d.get("recommendation"),
                        dr_d.get("performer_name"),
                        dr_d.get("reported_at"),
                        dr_data
                    ))

            conn.commit()
        # Đồng bộ cache
        self._put_cache(encounter.encounter_id, encounter)

    def list_encounters(self, limit: int = 50) -> List[Encounter]:
        """Liệt kê danh sách encounters mới nhất."""
        self.db_queries += 1
        with self._get_connection() as conn:
            has_patients_tbl = bool(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='patients'"
            ).fetchone())

            if has_patients_tbl:
                query = """
                    SELECT e.encounter_id, e.patient_id, e.patient_name, e.age, e.gender, e.current_stage, e.data_json,
                           p.chronic_conditions, p.known_allergies, p.home_medications
                    FROM encounters e
                    LEFT JOIN patients p ON e.patient_id = p.patient_id
                    ORDER BY e.updated_at DESC
                    LIMIT ?
                """
            else:
                query = "SELECT * FROM encounters ORDER BY updated_at DESC LIMIT ?"

            cursor = conn.execute(query, (limit,))
            rows = cursor.fetchall()
            encounters = []
            for r in rows:
                eid = r["encounter_id"]
                with self._lock:
                    if eid in self._cache:
                        self.cache_hits += 1
                        self._cache.move_to_end(eid)
                        cached = self._cache[eid]
                        encounters.append(cached.model_copy(deep=True) if hasattr(cached, "model_copy") else cached)
                        continue
                enc = self._row_to_encounter(r)
                self._put_cache(eid, enc)
                encounters.append(enc)
            return encounters

    def clear_cache(self) -> None:
        """Xóa toàn bộ bộ nhớ đệm."""
        self._cache.clear()

    def invalidate(self, encounter_id: str) -> None:
        """Xóa một encounter khỏi bộ nhớ đệm."""
        self._cache.pop(encounter_id, None)

    def get_stats(self) -> Dict[str, int]:
        """Trả về thống kê số lần tránh truy xuất (cache hits) và truy vấn thật (db queries)."""
        return {
            "cache_hits": self.cache_hits,
            "db_queries": self.db_queries,
            "cached_encounters": len(self._cache),
        }

    @classmethod
    def _row_to_encounter(cls, row: sqlite3.Row) -> Encounter:
        """Khôi phục đối tượng Encounter từ dòng kết quả SQLite, hợp nhất dữ liệu bảng và JSON."""
        data = json.loads(row["data_json"]) if row["data_json"] else {}
        row_keys = row.keys()

        # 1. Hợp nhất thông tin cột encounters nếu trong data_json bị thiếu
        if "patient_id" in row_keys and row["patient_id"] and not data.get("patient_id"):
            data["patient_id"] = row["patient_id"]
        if "patient_name" in row_keys and row["patient_name"] and not data.get("patient_name"):
            data["patient_name"] = row["patient_name"]
        if "age" in row_keys and row["age"] is not None and not data.get("age"):
            data["age"] = row["age"]
        if "gender" in row_keys and row["gender"] and not data.get("gender"):
            data["gender"] = row["gender"]
        if "current_stage" in row_keys and row["current_stage"] and not data.get("stage"):
            data["stage"] = row["current_stage"]

        # 2. Hợp nhất thông tin từ bảng patients nếu có JOIN
        if "known_allergies" in row_keys and row["known_allergies"]:
            try:
                p_allergies = json.loads(row["known_allergies"])
                if isinstance(p_allergies, list):
                    existing = set(data.get("allergies", []))
                    data["allergies"] = list(existing.union(p_allergies))
            except Exception as e:
                logger.debug("Failed parsing known_allergies JSON: %s", e)

        if "home_medications" in row_keys and row["home_medications"]:
            try:
                p_meds = json.loads(row["home_medications"])
                if isinstance(p_meds, list):
                    existing = set(data.get("active_medications", []))
                    data["active_medications"] = list(existing.union(p_meds))
            except Exception as e:
                logger.debug("Failed parsing home_medications JSON: %s", e)

        if "chronic_conditions" in row_keys and row["chronic_conditions"]:
            try:
                p_conds = json.loads(row["chronic_conditions"])
                if isinstance(p_conds, list):
                    extracted = []
                    for c in p_conds:
                        if isinstance(c, dict):
                            extracted.append(c.get("icd10") or c.get("title", ""))
                        elif isinstance(c, str):
                            extracted.append(c)
                    existing = set(data.get("comorbidities", []))
                    data["comorbidities"] = list(existing.union(filter(None, extracted)))
            except Exception as e:
                logger.debug("Failed parsing chronic_conditions JSON: %s", e)

        return cls._dict_to_encounter(data)

    @staticmethod
    def _dict_to_encounter(d: Dict) -> Encounter:
        """Khôi phục đối tượng Encounter từ dictionary."""
        gender = d.get("gender", "male")
        if gender not in ("male", "female", "other"):
            gender = "male"
        stage = d.get("stage") or d.get("current_stage", "intake")

        # Flat lab results can be under 'lab_results' or 'lab_results_flat'
        lab_results = d.get("lab_results") or d.get("lab_results_flat") or {}

        # Vitals handling
        vitals = d.get("vitals", {})
        if hasattr(vitals, "to_dict"):
            vitals = vitals.to_dict()

        # Comorbidities & Obstetric status
        comorbidities = d.get("comorbidities", [])
        meta = d.get("metadata", {}) or {}
        is_pregnant = d.get("is_pregnant", False) or bool(meta.get("pregnancy", False))
        trimester = d.get("trimester") or meta.get("trimester")
        if not trimester and is_pregnant:
            gw = meta.get("gestational_age_weeks")
            if gw:
                trimester = 1 if gw <= 13 else (2 if gw <= 27 else 3)
        is_lactating = d.get("is_lactating", False) or bool(meta.get("lactating", False))
        genetic_traits = d.get("genetic_traits", {})
        allergy_details = d.get("allergy_details", [])

        # Parse primary & differential diagnoses
        primary_diag = None
        diff_diags = []

        if d.get("primary_diagnosis"):
            pd = d["primary_diagnosis"]
            primary_diag = ClinicalDiagnosis(
                icd10=pd.get("icd10", ""),
                title=pd.get("title", ""),
                is_primary=True,
                probability=pd.get("probability", 1.0),
                source_id=pd.get("source_id", "")
            )

        for diag_item in d.get("diagnoses", []):
            is_prim = diag_item.get("is_primary", False)
            cd = ClinicalDiagnosis(
                icd10=diag_item.get("icd10", ""),
                title=diag_item.get("title", ""),
                is_primary=is_prim,
                probability=diag_item.get("probability", 1.0 if is_prim else 0.5),
                source_id=diag_item.get("source_id", "")
            )
            if is_prim and primary_diag is None:
                primary_diag = cd
            elif not is_prim:
                diff_diags.append(cd)

        for dd in d.get("differential_diagnoses", []):
            diff_diags.append(
                ClinicalDiagnosis(
                    icd10=dd.get("icd10", ""),
                    title=dd.get("title", ""),
                    is_primary=False,
                    probability=dd.get("probability", 0.0),
                    source_id=dd.get("source_id", "")
                )
            )

        # Parse orders
        orders = []
        for o in d.get("orders", []):
            orders.append(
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

        # Parse service_requests
        service_requests = []
        for sr in d.get("service_requests", []):
            service_requests.append(
                ServiceRequest(
                    request_id=sr.get("request_id", ""),
                    encounter_id=sr.get("encounter_id", d.get("encounter_id", "")),
                    service_code=sr.get("service_code", ""),
                    service_name=sr.get("service_name", ""),
                    modality=sr.get("modality", "blood_lab"),
                    category=sr.get("category"),
                    priority=sr.get("priority", "ROUTINE"),
                    specimen_source=sr.get("specimen_source"),
                    clinical_indication=sr.get("clinical_indication"),
                    ordered_by=sr.get("ordered_by"),
                    ordered_at=sr.get("ordered_at"),
                    status=sr.get("status", "ORDERED"),
                )
            )

        # Parse diagnostic_reports
        diagnostic_reports = []
        for dr in d.get("diagnostic_reports", []):
            diagnostic_reports.append(
                DiagnosticReport(
                    report_id=dr.get("report_id", ""),
                    encounter_id=dr.get("encounter_id", d.get("encounter_id", "")),
                    request_id=dr.get("request_id"),
                    modality=dr.get("modality", "imaging"),
                    report_title=dr.get("report_title", ""),
                    technique=dr.get("technique"),
                    findings=dr.get("findings", ""),
                    impression=dr.get("impression", ""),
                    recommendation=dr.get("recommendation"),
                    performer_name=dr.get("performer_name"),
                    reported_at=dr.get("reported_at"),
                    data_json=dr.get("data_json"),
                )
            )

        # Parse microbiology_ast
        microbiology_ast = []
        for ast in d.get("microbiology_ast", []):
            microbiology_ast.append(
                MicrobiologyAST(
                    organism_name=ast.get("organism_name", ""),
                    specimen=ast.get("specimen", ""),
                    colony_count=ast.get("colony_count"),
                    antibiotic_name=ast.get("antibiotic_name", ""),
                    mic_value=ast.get("mic_value"),
                    mic_unit=ast.get("mic_unit", "mg/L"),
                    interpretation=ast.get("interpretation", "S"),
                    guideline_standard=ast.get("guideline_standard", "CLSI M100"),
                )
            )

        raw_type = (d.get("encounter_type") or "inpatient").lower()
        enc_type = raw_type if raw_type in ("inpatient", "outpatient", "emergency") else "inpatient"
        dept_label = (d.get("department_id") or d.get("department") or "").lower()
        if "hồi sức" in dept_label or "icu" in dept_label:
            dept_id = "icu"
        elif "cấp cứu" in dept_label or "emergency" in dept_label:
            dept_id = "emergency"
        elif "ngoại" in dept_label or "chấn thương" in dept_label or "surgery" in dept_label:
            dept_id = "surgery"
        elif "tim mạch" in dept_label or "cardio" in dept_label:
            dept_id = "cardiology"
        elif "sản" in dept_label or "obgyn" in dept_label:
            dept_id = "obgyn"
        elif "nhi" in dept_label or "ped" in dept_label:
            dept_id = "pediatrics"
        else:
            dept_id = "internal_medicine_general"

        ptf_raw = d.get("prior_treatment_failure")
        ptf = PriorTreatmentFailure(**ptf_raw) if isinstance(ptf_raw, dict) else None
        raw_prev = d.get("previous_labs") or {}
        prev_labs = {}
        if isinstance(raw_prev, dict):
            for pk, pv in raw_prev.items():
                if isinstance(pv, (int, float)):
                    prev_labs[pk] = pv
                elif isinstance(pv, dict) and isinstance(pv.get("value"), (int, float)):
                    prev_labs[pk] = pv["value"]

        enc = Encounter(
            encounter_id=d.get("encounter_id", ""),
            patient_id=d.get("patient_id", ""),
            patient_name=d.get("patient_name", ""),
            age=d.get("age", 0),
            gender=gender,
            encounter_type=enc_type,
            ward_id=d.get("ward_id") or d.get("room"),
            bed_number=d.get("bed_number") or d.get("bed"),
            department_id=dept_id,
            is_pregnant=is_pregnant,
            trimester=trimester,
            is_lactating=is_lactating,
            comorbidities=comorbidities,
            prior_treatment_failure=ptf,
            allergy_details=allergy_details,
            genetic_traits=genetic_traits,
            chief_complaint=d.get("chief_complaint", ""),
            symptoms=d.get("symptoms", []),
            vitals=vitals,
            active_medications=d.get("active_medications", []),
            allergies=d.get("allergies", []),
            lab_results=lab_results,
            previous_labs=prev_labs,
            primary_diagnosis=primary_diag,
            differential_diagnoses=diff_diags,
            pk_tail_watch=d.get("pk_tail_watch"),
            bedside_devices=list(d.get("bedside_devices") or []),
            orders=orders,
            service_requests=service_requests,
            diagnostic_reports=diagnostic_reports,
            microbiology_ast=microbiology_ast,
            stage=stage,
            treatment_day=d.get("treatment_day", 1),
            metadata=d.get("metadata") or d.get("gate_states", {})
        )
        return enc


# Singleton repository mặc định sử dụng SQLite Database bệnh nhân thật
sqlite_encounter_repository = SqliteEncounterRepository()
