"""Router trợ lý điều dưỡng & tra cứu tài liệu CP03."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import optional_principal
from core.agents.clinical_facades import OrderError, nurse_assistant_facade
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/nurse", tags=["4. Trợ lý AI Đa vai trò (Làn 2)"])
assistant = nurse_assistant_facade.assistant


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    threadId: str | None = None
    caseId: str | None = Field(default=None, max_length=32)
    task: str | None = Field(default=None, max_length=64)


class FeedbackRequest(BaseModel):
    messageId: str = Field(min_length=1, max_length=64)
    rating: Literal["up", "down"]
    reason: Literal["wrong_source", "missing", "outdated", "wrong_content", "unclear"] | None = None


@router.post("/chat")
def chat(req: ChatRequest, who: Principal | None = Depends(optional_principal)):
    """Luồng sự kiện AG-UI qua SSE."""
    try:
        tools = nurse_assistant_facade.build_case_tools(req.caseId)
    except OrderError as e:
        raise HTTPException(e.status, str(e)) from e

    return StreamingResponse(
        nurse_assistant_facade.stream_chat(req.message, req.threadId, tools, req.task, who),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/documents/{code}")
def document(code: str):
    doc = nurse_assistant_facade.get_document(code)
    if doc is None:
        raise HTTPException(404, "Không có tài liệu đang hiệu lực với mã này")
    return doc


@router.get("/library")
def library():
    return nurse_assistant_facade.list_library()


@router.post("/feedback")
def feedback(req: FeedbackRequest):
    nurse_assistant_facade.audit(
        "nurse_assistant.feedback_given",
        f"message-{req.messageId}",
        {"rating": req.rating, "reason": req.reason},
    )
    return {"ok": True}


@router.get("/status")
def status():
    return nurse_assistant_facade.get_status()
