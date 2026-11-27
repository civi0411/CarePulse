"""Multi-worker-safe Idempotency Store backed by ThinAIStore (SQLite WAL)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from core.infrastructure.repositories.thin_ai_store import ThinAIStore

_DEFAULT_DB = Path(__file__).resolve().parents[3] / "data" / "ai_state" / "thin_ai_state.db"


class IdempotencyStore:
    """Lưu trữ Idempotency-Key bền vững trong bảng `idempotency_keys` của ThinAIStore."""

    def __init__(self, db_path: Optional[str | Path] = None, ttl_seconds: float = 300.0) -> None:
        self.ttl_seconds = ttl_seconds
        if db_path is not None:
            target = str(db_path)
        elif _DEFAULT_DB.parent.exists() and not os.getenv("PYTEST_CURRENT_TEST"):
            target = str(_DEFAULT_DB)
        else:
            target = ":memory:"

        self._store = ThinAIStore(db_path=target)

    def get(self, key: Optional[str]) -> Optional[Any]:
        return self._store.get_idempotency(key)

    def set(self, key: Optional[str], data: Any) -> None:
        self._store.set_idempotency(key, data, ttl_seconds=self.ttl_seconds)
