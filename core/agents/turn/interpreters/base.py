"""OOP Strategy Interface & Registry for Multi-Analyte Paraclinical Panel Interpreters."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class PanelInterpretation(BaseModel):
    """Kết quả diễn giải đa chỉ số tất định kèm mã chứng cứ & nguồn chuẩn."""

    panel_id: str
    panel_name_vi: str
    detected_syndromes: List[str] = Field(default_factory=list)
    severity: Literal["NORMAL", "WARNING", "CRITICAL"] = "NORMAL"
    calculations: Dict[str, Any] = Field(default_factory=dict)
    clinical_findings: List[str] = Field(default_factory=list)
    recommended_next_checks: List[str] = Field(default_factory=list)
    source_id: str = "src-clinical-kg"


class IPanelInterpreter(ABC):
    """Giao diện Strategy cho từng nhóm Panel Cận lâm sàng (Plugin-Extensible)."""

    @property
    @abstractmethod
    def panel_id(self) -> str:
        ...

    @property
    @abstractmethod
    def panel_name_vi(self) -> str:
        ...

    @abstractmethod
    def can_handle(self, labs: Dict[str, float]) -> bool:
        """Kiểm tra bộ xét nghiệm hiện có đủ dữ kiện kích hoạt panel này không."""
        ...

    @abstractmethod
    def interpret(
        self,
        labs: Dict[str, float],
        patient_context: Optional[Dict[str, Any]] = None,
    ) -> PanelInterpretation:
        """Diễn giải tổ hợp nhiều chỉ số theo lưu đồ lâm sàng tất định."""
        ...


class PanelInterpreterRegistry:
    """Sổ đăng ký Plugin các IPanelInterpreter (chạy <5ms ở Làn 1)."""

    def __init__(self) -> None:
        self._interpreters: List[IPanelInterpreter] = []

    def register(self, interpreter: IPanelInterpreter) -> None:
        self._interpreters.append(interpreter)

    def evaluate_applicable(
        self,
        labs: Dict[str, Any],
        patient_context: Optional[Dict[str, Any]] = None,
    ) -> List[PanelInterpretation]:
        """Chuẩn hóa key lab về lowercase float và chạy toàn bộ panel phù hợp."""
        numeric_labs: Dict[str, float] = {}
        for k, v in (labs or {}).items():
            val = v.get("value") if isinstance(v, dict) else v
            if isinstance(val, (int, float)):
                numeric_labs[str(k).strip().lower()] = float(val)

        results: List[PanelInterpretation] = []
        for interp in self._interpreters:
            if interp.can_handle(numeric_labs):
                results.append(interp.interpret(numeric_labs, patient_context or {}))
        return results
