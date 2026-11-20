"""Bộ phân loại giả cho định tuyến chatbox điều dưỡng: kiểm thử luồng xử lý mà không gọi mô hình thật.

Độ chính xác định tuyến của mô hình thật đo ở tests/clinical/nursing/test_task_routing.py (cần TYPESAFE_API_KEY).
"""
import importlib

import pytest

from core.clinical_domains.nursing.routing import (
    ClassifierUnavailable, Prediction, TaskClassifier, TaskRouter, load_routing_config,
)


class MappingClassifier(TaskClassifier):
    """Trả chức năng đã định sẵn cho từng câu (đã lọc định danh); câu lạ → không khả dụng."""

    def __init__(self, mapping: dict[str, str]):
        self.mapping = mapping
        self.seen: list[str] = []

    def predict(self, text, tasks):
        self.seen.append(text)
        if text not in self.mapping:
            raise ClassifierUnavailable("unmapped")
        chosen = self.mapping[text]
        return Prediction(task_id=chosen, confidence=1.0,
                          probabilities={t.id: float(t.id == chosen) for t in tasks}, clear_request=1.0)


@pytest.fixture
def route_chat(monkeypatch):
    """Gắn bộ phân loại giả vào trợ lý của API /api/v1/nurse/chat; trả về bộ phân loại để kiểm tra câu đã gửi."""
    nurse_router = importlib.import_module("backend.app.presentation.api_v1.routers.nurse_router")

    def install(mapping: dict[str, str]) -> MappingClassifier:
        classifier = MappingClassifier(mapping)
        monkeypatch.setattr(nurse_router.assistant, "router", TaskRouter(load_routing_config(), classifier))
        return classifier

    return install
