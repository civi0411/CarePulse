"""
Domain Event Schema Adapter for Event Sourcing & CQRS.
Re-exports canonical domain models from core.domain.events.
"""
from core.domain.events import Actor, DomainEvent, Provenance

__all__ = ["Actor", "DomainEvent", "Provenance"]
