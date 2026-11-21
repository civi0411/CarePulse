"""
Unified Chat API Router (/api/v1/chat).
Tập trung hóa các yêu cầu chat từ Workstation đa vai trò (Nurse, Doctor, Pharmacist)
thành một endpoint duy nhất, phân luồng thông minh dựa trên `role`.
Duy trì tương thích ngược 100% với các route cũ qua router aliases.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from backend.app.presentation.nurse_api import ChatRequest as NurseChatRequest
from backend.app.presentation.nurse_api import assistant as nurse_assistant
from backend.app.presentation.nurse_api import chat as nurse_chat_handler
from core.agents.blackboard import EncounterBlackboard
from core.agents.pipeline import default_pipeline
from core.agents.wrappers import NurseAssistantAgent, PharmacistConsultantAgent
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.clinical_domains.pharmacy.safety_grid import safety_grid

logger = logging.getLogger("UnifiedChatAPI")

router = APIRouter(prefix="/api/v1", tags=["unified-chat"])


class UnifiedChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000, description="Nội dung câu hỏi hoặc yêu cầu lâm sàng")
    role: Literal["nurse", "doctor", "pharmacist"] = Field(default="nurse", description="Vai trò người dùng")
    threadId: Optional[str] = Field(default=None, max_length=64)
    order: Optional[str] = Field(default="", max_length=8000, description="Y lệnh đính kèm nếu có")
    encounter_id: Optional[str] = Field(default="enc-V2611-0042-01")
    patient_id: Optional[str] = Field(default="V2611-0042")
    stream: bool = Field(default=True, description="Trả về luồng SSE hay JSON một lần")


@router.post("/chat")
def unified_chat(req: UnifiedChatRequest):
    """
    Endpoint chatbox hợp nhất cho toàn bệnh viện (Bác sĩ, Dược sĩ, Điều dưỡng).
    Tự động áp dụng Airlock khử PII (Bất biến số 4) và kiểm toán (Bất biến số 5).
    """
    if req.role == "nurse":
        # Điều dưỡng: Ủy quyền trực tiếp cho nurse SSE stream
        nurse_req = NurseChatRequest(message=req.message, threadId=req.threadId)
        return nurse_chat_handler(nurse_req, who=None)  # vai trong body chưa ký: không cấp quyền đọc kho tri thức (RBAC)

    elif req.role == "pharmacist":
        # Dược sĩ: Tra cứu tương tác thuốc và an toàn dược lâm sàng
        clean_text = pii_redactor.redact_clinical_text(req.message).text
        bb = EncounterBlackboard(
            encounter_id=req.encounter_id or "enc-default",
            patient_id=req.patient_id or "patient-default",
            chief_complaint=clean_text,
            proposed_orders=[{"thuoc": clean_text}] if not req.order else [{"thuoc": req.order}]
        )
        agent = PharmacistConsultantAgent()
        result = default_pipeline.execute_agent(agent, bb)

        return JSONResponse({
            "status": result.status,
            "role": "pharmacist",
            "agent_id": result.agent_id,
            "data": result.data,
            "warnings": result.warnings,
            "hard_blocks": result.hard_blocks,
            "provenance": result.provenance
        })

    elif req.role == "doctor":
        # Bác sĩ: Tra cứu hoặc tham vấn chẩn đoán
        from core.agents.implementations import DiagnosticAgent
        clean_text = pii_redactor.redact_clinical_text(req.message).text
        bb = EncounterBlackboard(
            encounter_id=req.encounter_id or "enc-default",
            patient_id=req.patient_id or "patient-default",
            chief_complaint=clean_text
        )
        agent = DiagnosticAgent()
        result = default_pipeline.execute_agent(agent, bb)

        return JSONResponse({
            "status": result.status,
            "role": "doctor",
            "agent_id": result.agent_id,
            "data": result.data,
            "warnings": result.warnings,
            "hard_blocks": result.hard_blocks,
            "provenance": result.provenance
        })

    raise HTTPException(status_code=400, detail=f"Vai trò '{req.role}' không được hỗ trợ.")

