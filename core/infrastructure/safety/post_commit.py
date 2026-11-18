"""
Safety Layer 3: Post-Commit Auditing & Monitoring (Sau khi ghi nhận vào FHIR / State).
"""
import logging
from core.infrastructure.events.schema import DomainEvent
from core.infrastructure.events.store import event_store

logger = logging.getLogger("SafetyPostCommit")

def audit_and_monitor(event: DomainEvent):
    """Ghi nhận sự kiện vào Append-Only Store và kiểm tra bất thường."""
    # 1. Ghi nhận vào Event Store bất biến
    event_store.append(event)
    
    # 2. Phát hiện bất thường (ví dụ: từ chối duyệt gate nhiều lần)
    if event.event_type.endswith(".rejected"):
        logger.warning(f"Anomalous action detected: {event.event_type} on aggregate {event.aggregate_id}")

