"""
Infrastructure Repositories Package.
Concrete driven adapters implementing `core.domain.ports.EncounterRepository`.
"""
from core.infrastructure.repositories.in_memory_encounter_repo import (
    InMemoryEncounterRepository,
    encounter_repository,
)
from core.infrastructure.repositories.sqlite_encounter_repo import (
    SqliteEncounterRepository,
)

__all__ = [
    "InMemoryEncounterRepository",
    "encounter_repository",
    "SqliteEncounterRepository",
]
