"""
Clinical Risk Scoring & Red Flags Facade.
Re-exports from `core.clinical_domains.doctor.scoring`.
"""
from core.clinical_domains.doctor.scoring import (
    calculate_curb65,
    calculate_psi,
    calculate_qsofa,
    calculate_smart_cop,
    check_red_flags,
)

__all__ = [
    "calculate_curb65",
    "calculate_psi",
    "calculate_smart_cop",
    "calculate_qsofa",
    "check_red_flags",
]
