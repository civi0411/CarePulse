"""Base Interfaces & Result Model for Clinical Scoring Strategies."""
from __future__ import annotations

import abc
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class ClinicalScoreResult(BaseModel):
    """Kết quả tính toán thang điểm lâm sàng chuẩn hóa."""
    score_id: str
    name_vi: str
    score_value: float
    risk_tier: str  # LOW, MODERATE, HIGH, CRITICAL, VERY_HIGH
    interpretation_vi: str
    recommendation_vi: str
    escalation_action: Optional[str] = None
    breakdown: List[Dict[str, Any]] = Field(default_factory=list)
    source_guideline: str = ""
    is_applicable: bool = True


class IScoringStrategy(abc.ABC):
    """Interface trừu tượng cho chiến lược tính điểm lâm sàng."""

    @property
    @abc.abstractmethod
    def score_id(self) -> str:
        """Mã định danh duy nhất của thang điểm (NEWS2, HEART, ...)."""
        pass

    @property
    @abc.abstractmethod
    def name_vi(self) -> str:
        """Tên tiếng Việt chuẩn y khoa."""
        pass

    @property
    @abc.abstractmethod
    def applicable_icd_prefixes(self) -> List[str]:
        """Danh sách tiền tố mã ICD-10 áp dụng (rỗng nghĩa là áp dụng phổ quát)."""
        pass

    @property
    @abc.abstractmethod
    def applicable_roles(self) -> List[str]:
        """Các vai trò lâm sàng quan tâm (doctor, nurse, pharmacist)."""
        pass

    @abc.abstractmethod
    def compute(
        self,
        vitals: Dict[str, Any],
        labs: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClinicalScoreResult:
        """Thực hiện tính toán điểm số tiền định (Deterministic)."""
        pass


# =========================================================================
# 1. NEWS2 Strategy (National Early Warning Score 2)
# =========================================================================
