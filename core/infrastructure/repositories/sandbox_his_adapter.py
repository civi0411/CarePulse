"""Sandbox HIS Read-Only Adapter triển khai `IHISReadPort` trên EncounterRepository + Seed Cases."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.domain.encounter import Encounter
from core.domain.ports import EncounterRepository, IHISReadPort


class SandboxHISAdapter(IHISReadPort):
    """Cầu nối HIS Sandbox thuần chỉ-đọc cho phát triển/demo không đụng WardService."""

    def __init__(self, repo: Optional[EncounterRepository] = None) -> None:
        self._repo = repo

    @property
    def repo(self) -> EncounterRepository:
        if self._repo is None:
            from core.infrastructure.repositories import encounter_repository
            self._repo = encounter_repository
        return self._repo

    def fetch_encounter_aggregate(self, encounter_id: str) -> Optional[Encounter]:
        return self.repo.get_by_id(encounter_id)

    def fetch_lab_results(self, encounter_id: str) -> List[Dict[str, Any]]:
        enc = self.repo.get_by_id(encounter_id)
        if not enc:
            return []
        labs = getattr(enc, "lab_results", None) or getattr(enc, "labs", None) or {}
        return [{"loinc": k, "value": v} for k, v in labs.items()]

    def fetch_imaging_orders(self, encounter_id: str) -> List[Dict[str, Any]]:
        enc = self.repo.get_by_id(encounter_id)
        if not enc:
            return []
        return list(getattr(enc, "imaging_reports", None) or [])

    def list_encounter_ids(self) -> List[str]:
        return [e.encounter_id for e in self.repo.list_encounters(limit=500)]


sandbox_his_adapter = SandboxHISAdapter()

