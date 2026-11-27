"""
CarePulse FastAPI Main Application.
Bootstraps FastAPI, CORS middleware, and mounts modular presentation routers.
"""
import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.presentation.api_v1.routers import OPENAPI_TAGS, register_routers
from backend.app.presentation.api_v1.routers.kg_router import PatientSubgraphRequest
from backend.app.presentation.api_v1.routers.nlp_router import NLPExtractRequest
from backend.app.presentation.api_v1.routers.safety_router import SafetyCheckRequest
from backend.app.presentation.api_v1.routers.workflow_router import (
    ApproveGateRequest,
    EditOrderRequest,
    WorkflowStepRequest,
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("CAREPULSE_SKIP_WARMUP", "0") != "1":
        from core.agents.clinical_facades import warmup_clinical_core
        threading.Thread(target=warmup_clinical_core, name="carepulse-warmup", daemon=True).start()
    yield


app = FastAPI(
    title="CarePulse Clinical System of Intelligence API",
    version="1.0.0",
    description=(
        "Sidecar Overlay đứng trên HIS/LIS/RIS/MAR theo 6 Mặt phẳng Chuẩn Sản phẩm v1.0:\n"
        "- **Làn 1 Tiền định (< 200ms):** Ward 5 Block CLS, Phanh an toàn thuốc 6 lớp, MAR 24h, Hàng đợi Ngoại lệ Dược sĩ, Cấp cứu STAT & Biểu mẫu TT 32/2023.\n"
        "- **Làn 2 Giải trình Có kiểm soát:** Zero-PHI Airlock + Patient-Conditioned GraphRAG (KG + Qdrant Hybrid) + Verifier V0–V6.\n"
        "- **Hỗ trợ ca đặc biệt:** Thai kỳ/Cho con bú (LactMed, khóa CKD-EPI), Cao tuổi đa bệnh nền (Triple Whammy, Pregabalin 4 bậc), Suy thận/Suy gan, KDIGO AKI & IV-to-PO."
    ),
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

# Cấu hình CORS an toàn: không dùng wildcard '*' cùng allow_credentials=True
_cors_raw = os.getenv("CAREPULSE_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Đăng ký tập trung toàn bộ router miền API v1
register_routers(app)


@app.get("/health", tags=["7. Kiểm toán, Kiến trúc & Hỗ trợ Đặc biệt"])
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
