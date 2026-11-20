"""Cổng phân loại chức năng: nhận câu đã lọc định danh và danh sách chức năng, trả dự đoán có xác suất.

Bộ định tuyến chỉ làm việc với cổng này, không biết bên dưới là mô hình nào.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .catalogue import Task


@dataclass(frozen=True)
class Prediction:
    task_id: str
    confidence: float
    probabilities: Mapping[str, float]
    clear_request: float   # xác suất tin nhắn yêu cầu rõ ràng một chức năng trong danh sách


class ClassifierUnavailable(Exception):
    """Không gọi được mô hình hoặc phản hồi không hợp lệ: bên gọi hỏi lại người dùng, không đoán."""


class TaskClassifier(ABC):
    @abstractmethod
    def predict(self, text: str, tasks: Sequence[Task]) -> Prediction:
        """`text` phải đã qua bộ lọc định danh."""
