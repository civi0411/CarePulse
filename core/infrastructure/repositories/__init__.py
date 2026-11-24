"""
Infrastructure Repositories Package.
Concrete driven adapters implementing `core.domain.ports.EncounterRepository`.
"""
from core.infrastructure.repositories.in_memory_encounter_repo import (
    InMemoryEncounterRepository,
)
from core.infrastructure.repositories.sqlite_encounter_repo import (
    SqliteEncounterRepository,
    sqlite_encounter_repository,
)

# Mặc định sử dụng SqliteEncounterRepository kết nối với SQLite database bệnh nhân thật
encounter_repository = sqlite_encounter_repository

__all__ = [
    "InMemoryEncounterRepository",
    "SqliteEncounterRepository",
    "sqlite_encounter_repository",
    "encounter_repository",
]
