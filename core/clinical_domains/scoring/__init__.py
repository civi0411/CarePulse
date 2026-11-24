"""Unified Clinical Scoring Package."""
from core.clinical_domains.scoring.base import ClinicalScoreResult, IScoringStrategy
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
