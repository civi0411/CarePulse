"""Workflow and Orchestration Router."""
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.presentation.api_v1.auth import current_principal
from core.agents.context import ClinicalContext
from core.agents.orchestrator import orchestrator
from core.agents.registry import agent_registry
from core.domain.gates import GATE_MAPPING, GATE_ORDER
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1", tags=["6. Ca bệnh EMR & Cổng Kiểm soát Con người"])


class ApproveGateRequest(BaseModel):
    actor_role: str | None = None  # Deprecated: chỉ lấy từ token đã ký (current_principal)
    actor_id: str | None = None
    payload: dict[str, Any] | None = None
    override_reason: str | None = None


class WorkflowStepRequest(BaseModel):
    stage: str  # "intake", "diagnosis", "treatment", "monitoring", "discharge"
    context: ClinicalContext


class EditOrderRequest(BaseModel):
    care_plan: dict[str, Any]
    editor_role: str
    editor_id: str


@router.get("/gates")
def get_gates():
    return {
        "mapping": GATE_MAPPING,
        "order": GATE_ORDER,
        "current_states": {k: v.model_dump() for k, v in orchestrator.gate_states.items()}
    }


@router.post("/gates/{gate_id}/approve")
def approve_gate(gate_id: str, req: ApproveGateRequest, who: Principal = Depends(current_principal)):
    """Phê duyệt một Human Gate (GATE_3, GATE_4, GATE_6, GATE_5) — danh tính bắt buộc từ HMAC token."""
    try:
        updated_gate = orchestrator.approve_gate(
            gate_id=gate_id,
            actor_role=who.role,
            actor_id=who.user_id,
            payload=req.payload,
            override_reason=req.override_reason
        )
        return {"status": "success", "gate": updated_gate.model_dump()}
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke)) from ke
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe)) from pe
    except ValueError as ve:
        raise HTTPException(status_code=409, detail=str(ve)) from ve
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/agents")
def list_agents():
    """Liệt kê toàn bộ các Clinical Agent đã đăng ký trong Registry."""
    return {"agents": agent_registry.list_all()}


@router.post("/agents/{agent_id}/run")
def run_agent(agent_id: str, context: ClinicalContext):
    """Kích hoạt một Clinical Agent độc lập theo OOP Template Method."""
    try:
        result = orchestrator.run_agent(agent_id, context)
        return result.model_dump()
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke)) from ke
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/workflow/step")
def step_workflow(req: WorkflowStepRequest):
    """Tiến trình luồng lâm sàng theo từng Giai đoạn (Stage 1 -> 5)."""
    try:
        step_result = orchestrator.step_stage(req.stage, req.context)
        return step_result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve)) from ve
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/orders/edit")
def edit_orders(req: EditOrderRequest):
    """Bác sĩ sửa đổi y lệnh -> Kích hoạt Reset Policy thu hồi xác nhận của Dược & Điều dưỡng."""
    try:
        revised = orchestrator.edit_order_and_reset(
            care_plan=req.care_plan,
            editor_role=req.editor_role,
            editor_id=req.editor_id
        )
        return {"status": "revised", "care_plan": revised}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

