"""Events and Audit Log Router."""
from fastapi import APIRouter

from core.infrastructure.events.store import event_store

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("")
def get_events(aggregate_id: str | None = None, event_type: str | None = None):
    """Truy vấn Append-Only Event Store phục vụ kiểm thảo tử vong & thanh tra y tế."""
    if aggregate_id:
        events = event_store.get_by_aggregate(aggregate_id)
    else:
        events = event_store.query(event_type=event_type)
    return {"total": len(events), "events": [e.model_dump() for e in events]}

