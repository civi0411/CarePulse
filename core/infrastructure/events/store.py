"""
Append-Only Event Store Implementation with Postgres & In-Memory fallback.
"""
from typing import List, Optional
from datetime import datetime
from core.infrastructure.events.schema import DomainEvent
import logging

logger = logging.getLogger("EventStore")

class EventStore:
    def __init__(self, db_url: Optional[str] = None):
        self.db_url = db_url
        self._memory_store: List[DomainEvent] = []

    def append(self, event: DomainEvent) -> None:
        """Thêm một DomainEvent bất biến vào Event Store."""
        # Lưu vào in-memory store
        self._memory_store.append(event)
        logger.info(f"Event Appended: {event.event_type} on {event.aggregate_id} by {event.actor.role}")

    def get_by_aggregate(self, aggregate_id: str) -> List[DomainEvent]:
        """Lấy toàn bộ chuỗi sự kiện theo aggregate_id."""
        return [e for e in self._memory_store if e.aggregate_id == aggregate_id]

    def query(self, event_type: Optional[str] = None, since: Optional[datetime] = None) -> List[DomainEvent]:
        """Truy vấn các sự kiện theo bộ lọc."""
        results = self._memory_store
        if event_type:
            results = [e for e in results if e.event_type == event_type or event_type.endswith("*")]
        if since:
            results = [e for e in results if e.occurred_at >= since]
        return results

# Singleton instance
event_store = EventStore()

