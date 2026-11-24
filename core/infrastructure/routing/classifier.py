"""Cổng phân loại chức năng: nhận câu đã lọc định danh và danh sách chức năng, trả dự đoán có xác suất.

Bộ định tuyến chỉ làm việc với cổng này, không biết bên dưới là mô hình nào.
"""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from core.domain.ports import TaskClassifier as BaseTaskClassifier


@dataclass(frozen=True)
class Prediction:
    task_id: str
    confidence: float
    probabilities: Mapping[str, float]
    clear_request_score: float = 1.0

    def __init__(
        self,
        task_id: str,
        confidence: float,
        probabilities: Mapping[str, float],
        clear_request_score: float | None = None,
        clear_request: float | None = None,
    ):
        score = (
            clear_request_score
            if clear_request_score is not None
            else (clear_request if clear_request is not None else 1.0)
        )
        object.__setattr__(self, "task_id", task_id)
        object.__setattr__(self, "confidence", float(confidence))
        object.__setattr__(self, "probabilities", probabilities)
        object.__setattr__(self, "clear_request_score", float(score))

    @property
    def clear_request(self) -> float:
        """Alias tương thích ngược."""
        return self.clear_request_score


class ClassifierUnavailable(Exception):
    """Không gọi được mô hình hoặc phản hồi không hợp lệ: bên gọi hỏi lại người dùng, không đoán."""


class TaskClassifier(BaseTaskClassifier):
    @abstractmethod
    def predict(self, text: str, tasks: Sequence[Any]) -> Prediction:
        """`text` phải đã qua bộ lọc định danh."""
