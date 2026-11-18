"""
CarePulse FastAPI Main Application.
Bootstraps FastAPI, CORS middleware, and mounts modular presentation routers.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.presentation.api_v1.routers import register_routers
from backend.app.presentation.api_v1.routers.kg_router import PatientSubgraphRequest
from backend.app.presentation.api_v1.routers.nlp_router import NLPExtractRequest
from backend.app.presentation.api_v1.routers.safety_router import SafetyCheckRequest
from backend.app.presentation.api_v1.routers.workflow_router import (
    ApproveGateRequest,
    EditOrderRequest,
    WorkflowStepRequest,
)

app = FastAPI(
    title="CarePulse Clinical AI Co-Pilot & Workflow API",
    version="1.0.0",
    description="Backend API phục vụ Doctor Workstation, Pharmacist Console và Nurse Station (Tích hợp AI Safety Shield & Human Gates)"
)

# Cấu hình CORS an toàn theo tiêu chuẩn W3C
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký tập trung toàn bộ router miền API v1
register_routers(app)

from backend.app.presentation.ward_api import router as ward_router

app.include_router(ward_router)

@app.get("/health")
def health():
    return {"status": "ok", "app": "CarePulse", "version": "1.0.0"}


__all__ = [
    "app",
    "SafetyCheckRequest",
    "ApproveGateRequest",
    "WorkflowStepRequest",
    "EditOrderRequest",
    "PatientSubgraphRequest",
    "NLPExtractRequest",
]
