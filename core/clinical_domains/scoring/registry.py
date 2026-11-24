"""Unified Clinical Scoring Registry Singleton."""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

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

logger = logging.getLogger(__name__)

class ScoringRegistry:
    """Registry quản lý và dispatch các chiến lược tính điểm lâm sàng."""

    def __init__(self):
        self._strategies: Dict[str, IScoringStrategy] = {}
        self._register_defaults()

    def _register_defaults(self):
        self.register(NEWS2Strategy())
        self.register(HEARTStrategy())
        self.register(WellsPEStrategy())
        self.register(BISAPStrategy())
        self.register(GlasgowBlatchfordStrategy())
        self.register(KDIGOAKIStrategy())
        self.register(MorseFallStrategy())
        self.register(BradenStrategy())
        self.register(CURB65Strategy())
        self.register(AlvaradoStrategy())
        self.register(DengueWarningStrategy())
        self.register(qSOFAStrategy())

    def register(self, strategy: IScoringStrategy):
        self._strategies[strategy.score_id.upper()] = strategy

    def get_strategy(self, score_id: str) -> Optional[IScoringStrategy]:
        return self._strategies.get(score_id.upper())

    def get_applicable_strategies(
        self,
        icd10: Optional[str] = None,
        role: Optional[str] = None
    ) -> List[IScoringStrategy]:
        """Lọc các thang điểm phù hợp theo ICD-10 và vai trò lâm sàng."""
        applicable = []
        icd_clean = (icd10 or "").strip().upper()
        role_clean = (role or "").strip().lower()

        for s in self._strategies.values():
            # Kiểm tra vai trò
            if role_clean and s.applicable_roles and role_clean not in s.applicable_roles:
                continue

            # Kiểm tra mã ICD-10
            if not s.applicable_icd_prefixes:
                applicable.append(s)
            elif icd_clean:
                if any(icd_clean.startswith(prefix.upper()) for prefix in s.applicable_icd_prefixes):
                    applicable.append(s)

        return applicable

    def evaluate_all(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
        icd10: Optional[str] = None,
        role: Optional[str] = None,
    ) -> List[ClinicalScoreResult]:
        """Thực hiện tính toán toàn bộ thang điểm phù hợp."""
        strategies = self.get_applicable_strategies(icd10=icd10, role=role)
        results = []
        for s in strategies:
            try:
                res = s.compute(vitals=vitals, labs=labs, context=context)
                results.append(res)
            except Exception as e:
                logger.warning(f"Error computing score {s.score_id}: {e}")
        return results


# Global singleton instance
scoring_registry = ScoringRegistry()

