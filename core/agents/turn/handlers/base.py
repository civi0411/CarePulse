"""Base Interface for ClinicalTurnEngine Handlers (Clean OOP)."""
from __future__ import annotations

import abc
from core.agents.turn.models import TurnExecutionState


class ICLSHandler(abc.ABC):
    """Interface chuẩn cho từng bộ xử lý sự kiện Cận lâm sàng (Chain of Responsibility)."""

    @property
    @abc.abstractmethod
    def handler_name(self) -> str:
        """Tên định danh duy nhất của handler."""
        pass

    @abc.abstractmethod
    def handle(self, state: TurnExecutionState) -> None:
        """Thực thi xử lý trên TurnExecutionState."""
        pass

