"""
Domain Events Package (Pure Domain Layer).
Định nghĩa các Domain Events bất biến trong hệ thống CarePulse theo chuẩn Event Sourcing.
Tuân thủ Bất biến số 5: Append-Only Event Store.
"""
from __future__ import annotations

from core.infrastructure.events.schema import (
    Actor,
    DomainEvent,
    Provenance,
)

__all__ = ["DomainEvent", "Actor", "Provenance"]

