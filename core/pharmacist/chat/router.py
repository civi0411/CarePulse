"""Endpoint chatbox trợ lý dược sĩ: soát y lệnh, tra cứu thuốc có nguồn. THUỘC: module dược sĩ (core/pharmacist).

Gắn vào backend tại /api/v1/pharmacist (backend/app/presentation/main.py):
  GET  /api/v1/pharmacist/chat/status   kho tri thức và LLM có sẵn sàng không
  POST /api/v1/pharmacist/chat/ask      {question, order} -> câu trả lời kèm nguồn, tra bảng an toàn thuốc

Bảo mật (AGENTS.md, Bất biến 4; docs/PRIVACY.md):
- Câu hỏi và y lệnh qua pii_redactor của CarePulse ngay khi vào; trước khi gửi LLM còn qua privacy/redact
  (che tên sau danh xưng, mã visit, ngày, gộp tuổi và cân nặng thành khoảng).
- Không lưu câu hỏi, y lệnh, câu trả lời. Nội dung chỉ đi trong thân POST, URL không chứa định danh.
- Nhật ký chỉ ghi loại lỗi, không ghi nội dung.
Safe Mode (Bất biến 7): thiếu thư viện nhóm [pharmacist], thiếu dữ liệu hay Qdrant thì trả "degraded" (503),
không làm sập backend. Thư viện nặng chỉ nạp khi có request.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from core.governance.pii_redactor import pii_redactor

router = APIRouter(prefix="/chat", tags=["pharmacist-chat"])
log = logging.getLogger("pharmacist.chat")


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    order: str = Field(default="", max_length=8000, description="Y lệnh dán vào (không bắt buộc)")


def _degraded(e: Exception) -> dict:
    log.error("pharmacist chat degraded: %s", e.__class__.__name__)
    return {"status": "degraded", "reason": e.__class__.__name__,
            "detail": "Kho tri thức dược chưa sẵn sàng (thiếu thư viện, dữ liệu hoặc Qdrant). "
                      "Dược sĩ tự thẩm định theo tài liệu gốc."}


def _engine():
    from ..rag.engine import get_engine  # import muộn: qdrant-client, model BGE-M3
    return get_engine()


@router.get("/status")
def status() -> dict:
    """Không trả khoá hay nội dung cấu hình nhạy cảm."""
    try:
        from ..llm import client as llm
        eng = _engine()
        chunks = eng.client.count(eng.collection).count
    except Exception as e:  # thiếu thư viện, Qdrant không chạy, collection chưa tạo
        return {**_degraded(e), "llm": False, "chunks": 0}
    cfg = llm.config()
    ready = bool(cfg.api_key)
    return {"status": "ok", "llm": ready, "llm_provider": cfg.provider if ready else None,
            "llm_model": cfg.model if ready else None, "collection": eng.collection, "chunks": chunks}


@router.post("/ask")
async def ask(body: AskIn) -> dict:
    question = pii_redactor.redact_text(body.question)
    order = pii_redactor.redact_text(body.order)
    try:
        from . import assistant
        await run_in_threadpool(_engine)
    except Exception as e:
        raise HTTPException(status_code=503, detail=_degraded(e)) from None
    try:
        return await run_in_threadpool(assistant.ask, question, order)
    except Exception as e:  # không ghi nội dung câu hỏi vào log
        code = getattr(getattr(e, "response", None), "status_code", None)   # lỗi HTTP từ API LLM
        log.error("pharmacist chat ask failed: %s %s", e.__class__.__name__, code or "")
        raise HTTPException(status_code=502,
                            detail=f"Lỗi xử lý ({e.__class__.__name__}{f', HTTP {code}' if code else ''}).") from None
