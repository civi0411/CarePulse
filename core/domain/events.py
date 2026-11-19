"""
Domain Events Package (Pure Domain Layer).
Định nghĩa các Domain Events bất biến trong hệ thống CarePulse theo chuẩn Event Sourcing.
Tuân thủ Bất biến số 5: Append-Only Event Store.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class Actor(BaseModel):
    user_id: str
    role: str                       # "attending_physician", "clinical_pharmacist", "charge_nurse", "system"
    department: Optional[str] = "internal_medicine"


class Provenance(BaseModel):
    agent_id: Optional[str] = None
    model_name: Optional[str] = None
    prompt_version: Optional[str] = None
    source_ids: list[str] = Field(default_factory=list)
    confidence: Optional[float] = None


class DomainEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str                 # e.g., "condition.confirmed"
    aggregate_id: str               # e.g., "encounter-V2611-0042"
    aggregate_type: str             # "Encounter", "CarePlan", "MedicationRequest"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    actor: Actor
    payload: Dict[str, Any]         # FHIR resource snapshot
    causation_id: Optional[str] = None
    correlation_id: Optional[str] = None
    provenance: Optional[Provenance] = None


__all__ = ["DomainEvent", "Actor", "Provenance"]
