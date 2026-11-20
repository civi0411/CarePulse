"""
Pharmacist Chat Presentation Router.
Provides HTTP API endpoints for clinical pharmacist chat & drug order reviews.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.infrastructure.governance.pii_redactor import pii_redactor

router = APIRouter(prefix="/api/v1/pharmacist/chat", tags=["pharmacist-chat"])
log = logging.getLogger("pharmacist.chat")


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    order: str = Field(default="", max_length=8000, description="Y lệnh dán vào (không bắt buộc)")


def _degraded(e: Exception) -> dict:
    log.error("pharmacist chat degraded: %s", e.__class__.__name__)
    return {
        "status": "degraded",
        "reason": e.__class__.__name__,
        "detail": "Kho tri thức dược chưa sẵn sàng (thiếu thư viện, dữ liệu hoặc Qdrant). "
                  "Dược sĩ tự thẩm định theo tài liệu gốc."
    }


def _engine():
    from core.clinical_domains.pharmacy.rag.engine import get_engine
    return get_engine()


@router.get("/status")
def status() -> dict:
    """Kiểm tra trạng thái LLM và kho tri thức dược."""
    try:
        from core.infrastructure.llm import client as llm
        eng = _engine()
        chunks = eng.client.count(eng.collection).count
    except Exception as e:
        return {**_degraded(e), "llm": False, "chunks": 0}
    cfg = llm.config() if llm.ready() else None
    return {
        "status": "ok",
        "llm": cfg is not None,
        "llm_provider": cfg.provider if cfg else None,
        "llm_model": cfg.model if cfg else None,
        "collection": eng.collection,
        "chunks": chunks,
    }


@router.post("/ask")
async def ask(body: AskIn) -> dict:
    question = pii_redactor.redact_text(body.question)
    order = pii_redactor.redact_text(body.order)
    try:
        from core.clinical_domains.pharmacy.chat import assistant
        await run_in_threadpool(_engine)
    except Exception as e:
        raise HTTPException(status_code=503, detail=_degraded(e)) from None
    try:
        return await run_in_threadpool(assistant.ask, question, order)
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
    from core.clinical_domains.pharmacy.rag import config
    path = config.local_pdf(name)
    if path is None:
        raise HTTPException(status_code=404, detail="Không có tài liệu này.")
    return FileResponse(path, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{name}"'})
