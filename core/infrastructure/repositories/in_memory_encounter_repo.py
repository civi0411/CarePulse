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
    Encounter,
    LabValue,
    VitalSigns,
)
from core.domain.ports import EncounterRepository

logger = logging.getLogger("InMemoryEncounterRepository")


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
                        for d in enc_data.get("diagnoses", []):
                            if d.get("is_primary"):
                                primary_diag = ClinicalDiagnosis(
                                    icd10=d.get("icd10", ""),
                                    title=d.get("title", ""),
                                    is_primary=True,
                                    probability=d.get("probability", 1.0),
                                    source_id=d.get("source_id", "src-by-cap-2020"),
                                )
                                break

                        active_meds = enc_data.get("active_medications", home_meds)

                        encounter = Encounter(
                            encounter_id=enc_id,
                            patient_id=pid,
                            patient_name=pname,
                            age=age,
                            gender=gender,
                            chief_complaint=enc_data.get("chief_complaint", ""),
                            symptoms=enc_data.get("symptoms", []),
                            vitals=VitalSigns(**vitals).to_dict() if vitals else {},
                            active_medications=list(active_meds),
                            allergies=list(allergies),
                            lab_results=lab_results,
                            previous_labs=prev_labs,
                            primary_diagnosis=primary_diag,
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

