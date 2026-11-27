"""
Pharmacist Chat Presentation Router.
Provides HTTP API endpoints for clinical pharmacist chat & drug order reviews.
"""
from __future__ import annotations

import logging

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import current_principal
from core.agents.clinical_facades import OrderError, pharmacist_facade
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/pharmacist/chat", tags=["4. Trợ lý AI Đa vai trò (Làn 2)"])
exceptions_router = APIRouter(prefix="/api/v1/pharmacist", tags=["2. An toàn Thuốc & Hậu kiểm Dược"])
log = logging.getLogger("pharmacist.chat")


class ExceptionReviewIn(BaseModel):
    action: Literal["confirm_safe", "recommend_adjustment"] = "confirm_safe"
    note: str = Field(default="", max_length=500)
    recommended_dose: str = Field(default="", max_length=200)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    order: str = Field(default="", max_length=8000, description="Y lệnh dán vào (không bắt buộc)")


@router.get("/status")
def status() -> dict:
    """Kiểm tra trạng thái LLM và kho tri thức dược."""
    return pharmacist_facade.status()


@router.post("/ask")
async def ask(body: AskIn) -> dict:
    question = pharmacist_facade.redact_text(body.question)
    order = pharmacist_facade.redact_text(body.order)
    try:
        await run_in_threadpool(pharmacist_facade.ensure_engine)
    except Exception as e:
        raise HTTPException(status_code=503, detail=pharmacist_facade.degraded_payload(e)) from None
    try:
        return await run_in_threadpool(pharmacist_facade.ask, question, order)
    except Exception as e:
        code = getattr(getattr(e, "response", None), "status_code", None)
        log.error("pharmacist chat ask failed: %s %s", e.__class__.__name__, code or "")
        raise HTTPException(
            status_code=502,
            detail=f"Lỗi xử lý ({e.__class__.__name__}{f', HTTP {code}' if code else ''})."
        ) from None


@router.get("/docs/{name}")
def document(name: str) -> FileResponse:
    """PDF gốc lưu cục bộ (chỉ tệp trong config.LOCAL_PDFS), mở trực tiếp trong trình duyệt để link #page=N tới đúng trang."""
    path = pharmacist_facade.local_pdf(name)
    if path is None:
        raise HTTPException(status_code=404, detail="Không có tài liệu này.")
    return FileResponse(path, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{name}"'})


@exceptions_router.get("/exceptions")
def list_exceptions(status: Optional[Literal["PENDING_REVIEW", "REVIEWED"]] = None) -> dict:
    """Trả danh sách hàng đợi ngoại lệ bất đồng bộ cho Dược sĩ lâm sàng (STAT, Override, QĐ 5631)."""
    return pharmacist_facade.list_exceptions(status=status)


@exceptions_router.post("/exceptions/{ticket_id}/review")
def review_exception(
    ticket_id: str,
    body: ExceptionReviewIn,
    who: Principal = Depends(current_principal),
) -> dict:
    """Dược sĩ xác nhận đã hậu kiểm hoặc gửi khuyến nghị chỉnh liều 1 chạm về hàng đợi Bác sĩ."""
    if who.role not in ("doctor_drug", "supervisor", "admin"):
        raise HTTPException(status_code=403, detail="Chỉ Dược sĩ lâm sàng hoặc Quản trị viên mới được duyệt phiếu ngoại lệ.")
    try:
        reviewed = pharmacist_facade.review_exception(
            ticket_id=ticket_id,
            who=who,
            action=body.action,
            note=body.note,
            recommended_dose=body.recommended_dose,
        )
        return {"ok": True, "ticket": reviewed}
    except OrderError as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from e
