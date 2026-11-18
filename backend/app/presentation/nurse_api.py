"""
Nurse Assistant Presentation Router Facade.
Re-exports router, endpoints and models from `backend.app.presentation.api_v1.routers.nurse_router`.
"""
from backend.app.presentation.api_v1.routers.nurse_router import (
    ACTOR,
    ChatRequest,
    FeedbackRequest,
    assistant,
    chat,
    document,
    feedback,
    library,
    router,
    status,
)

__all__ = [
    "router",
    "assistant",
    "ACTOR",
    "ChatRequest",
    "FeedbackRequest",
    "chat",
    "feedback",
    "document",
    "library",
    "status",
]
