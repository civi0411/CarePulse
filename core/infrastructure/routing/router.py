"""Định tuyến chatbox toàn viện bằng mô hình ra quyết định, không có bộ luật từ khóa dự phòng.

Chấp nhận lựa chọn của mô hình chỉ khi đủ ngưỡng tin cậy, đủ chênh lệch với lựa chọn thứ hai và mô hình xác nhận
yêu cầu rõ ràng. Còn lại (kể cả mô hình lỗi) → hỏi lại người dùng chọn chức năng, không đoán.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass

from .catalogue import RoutingConfig, Task, load_routing_config
from .classifier import ClassifierUnavailable, Prediction, TaskClassifier
from .jev import JevTaskClassifier

logger = logging.getLogger("GlobalTaskRouter")


@dataclass(frozen=True)
class Route:
    task: Task | None                  # None → cần hỏi lại
    options: tuple[Task, ...] = ()     # lựa chọn hiện khi hỏi lại, xếp theo xác suất
    confidence: float | None = None


class TaskRouter:
    def __init__(self, config: RoutingConfig, classifier: TaskClassifier):
        self.config = config
        self.classifier = classifier

    @classmethod
    def from_config(cls, config: RoutingConfig | None = None) -> TaskRouter:
        cfg = config or load_routing_config()
        return cls(cfg, JevTaskClassifier(cfg.classifier))

    def route(
        self,
        text: str,
        context: str,
        chosen: str | None = None,
        role: str | None = None,
    ) -> Route:
        """`text` phải đã lọc định danh. `chosen`: chức năng người dùng tự chọn khi được hỏi lại."""
        tasks = self.config.tasks_for(context, role=role)
        picked = next((t for t in tasks if t.id == chosen and t.clarifiable), None)
        if picked:
            return Route(task=picked)
        if not text:
            return self._clarify(tasks)
        try:
            prediction = self.classifier.predict(text, tasks)
        except ClassifierUnavailable as e:
            logger.warning("Bộ phân loại không khả dụng (%s): hỏi lại người dùng", e)
            return self._clarify(tasks)
        task = next((t for t in tasks if t.id == prediction.task_id), None)
        if task and self._accepts(prediction):
            return Route(task=task, confidence=prediction.confidence)
        return self._clarify(tasks, prediction.probabilities, prediction.confidence)

    def _accepts(self, p: Prediction) -> bool:
        d = self.config.decision
        ranked = sorted(p.probabilities.values(), reverse=True) or [p.confidence]
        margin = ranked[0] - (ranked[1] if len(ranked) > 1 else 0.0)
        return (
            p.confidence >= d.min_confidence
            and margin >= d.min_margin
            and p.clear_request_score >= d.min_clear_request
        )

    def _clarify(
        self,
        tasks: tuple[Task, ...],
        probabilities: Mapping[str, float] | None = None,
        confidence: float | None = None,
    ) -> Route:
        probs = probabilities or {}
        options = sorted((t for t in tasks if t.clarifiable), key=lambda t: -probs.get(t.id, 0.0))
        return Route(
            task=None,
            options=tuple(options[: self.config.decision.max_clarify_options]),
            confidence=confidence,
        )

