"""
In-Memory Encounter Repository (Pitching & Demo Adapter).
Mô phỏng cơ sở dữ liệu EMR/HIS của bệnh viện với 5 ca bệnh điển hình,
tuân thủ tuyệt đối Driven Port `EncounterRepository`.
"""
from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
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

logger = logging.getLogger("InMemoryEncounterRepository")


def _map_department_id(dept_label: str) -> str:
    d = (dept_label or "").lower()
    if "hồi sức" in d or "icu" in d:
        return "icu"
    if "cấp cứu" in d:
        return "emergency"
    if "ngoại" in d or "chấn thương" in d or "phẫu thuật" in d:
        return "surgery"
    if "tim mạch" in d:
        return "cardiology"
    if "sản" in d:
        return "obgyn"
    if "nhi" in d:
        return "pediatrics"
    return "internal_medicine_general"


class InMemoryEncounterRepository(EncounterRepository):
    """Kho lưu trữ trong bộ nhớ phục vụ pitching & demo không cần chạm hạ tầng thật."""

    def __init__(self):
        self._storage: Dict[str, Encounter] = {}
        self._patient_aliases: Dict[str, str] = {}
        self._seed_pitch_cases()

    def _seed_pitch_cases(self) -> None:
        """Nạp các ca bệnh chuẩn hóa từ data/patients/seeds/clinical_cases.json."""
        root = Path(__file__).resolve().parents[3]
        seeds_file = root / "data" / "patients" / "seeds" / "clinical_cases.json"
        if not seeds_file.exists():
            seeds_file = root / "data" / "seeds" / "clinical_cases.json"

        if seeds_file.exists():
            try:
                with open(seeds_file, "r", encoding="utf-8") as f:
                    data = json.load(f)

                for p in data.get("patients", []):
                    pid = p.get("patient_id")
                    legacy_pid = p.get("legacy_patient_id")
                    if legacy_pid and pid:
                        self._patient_aliases[legacy_pid] = pid
                        self._patient_aliases[pid] = legacy_pid

                    pname = p.get("full_name")
                    dob_year = p.get("dob_year", 1960)
                    age = 2026 - dob_year
                    gender = p.get("gender", "male")
                    allergies = p.get("known_allergies", [])
                    home_meds = p.get("home_medications", [])

                    for enc_data in p.get("encounters", []):
                        enc_id = enc_data.get("encounter_id")
                        vitals = enc_data.get("vitals", {})
                        lab_results = enc_data.get("lab_results_flat", {})
                        prev_labs = enc_data.get("previous_labs", {})

                        primary_diag = None
                        diff_diags: List[ClinicalDiagnosis] = []
                        comorb_codes = [c.get("icd10") for c in p.get("chronic_conditions", []) if isinstance(c, dict) and c.get("icd10")]
                        for d in enc_data.get("diagnoses", []):
                            diag_obj = ClinicalDiagnosis(
                                icd10=d.get("icd10", ""),
                                title=d.get("title", ""),
                                is_primary=bool(d.get("is_primary")),
                                probability=d.get("probability", 1.0),
                                source_id=d.get("source_id", "src-by-cap-2020"),
                            )
                            if d.get("is_primary") and primary_diag is None:
                                primary_diag = diag_obj
                            else:
                                diff_diags.append(diag_obj)
                                if diag_obj.icd10 and diag_obj.icd10 not in comorb_codes:
                                    comorb_codes.append(diag_obj.icd10)

                        active_meds = enc_data.get("active_medications", home_meds)
                        raw_type = (enc_data.get("encounter_type") or "inpatient").lower()
                        enc_type = raw_type if raw_type in ("inpatient", "outpatient", "emergency") else "inpatient"

                        orders_list = [
                            ClinicalOrder(
                                id=o.get("id"),
                                order_type=o.get("order_type", "medication"),
                                item_name=o.get("item_name", ""),
                                dose=o.get("dose"),
                                route=o.get("route"),
                                frequency=o.get("frequency"),
                                instructions=o.get("instructions"),
                                prescribed_by=o.get("prescribed_by"),
                                status="active" if o.get("is_verified") else "draft",
                                is_verified=bool(o.get("is_verified", False)),
                            )
                            for o in enc_data.get("orders", [])
                            if isinstance(o, dict) and o.get("item_name")
                        ]
                        srv_reqs = [
                            ServiceRequest(**sr)
                            for sr in enc_data.get("service_requests", [])
                            if isinstance(sr, dict) and sr.get("request_id")
                        ]
                        diag_reps = [
                            DiagnosticReport(**dr)
                            for dr in enc_data.get("diagnostic_reports", [])
                            if isinstance(dr, dict) and dr.get("report_id")
                        ]
                        micro_ast = [
                            MicrobiologyAST(**ma)
                            for ma in enc_data.get("microbiology_ast", [])
                            if isinstance(ma, dict) and ma.get("organism_name")
                        ]
                        ptf_raw = enc_data.get("prior_treatment_failure")
                        ptf = PriorTreatmentFailure(**ptf_raw) if isinstance(ptf_raw, dict) else None

                        encounter = Encounter(
                            encounter_id=enc_id,
                            patient_id=pid,
                            patient_name=pname,
                            age=age,
                            gender=gender,
                            encounter_type=enc_type,
                            ward_id=enc_data.get("room"),
                            bed_number=enc_data.get("bed"),
                            department_id=_map_department_id(enc_data.get("department", "")),
                            comorbidities=comorb_codes,
                            prior_treatment_failure=ptf,
                            chief_complaint=enc_data.get("chief_complaint", ""),
                            symptoms=enc_data.get("symptoms", []),
                            vitals=VitalSigns(**vitals).to_dict() if vitals else {},
                            active_medications=list(active_meds),
                            allergies=list(allergies),
                            lab_results=lab_results,
                            previous_labs=prev_labs,
                            primary_diagnosis=primary_diag,
                            differential_diagnoses=diff_diags,
                            pk_tail_watch=enc_data.get("pk_tail_watch"),
                            bedside_devices=list(enc_data.get("bedside_devices") or []),
                            orders=orders_list,
                            service_requests=srv_reqs,
                            diagnostic_reports=diag_reps,
                            microbiology_ast=micro_ast,
                            treatment_day=enc_data.get("treatment_day", 1),
                            stage=enc_data.get("stage", "intake"),
                        )
                        self._storage[enc_id] = encounter

                if self._storage:
                    return
            except Exception as e:
                logger.warning("Không thể nạp clinical_cases.json: %s", e)

    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        enc = self._storage.get(encounter_id)
        return copy.deepcopy(enc) if enc else None

    def get_by_patient_id(self, patient_id: str) -> List[Encounter]:
        target_ids = {patient_id}
        if patient_id in self._patient_aliases:
            target_ids.add(self._patient_aliases[patient_id])
        return [
            copy.deepcopy(e)
            for e in self._storage.values()
            if e.patient_id in target_ids
        ]

    def save(self, encounter: Encounter) -> None:
        self._storage[encounter.encounter_id] = copy.deepcopy(encounter)

    def list_encounters(self, limit: int = 50) -> List[Encounter]:
        return [copy.deepcopy(e) for e in list(self._storage.values())[:limit]]


# Singleton instance dùng chung
encounter_repository: EncounterRepository = InMemoryEncounterRepository()

