"""
Event Bus for Realtime Synchronization (Redis Streams & PubSub).
"""
import json
import logging
from typing import Callable, Dict, List
from core.infrastructure.events.schema import DomainEvent

logger = logging.getLogger("EventBus")

class EventBus:
    def __init__(self, redis_url: str | None = None):
        self.redis_url = redis_url
        self._subscribers: Dict[str, List[Callable[[DomainEvent], None]]] = {}

    def subscribe(self, event_type: str, handler: Callable[[DomainEvent], None]):
        """Đăng ký handler lắng nghe sự kiện."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)

    def publish(self, event: DomainEvent):
        """Phát sự kiện tới các subscriber."""
        logger.info(f"Publishing event: {event.event_type} ({event.event_id})")
        # Gọi in-memory handlers
        handlers = self._subscribers.get(event.event_type, [])
        wildcard_handlers = self._subscribers.get("*", [])
        for h in handlers + wildcard_handlers:
            try:
                h(event)
            except Exception as e:
                logger.error(f"Error in event handler for {event.event_type}: {e}")

# Singleton instance
event_bus = EventBus()

