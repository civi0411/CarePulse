"""
Deterministic Safety Grid Facade.
Re-exports from `core.clinical_domains.pharmacy.safety_grid`.
"""
from core.clinical_domains.pharmacy.safety_grid import (
    DeterministicSafetyGrid,
    safety_grid,
)

__all__ = ["DeterministicSafetyGrid", "safety_grid"]
