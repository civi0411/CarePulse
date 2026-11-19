"""Presentation API v1 routers package."""
from fastapi import FastAPI

from backend.app.presentation.api_v1.chat_api import router as chat_router
from backend.app.presentation.api_v1.routers.care_plans_router import router as care_plans_router
from backend.app.presentation.api_v1.routers.encounters_router import router as encounters_router
from backend.app.presentation.api_v1.routers.events_router import router as events_router
from backend.app.presentation.api_v1.routers.kg_router import router as kg_router
from backend.app.presentation.api_v1.routers.nlp_router import router as nlp_router
from backend.app.presentation.api_v1.routers.nurse_router import router as nurse_router
from backend.app.presentation.api_v1.routers.pharmacist_router import router as pharmacist_router
from backend.app.presentation.api_v1.routers.safety_router import router as safety_router
from backend.app.presentation.api_v1.routers.ward_router import router as ward_router
from backend.app.presentation.api_v1.routers.workflow_router import router as workflow_router


def register_routers(app: FastAPI) -> None:
    """Register all API v1 domain routers to the FastAPI application."""
    app.include_router(chat_router)
    app.include_router(safety_router)
    app.include_router(workflow_router)
    app.include_router(encounters_router)
    app.include_router(care_plans_router)
    app.include_router(kg_router)
    app.include_router(events_router)
    app.include_router(nlp_router)
    app.include_router(nurse_router)
    app.include_router(pharmacist_router)
    app.include_router(ward_router)


__all__ = [
    "register_routers",
    "chat_router",
    "safety_router",
    "workflow_router",
    "encounters_router",
    "care_plans_router",
    "kg_router",
    "events_router",
    "nlp_router",
    "nurse_router",
    "pharmacist_router",
    "ward_router",
]
