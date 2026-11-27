"""Unified Clinical Scoring Package."""
from core.clinical_domains.scoring.base import ClinicalScoreResult, IScoringStrategy
from core.clinical_domains.scoring.doctor_formulas import (
    calculate_cockcroft_gault_crcl,
    calculate_curb65,
    calculate_egfr_ckd_epi,
    calculate_psi,
    calculate_qsofa,
    calculate_shock_index,
    calculate_smart_cop,
    check_red_flags,
)
from core.clinical_domains.scoring.emergency import HEARTStrategy, NEWS2Strategy, WellsPEStrategy, qSOFAStrategy
from core.clinical_domains.scoring.internal_medicine import (
    AlvaradoStrategy,
    BISAPStrategy,
    CURB65Strategy,
    DengueWarningStrategy,
    GlasgowBlatchfordStrategy,
    KDIGOAKIStrategy,
)
from core.clinical_domains.scoring.nursing import BradenStrategy, MorseFallStrategy
from core.clinical_domains.scoring.registry import ScoringRegistry, scoring_registry

__all__ = [
    "ClinicalScoreResult",
    "IScoringStrategy",
    "calculate_curb65",
    "calculate_psi",
    "calculate_smart_cop",
    "calculate_qsofa",
    "check_red_flags",
    "calculate_egfr_ckd_epi",
    "calculate_cockcroft_gault_crcl",
    "calculate_shock_index",
    "NEWS2Strategy",
    "HEARTStrategy",
    "WellsPEStrategy",
    "qSOFAStrategy",
    "BISAPStrategy",
    "GlasgowBlatchfordStrategy",
    "KDIGOAKIStrategy",
    "CURB65Strategy",
    "AlvaradoStrategy",
    "DengueWarningStrategy",
    "MorseFallStrategy",
    "BradenStrategy",
    "ScoringRegistry",
    "scoring_registry",
]
