"""
Concurrency Control & Serial Execution Layer per Encounter.

Đảm bảo an toàn luồng và cô lập giao dịch đồng thời cho từng ca bệnh (Per-Encounter Locking):
- Ngăn ngừa Race Condition giữa các sự kiện bất đồng bộ:
  + Bác sĩ ký duyệt y lệnh (GATE_4)
  + Điều dưỡng cập nhật thực hiện thuốc (MAR Update)
  + LIS/RIS trả về kết quả cận lâm sàng tự động (CLS Event)
- Quản lý Lock theo `encounter_id` với cơ chế tự động giải phóng khi không còn tác vụ chờ.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging
from typing import Any, Awaitable, Callable, Dict, Optional, TypeVar

logger = logging.getLogger("EncounterSerialExecutor")

T = TypeVar("T")


class EncounterSerialExecutor:
    """Quản lý khóa đồng thời theo từng ca bệnh (Encounter-level Serial Executor)."""

    def __init__(self):
        self._locks: Dict[str, asyncio.Lock] = {}
        self._ref_counts: Dict[str, int] = {}
        self._global_meta_lock = asyncio.Lock()

    async def _acquire_encounter_lock(self, encounter_id: str) -> asyncio.Lock:
        """Lấy hoặc khởi tạo Lock cho encounter_id và tăng bộ đếm tham chiếu an toàn."""
        async with self._global_meta_lock:
            if encounter_id not in self._locks:
                self._locks[encounter_id] = asyncio.Lock()
                self._ref_counts[encounter_id] = 0
            self._ref_counts[encounter_id] += 1
            return self._locks[encounter_id]

    async def _release_encounter_lock(self, encounter_id: str):
        """Giảm bộ đếm tham chiếu và dọn dẹp Lock khi không còn tác vụ chờ."""
        async with self._global_meta_lock:
            if encounter_id in self._ref_counts:
                self._ref_counts[encounter_id] -= 1
                if self._ref_counts[encounter_id] <= 0:
                    self._ref_counts.pop(encounter_id, None)
                    self._locks.pop(encounter_id, None)

    @asynccontextmanager
    async def lock(self, encounter_id: str):
        """Async context manager khóa tuần tự theo encounter_id."""
        clean_id = (encounter_id or "default").strip()
        lock = await self._acquire_encounter_lock(clean_id)
        await lock.acquire()
        try:
            yield
        finally:
            lock.release()
            await self._release_encounter_lock(clean_id)

    async def run_serial(
        self,
        encounter_id: str,
        coro_fn: Callable[..., Awaitable[T]],
        *args: Any,
        **kwargs: Any
    ) -> T:
        """Thực thi một Coroutine function trong phạm vi khóa tuần tự của ca bệnh."""
        async with self.lock(encounter_id):
            return await coro_fn(*args, **kwargs)

    @property
    def active_locks_count(self) -> int:
        """Số lượng ca bệnh đang có tác vụ xử lý hoặc chờ khóa."""
        return len(self._locks)


# Global singleton instance
encounter_executor = EncounterSerialExecutor()

