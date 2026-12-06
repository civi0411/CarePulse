"""
Unified Chat API Router (/api/v1/chat).
Tập trung hóa các yêu cầu chat từ Workstation đa vai trò (Nurse, Doctor, Pharmacist)
thành một endpoint duy nhất, phân luồng thông minh dựa trên `role`.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import optional_principal
from backend.app.presentation.api_v1.routers.nurse_router import (
    ChatRequest as NurseChatRequest,
    chat as nurse_chat_handler,
)
from core.agents.chat_orchestrator import unified_chat_orchestrator
from core.domain.ports import ClinicalRole, Principal

router = APIRouter(prefix="/api/v1", tags=["4. Trợ lý AI Đa vai trò (Làn 2)"])
global_task_router = unified_chat_orchestrator.task_router


class UnifiedChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000, description="Nội dung câu hỏi hoặc yêu cầu lâm sàng")
    role: Literal["nurse", "doctor", "pharmacist", "doctor_order", "doctor_drug", "supervisor"] = Field(
        default="supervisor", description="Vai trò người dùng"
    )
    threadId: Optional[str] = Field(default=None, max_length=64)
    order: Optional[str] = Field(default="", max_length=8000, description="Y lệnh đính kèm nếu có")
    encounter_id: Optional[str] = Field(default=None)
    patient_id: Optional[str] = Field(default=None)
    case_id: Optional[str] = Field(default=None, max_length=64, description="Bí danh của encounter_id / case_id")
    task: Optional[str] = Field(default=None, max_length=64, description="Mã chức năng người dùng chọn khi làm rõ")
    include_rag: bool = Field(default=False, description="Bao gồm kết quả RAG Dược chi tiết khi hỏi kiến thức chung")
    stream: bool = Field(default=True, description="Trả về luồng SSE hay JSON một lần")


@router.post("/chat")
def unified_chat(req: UnifiedChatRequest, who: Principal | None = Depends(optional_principal)):
    """
    Endpoint chatbox hợp nhất cho toàn bệnh viện (Bác sĩ, Dược sĩ, Điều dưỡng).
    Ủy quyền toàn bộ logic lâm sàng sang UnifiedChatOrchestrator / nurse_chat_handler.
    """
    if req.role == "supervisor":
        lower_msg = req.message.lower()
        dx_kw = ("chẩn đoán", "phân biệt", "ddx", "curb", "qsofa", "news2", "phân tầng", "nhập viện", "xuất viện")
        pharm_kw = ("tương tác", "ddi", "egfr", "clcr", "chỉnh liều", "bhyt", "5948", "dị ứng chéo", "y-site", "y site", "tương kỵ")
        nurse_kw = ("quy trình", "sop", "nanda", "chăm sóc", "mẫu 37", "37/bv2", "38/bv2", "mẫu 09", "cách ly", "rửa tay", "vệ sinh tay", "foley", "mar ")
        if any(k in lower_msg for k in nurse_kw) and not any(k in lower_msg for k in (*pharm_kw, *dx_kw)):
            canonical = "nurse"
        elif any(k in lower_msg for k in pharm_kw) and not any(k in lower_msg for k in dx_kw):
            canonical = "pharmacist"
        else:
            canonical = "doctor"
    else:
        parsed = ClinicalRole.parse(req.role)
        canonical = "nurse" if parsed == ClinicalRole.NURSE else ("pharmacist" if parsed == ClinicalRole.PHARMACIST else "doctor")

    blocked = unified_chat_orchestrator.check_prompt_safety(req.message, canonical)
    if blocked:
        status_code, payload = blocked
        return JSONResponse(status_code=status_code, content=payload)

    if canonical == "nurse":
        nurse_req = NurseChatRequest(
            message=req.message,
            threadId=req.threadId,
            caseId=req.case_id or req.encounter_id,
            task=req.task,
        )
        return nurse_chat_handler(nurse_req, who=who)

    try:
        status_code, payload = unified_chat_orchestrator.handle_clinical_turn(
            message=req.message,
            role=canonical,
            order=req.order or "",
            encounter_id=req.encounter_id,
            patient_id=req.patient_id,
            case_id=req.case_id,
            task=req.task,
            include_rag=req.include_rag,
        )
        return JSONResponse(status_code=status_code, content=payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
