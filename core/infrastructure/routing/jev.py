"""Adapter TypeSafe Jev (System One API) cho cổng TaskClassifier.

Một yêu cầu gồm hai câu hỏi: Choice chọn chức năng (criteria = {mã chức năng: mô tả}) và Noul hỏi tin nhắn
có yêu cầu rõ ràng không (Choice không có lựa chọn "không chắc"). Mọi lỗi mạng, HTTP, quá thời gian hay phản hồi
sai dạng đều thành ClassifierUnavailable. Nhật ký chỉ ghi mã lỗi, không ghi nội dung tin nhắn.
"""
from __future__ import annotations

import os
from collections.abc import Sequence

import httpx

from .catalogue import ClassifierSettings, Task
from .classifier import ClassifierUnavailable, Prediction, TaskClassifier

TASK_QUESTION = "task"
CLEAR_QUESTION = "clear_request"


class JevTaskClassifier(TaskClassifier):
    def __init__(self, settings: ClassifierSettings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self._transport = transport

    def _api_key(self) -> str:
        return next((os.environ.get(name, "") for name in self.settings.api_key_env if os.environ.get(name)), "")

    def payload(self, text: str, tasks: Sequence[Task]) -> dict:
        return {
            "model": self.settings.model,
            "state": text,
            "questions": {
                TASK_QUESTION: {
                    "type": "choice",
                    "instructions": self.settings.task_instructions,
                    "criteria": {t.id: t.description for t in tasks},
                },
                CLEAR_QUESTION: {"type": "noul", "instructions": self.settings.clear_request_instructions},
            },
        }

    def predict(self, text: str, tasks: Sequence[Task]) -> Prediction:
        api_key = self._api_key()
        if not api_key:
            raise ClassifierUnavailable("missing_api_key")
        try:
            with httpx.Client(timeout=self.settings.timeout_seconds, transport=self._transport) as client:
                resp = client.post(
                    self.settings.endpoint,
                    json=self.payload(text, tasks),
                    headers={"Authorization": f"Bearer {api_key}"},
                )
        except httpx.HTTPError as e:
            raise ClassifierUnavailable(type(e).__name__) from e
        if resp.status_code != 200:
            raise ClassifierUnavailable(f"http_{resp.status_code}")
        return self._parse(resp, {t.id for t in tasks})

    @staticmethod
    def _parse(resp: httpx.Response, task_ids: set[str]) -> Prediction:
        try:
            answers = resp.json()["answers"]
            choice, clear = answers[TASK_QUESTION], answers[CLEAR_QUESTION]
            prediction = Prediction(
                task_id=str(choice["choice"]),
                confidence=float(choice["confidence"]),
                probabilities={str(k): float(v) for k, v in choice["probabilities"].items()},
                clear_request_score=float(clear["noul"]),
            )
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise ClassifierUnavailable("malformed_response") from e
        if prediction.task_id not in task_ids:
            raise ClassifierUnavailable("unknown_choice")
        return prediction

