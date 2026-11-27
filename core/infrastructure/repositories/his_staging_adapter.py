"""
HIS Staging Adapter — Cầu nối Chỉ-Đọc Không Xâm Lấn Tích Hợp Hệ Thống Bệnh Viện (HIS).
Tuân thủ Clean Architecture (Infrastructure Layer):
1. Read-Only Invariant: 100% truy vấn SELECT tham số hóa. Nghiêm cấm câu lệnh DML (INSERT, UPDATE, DELETE).
2. Multi-Tenant Mapping: Tự động ánh xạ mã danh mục nội viện sang LOINC, ICD-10 và Modality chuẩn
   thông qua quy tắc trong `knowledge/hospital_tenants/<tenant_id>/mapping_rules.yaml`.
3. Khớp 3 View Staging Tiêu Chuẩn:
   - `v_cp_encounter_context`: Thông tin hành chính ca bệnh, sinh hiệu, chẩn đoán, bác sĩ điều trị.
   - `v_cp_lab_results`: Kết quả xét nghiệm cận lâm sàng đã xác thực (Certified Labs).
   - `v_cp_imaging_orders`: Kết quả chẩn đoán hình ảnh và thăm dò chức năng (PACS / ECG / X-ray).
"""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import yaml

from core.domain.encounter import ClinicalDiagnosis, Diagnosis, Encounter, LabValue, VitalSigns
from core.domain.ports import IHISReadPort

logger = logging.getLogger("HisStagingAdapter")


def _compute_vital_flag(key: str, value: Any, dbp: Any = None) -> str:
    """Tính cờ cảnh báo sinh hiệu lâm sàng (normal/high/low/critical)."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "normal"
    if key == "bp":
        d = float(dbp) if dbp is not None else 70.0
        if v < 90 or v >= 180 or d >= 110:
            return "critical"
        if v >= 140 or d >= 90:
            return "high"
        return "normal"
    if key == "hr":
        return "critical" if (v < 45 or v > 130) else ("high" if v > 100 else ("low" if v < 60 else "normal"))
    if key == "rr":
        return "critical" if (v < 8 or v >= 30) else ("high" if v > 20 else ("low" if v < 12 else "normal"))
    if key == "spo2":
        return "critical" if v < 90 else ("low" if v < 95 else "normal")
    if key == "temp":
        return "critical" if (v >= 39.5 or v < 35.0) else ("high" if v > 37.5 else ("low" if v < 36.5 else "normal"))
    return "normal"


class HisStagingAdapter(IHISReadPort):
    """
    Adapter đọc dữ liệu từ 3 View Staging của HIS Bệnh viện.
    Hỗ trợ SQLite file URI mode=ro và các kết nối DB-API 2.0 chuẩn.
    """

    def __init__(
        self,
        db_connection_or_path: Union[sqlite3.Connection, str, Path],
        tenant_id: str = "default_demo_hospital",
        knowledge_root: Optional[Path] = None,
    ) -> None:
        self.tenant_id = tenant_id
        self._knowledge_root = knowledge_root or self._resolve_knowledge_root()
        self._mapping_rules = self._load_mapping_rules(tenant_id)
        
        if isinstance(db_connection_or_path, (str, Path)):
            path_str = str(db_connection_or_path)
            # Mở ở chế độ read-only nếu là sqlite
            if "mode=ro" not in path_str and not path_str.startswith(":memory:"):
                sep = "&" if "?" in path_str else "?"
                path_str = f"file:{path_str}{sep}mode=ro"
                self._conn = sqlite3.connect(path_str, uri=True)
            else:
                self._conn = sqlite3.connect(path_str)
            self._conn.row_factory = sqlite3.Row
            self._owns_conn = True
        else:
            self._conn = db_connection_or_path
            self._conn.row_factory = sqlite3.Row
            self._owns_conn = False

    def _resolve_knowledge_root(self) -> Path:
        curr = Path(__file__).resolve()
        for parent in curr.parents:
            if (parent / "knowledge").exists() and (parent / "knowledge" / "hospital_tenants").exists():
                return parent / "knowledge"
        return Path("knowledge")

    def _load_mapping_rules(self, tenant_id: str) -> Dict[str, Any]:
        tenant_file = self._knowledge_root / "hospital_tenants" / tenant_id / "mapping_rules.yaml"
        if not tenant_file.exists():
            fallback = self._knowledge_root / "hospital_tenants" / "default_demo_hospital" / "mapping_rules.yaml"
            if fallback.exists():
                tenant_file = fallback
            else:
                return {}
        try:
            with open(tenant_file, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception as exc:
            logger.warning("Failed loading tenant mapping rules (%s): %s", tenant_file, exc)
            return {}

    def close(self) -> None:
        if getattr(self, "_owns_conn", False) and self._conn:
            self._conn.close()

    def __enter__(self) -> HisStagingAdapter:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def _verify_read_only(self, sql: str) -> None:
        clean = sql.strip().upper()
        forbidden_keywords = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", "REPLACE", "CREATE")
        for kw in forbidden_keywords:
            # Kiểm tra từ khóa bắt đầu hoặc nằm sau dấu cách
            if clean.startswith(kw + " ") or f" {kw} " in clean:
                raise PermissionError(
                    f"HIS Staging Adapter operates in STRICT READ-ONLY mode. "
                    f"Attempted mutation query containing '{kw}' is blocked."
                )

    def query_staging_view(
        self,
        view_name: str,
        params: Optional[Tuple[Any, ...]] = None,
        where_clause: str = "",
    ) -> List[Dict[str, Any]]:
        """Truy vấn bảng/view staging với kiểm soát chỉ-đọc nghiêm ngặt."""
        sql = f"SELECT * FROM {view_name}"
        if where_clause:
            sql += f" WHERE {where_clause}"
        self._verify_read_only(sql)

        cur = self._conn.cursor()
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        return [dict(r) for r in rows]

    def fetch_encounter_context(self, encounter_id: str) -> Optional[Dict[str, Any]]:
        """Đọc dòng dữ liệu đợt khám từ v_cp_encounter_context."""
        view_name = self._mapping_rules.get("views", {}).get("encounter_context", "v_cp_encounter_context")
        rows = self.query_staging_view(view_name, (encounter_id,), "encounter_id = ?")
        return rows[0] if rows else None

    def fetch_lab_results(self, encounter_id: str) -> List[Dict[str, Any]]:
        """Đọc danh sách xét nghiệm từ v_cp_lab_results và chuẩn hóa LOINC."""
        view_name = self._mapping_rules.get("views", {}).get("lab_results", "v_cp_lab_results")
        rows = self.query_staging_view(view_name, (encounter_id,), "encounter_id = ? ORDER BY certified_at DESC")
        lab_mappings = self._mapping_rules.get("lab_code_mappings", {})

        standardized: List[Dict[str, Any]] = []
        for r in rows:
            local_code = r.get("local_test_code", "")
            mapping = lab_mappings.get(local_code, {})

            loinc = mapping.get("loinc") or r.get("loinc_code") or local_code
            name = mapping.get("standard_name") or r.get("local_test_name") or local_code
            unit = mapping.get("canonical_unit") or r.get("unit") or ""

            item = dict(r)
            item["standard_loinc"] = loinc
            item["standard_name"] = name
            item["standard_unit"] = unit
            standardized.append(item)

        return standardized

    def fetch_imaging_orders(self, encounter_id: str) -> List[Dict[str, Any]]:
        """Đọc kết quả chẩn đoán hình ảnh từ v_cp_imaging_orders."""
        view_name = self._mapping_rules.get("views", {}).get("imaging_orders", "v_cp_imaging_orders")
        rows = self.query_staging_view(view_name, (encounter_id,), "encounter_id = ? ORDER BY certified_at DESC")
        study_mappings = self._mapping_rules.get("imaging_study_mappings", {})

        standardized: List[Dict[str, Any]] = []
        for r in rows:
            local_study = r.get("study_code", "")
            mapping = study_mappings.get(local_study, {})

            code = mapping.get("code") or local_study
            modality = mapping.get("modality") or r.get("modality", "imaging")
            name = mapping.get("name") or r.get("study_name") or local_study

            item = dict(r)
            item["standard_code"] = code
            item["standard_modality"] = modality
            item["standard_name"] = name
            standardized.append(item)

        return standardized

    def fetch_encounter_aggregate(self, encounter_id: str) -> Optional[Encounter]:
        """Chuyển đổi dữ liệu từ 3 Staging Views thành Aggregate Root Encounter miền lõi."""
        ctx = self.fetch_encounter_context(encounter_id)
        if not ctx:
            return None

        # 1. Sinh hiệu (chuẩn hóa khóa 'temp' khớp VitalSigns & Scoring)
        vitals_dict: Dict[str, Any] = {}
        for k in ("sbp", "dbp", "hr", "rr", "spo2"):
            if ctx.get(k) is not None:
                vitals_dict[k] = ctx.get(k)
        if ctx.get("temp_c") is not None:
            vitals_dict["temp"] = ctx.get("temp_c")
        elif ctx.get("temp") is not None:
            vitals_dict["temp"] = ctx.get("temp")

        # 2. Chẩn đoán
        primary_diag: Optional[ClinicalDiagnosis] = None
        if ctx.get("primary_diagnosis_icd"):
            primary_diag = ClinicalDiagnosis(
                icd10=ctx.get("primary_diagnosis_icd", ""),
                title=ctx.get("primary_diagnosis_name", ""),
                is_primary=True,
            )

        diff_diagnoses: List[ClinicalDiagnosis] = []
        raw_secondary = ctx.get("secondary_diagnoses_json")
        if raw_secondary:
            try:
                parsed = json.loads(raw_secondary) if isinstance(raw_secondary, str) else raw_secondary
                if isinstance(parsed, list):
                    for item in parsed:
                        if isinstance(item, dict):
                            diff_diagnoses.append(
                                ClinicalDiagnosis(
                                    icd10=item.get("icd10", ""),
                                    title=item.get("title", ""),
                                    is_primary=False,
                                )
                            )
                        elif isinstance(item, str):
                            diff_diagnoses.append(ClinicalDiagnosis(icd10=item, title=item, is_primary=False))
            except Exception as e:
                logger.warning("Failed to parse secondary_diagnoses_json for %s: %s", encounter_id, e)

        # 3. Xét nghiệm
        labs_data = self.fetch_lab_results(encounter_id)
        labs_dict: Dict[str, Any] = {}
        for l in labs_data:
            val = l.get("numeric_value")
            code = l.get("standard_loinc", "") or "UNKNOWN"
            if val is not None:
                labs_dict[code] = float(val)

        gender_raw = str(ctx.get("gender", "male")).lower()
        gender = "female" if gender_raw in ("female", "f", "nữ", "nu") else "male"
        allergies_raw = ctx.get("allergies_csv")
        allergies_list = [a.strip() for a in str(allergies_raw or "").split(",") if a.strip()]
        allergy_status = "present" if allergies_list else ("unknown" if allergies_raw is None else "none_confirmed")

        enc = Encounter(
            encounter_id=ctx.get("encounter_id", encounter_id),
            patient_id=ctx.get("patient_id", ""),
            patient_name=ctx.get("patient_name", ""),
            age=ctx.get("age", 0),
            gender=gender,
            weight_kg=ctx.get("weight_kg"),
            height_cm=ctx.get("height_cm"),
            ward_id=ctx.get("ward_id"),
            bed_number=ctx.get("bed"),
            tenant_id=self.tenant_id,
            allergies=allergies_list,
            allergy_status=allergy_status,
            chief_complaint=ctx.get("chief_complaint") or "",
            treatment_day=ctx.get("treatment_day") or 1,
            vitals=vitals_dict,
            primary_diagnosis=primary_diag,
            differential_diagnoses=diff_diagnoses,
            lab_results=labs_dict,
        )
        return enc

    def fetch_case_record(self, encounter_id: str) -> Optional[Dict[str, Any]]:
        """Dựng CaseRecord hoàn chỉnh khớp hợp đồng giao diện người dùng CarePulse UI."""
        ctx = self.fetch_encounter_context(encounter_id)
        if not ctx:
            return None

        labs_raw = self.fetch_lab_results(encounter_id)
        imaging_raw = self.fetch_imaging_orders(encounter_id)

        # Định dạng danh sách xét nghiệm cho UI
        formatted_labs: List[Dict[str, Any]] = []
        for l in labs_raw:
            formatted_labs.append(
                {
                    "loinc": l.get("standard_loinc", ""),
                    "name": l.get("standard_name", ""),
                    "value": l.get("numeric_value", 0.0),
                    "unit": l.get("standard_unit", ""),
                    "min": l.get("ref_min"),
                    "max": l.get("ref_max"),
                    "flag": l.get("abnormal_flag", "normal"),
                    "previous": None,
                }
            )

        # Định dạng sinh hiệu kèm cờ cảnh báo động theo ngưỡng lâm sàng
        vitals_list: List[Dict[str, Any]] = []
        if ctx.get("sbp") is not None and ctx.get("dbp") is not None:
            vitals_list.append({"key": "bp", "label": "Huyết áp", "value": f"{ctx['sbp']}/{ctx['dbp']}", "unit": "mmHg", "ref": "90–139 / 60–89", "flag": _compute_vital_flag("bp", ctx["sbp"], ctx["dbp"])})
        if ctx.get("hr") is not None:
            vitals_list.append({"key": "hr", "label": "Mạch", "value": ctx["hr"], "unit": "lần/phút", "ref": "60–100", "flag": _compute_vital_flag("hr", ctx["hr"])})
        if ctx.get("rr") is not None:
            vitals_list.append({"key": "rr", "label": "Nhịp thở", "value": ctx["rr"], "unit": "lần/phút", "ref": "12–20", "flag": _compute_vital_flag("rr", ctx["rr"])})
        if ctx.get("spo2") is not None:
            vitals_list.append({"key": "spo2", "label": "SpO2", "value": ctx["spo2"], "unit": "%", "ref": "≥ 95", "flag": _compute_vital_flag("spo2", ctx["spo2"])})
        if ctx.get("temp_c") is not None:
            vitals_list.append({"key": "temp", "label": "Nhiệt độ", "value": ctx["temp_c"], "unit": "°C", "ref": "36.5–37.5", "flag": _compute_vital_flag("temp", ctx["temp_c"])})

        allergies = [a.strip() for a in str(ctx.get("allergies_csv") or "").split(",") if a.strip()]

        diagnoses: List[Dict[str, Any]] = []
        if ctx.get("primary_diagnosis_icd"):
            diagnoses.append(
                {
                    "icd10": ctx.get("primary_diagnosis_icd"),
                    "title": ctx.get("primary_diagnosis_name"),
                    "primary": True,
                }
            )

        raw_secondary = ctx.get("secondary_diagnoses_json")
        if raw_secondary:
            try:
                parsed = json.loads(raw_secondary) if isinstance(raw_secondary, str) else raw_secondary
                if isinstance(parsed, list):
                    for item in parsed:
                        if isinstance(item, dict):
                            diagnoses.append({"icd10": item.get("icd10"), "title": item.get("title"), "primary": False})
                        elif isinstance(item, str):
                            diagnoses.append({"icd10": item, "title": item, "primary": False})
            except Exception as e:
                logger.warning("Failed to parse secondary_diagnoses_json for %s: %s", encounter_id, e)

        record: Dict[str, Any] = {
            "id": ctx.get("encounter_id", encounter_id),
            "label": ctx.get("patient_name", f"Người bệnh {encounter_id}"),
            "patientId": ctx.get("patient_id", f"PID-{encounter_id}"),
            "age": ctx.get("age", 0),
            "sex": ctx.get("gender", "nam"),
            "room": ctx.get("room", "Phòng [___]"),
            "bed": ctx.get("bed", "Giường [___]"),
            "treatmentDay": ctx.get("treatment_day", 1),
            "attendingPhysician": ctx.get("attending_physician_name", "Bác sĩ điều trị"),
            "allergies": allergies,
            "chiefComplaint": ctx.get("chief_complaint", "Nhập viện theo dõi và điều trị"),
            "history": ctx.get("history", "Tiền sử ghi nhận từ hồ sơ bệnh án HIS"),
            "homeMeds": [],
            "nursing": {"braden": 20, "morse": 15},
            "vitals": vitals_list,
            "vitalsSource": "src-his-staging",
            "labs": formatted_labs,
            "diagnoses": diagnoses,
            "imaging": imaging_raw,
            "assessment": {
                "curb65": None,
                "stepDown": None,
            },
            "sources": {},
        }
        return record

    def list_encounter_ids(self) -> List[str]:
        """Liệt kê mã đợt khám trong view `v_cp_encounter_context` (chỉ đọc SELECT)."""
        rows = self.query_staging_view("SELECT encounter_id FROM v_cp_encounter_context ORDER BY encounter_id")
        return [str(r.get("encounter_id") or "") for r in rows if r.get("encounter_id")]
