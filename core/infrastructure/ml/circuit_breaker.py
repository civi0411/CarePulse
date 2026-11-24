"""
ModelCircuitBreaker — Giao thức dự phòng khi DL/ML model offline (Chương 16 §16.5).

Tier B/S models có thể lỗi/timeout mà KHÔNG được làm gián đoạn clinical flow.
Circuit breaker tự động trả None khi model quá chậm hoặc crash liên tiếp,
cho phép hệ thống fallback sang Tier A certified facts hoặc text RIS.
"""

import time
import logging
import concurrent.futures
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from enum import Enum

log = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "CLOSED"       # Bình thường — cho phép gọi model
    OPEN = "OPEN"           # Đang lỗi — chặn tất cả, trả None ngay
    HALF_OPEN = "HALF_OPEN" # Thăm dò — cho thử 1 call để kiểm tra phục hồi


@dataclass
class ModelCircuitBreaker:
    """
    Circuit breaker cho từng DL/ML model (Tier B/S).

    Nếu model lỗi/timeout → trả None ngay, không làm gián đoạn clinical flow.
    Clinical flow tiếp tục với Tier A certified facts; UI hiện fallback message.

    Usage:
        cb = ModelCircuitBreaker(model_id="vindrcxr_v2", timeout_s=2.0)
        result = cb.call(cxr_model.predict, dicom_pixels)
        if result is None:
            result = parse_ris_text_fallback(ris_impression)
    """
    model_id: str
    timeout_s: float = 2.0           # Timeout per call (giây)
    failure_threshold: int = 3       # Số lỗi liên tiếp trước khi OPEN
    recovery_timeout_s: float = 60.0 # Giây chờ trước khi thử HALF_OPEN

    _state: CircuitState = field(default=CircuitState.CLOSED, init=False, repr=False)
    _failure_count: int = field(default=0, init=False, repr=False)
    _last_failure_time: float = field(default=0.0, init=False, repr=False)

    def call(self, fn: Callable, *args, **kwargs) -> Optional[Any]:
        """
        Gọi fn(*args, **kwargs) với circuit breaker bảo vệ.
        Trả None nếu: circuit đang OPEN, hoặc fn timeout/raise exception.
        """
        if self._state == CircuitState.OPEN:
            if time.time() - self._last_failure_time > self.recovery_timeout_s:
                self._state = CircuitState.HALF_OPEN
                log.info("[%s] Circuit → HALF_OPEN, thăm dò phục hồi", self.model_id)
            else:
                log.debug("[%s] Circuit OPEN — bỏ qua call", self.model_id)
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
            future = ex.submit(fn, *args, **kwargs)
            try:
                result = future.result(timeout=self.timeout_s)
                self._on_success()
                return result
            except (concurrent.futures.TimeoutError, Exception) as exc:
                self._on_failure(exc)
                return None

    def _on_success(self) -> None:
        self._failure_count = 0
        if self._state == CircuitState.HALF_OPEN:
            log.info("[%s] Circuit → CLOSED (phục hồi thành công)", self.model_id)
        self._state = CircuitState.CLOSED

    def _on_failure(self, exc: Exception) -> None:
        self._failure_count += 1
        self._last_failure_time = time.time()
        log.warning("[%s] Lỗi #%d: %s", self.model_id, self._failure_count, exc)
        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
            log.error(
                "[%s] Circuit → OPEN (tạm ngừng %.0fs)",
                self.model_id,
                self.recovery_timeout_s,
            )

    @property
    def state(self) -> CircuitState:
        return self._state

    @property
    def is_healthy(self) -> bool:
        return self._state == CircuitState.CLOSED

