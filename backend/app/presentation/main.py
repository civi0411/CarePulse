"""
CarePulse FastAPI Main Application.
Cung cấp API phục vụ Doctor Workstation, Pharmacist Console, Nurse Station.
Tích hợp OOP Clinical Agent System, Safety Guardrails, Event Store & Human Gates.
"""
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from core.agents.context import ClinicalContext
from core.agents.orchestrator import orchestrator
from core.agents.registry import agent_registry
from core.contracts import GATE_MAPPING, GATE_ORDER
from core.events.store import event_store
from core.safety.deterministic_grid import safety_grid

app = FastAPI(
    title="CarePulse Clinical AI Co-Pilot & Workflow API",
    version="1.0.0",
    description="Backend API phục vụ Doctor Workstation và Nurse Station (Tích hợp AI Safety Shield & Human Gates)"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from backend.app.presentation.nurse_api import router as nurse_router
from backend.app.presentation.ward_api import router as ward_router

app.include_router(nurse_router)
app.include_router(ward_router)

@app.get("/health")
def health():
    return {"status": "ok", "app": "CarePulse", "version": "1.0.0"}

# ==========================================
# 1. SAFETY SHIELD & HUMAN GATES ENDPOINTS
# ==========================================

class SafetyCheckRequest(BaseModel):
    proposed_drug: str
    active_meds: list[str]
    egfr: float | None = None
    allergies: list[str] = []

@app.post("/api/v1/safety/check")
def check_safety(req: SafetyCheckRequest):
    """Phanh An toàn Dược (Real-Time Safety Shield) dành cho Bác sĩ."""
    drug_check = safety_grid.check_drug_safety(
        proposed_drug=req.proposed_drug,
        active_meds=req.active_meds,
        egfr=req.egfr
    )
    allergy_check = safety_grid.check_allergy(
        drug=req.proposed_drug,
        allergies=req.allergies
    )
    return {
        "drug_safety": drug_check,
        "allergy_safety": allergy_check,
        "is_safe_to_prescribe": drug_check["safe"] and allergy_check["safe"]
    }

@app.get("/api/v1/gates")
def get_gates():
    return {
        "mapping": GATE_MAPPING,
        "order": GATE_ORDER,
        "current_states": {k: v.model_dump() for k, v in orchestrator.gate_states.items()}
    }

class ApproveGateRequest(BaseModel):
    actor_role: str
    actor_id: str
    payload: dict[str, Any] | None = None
    override_reason: str | None = None

@app.post("/api/v1/gates/{gate_id}/approve")
def approve_gate(gate_id: str, req: ApproveGateRequest):
    """Phê duyệt một Human Gate (GATE_3, GATE_4, GATE_6, GATE_5)."""
    try:
        updated_gate = orchestrator.approve_gate(
            gate_id=gate_id,
            actor_role=req.actor_role,
            actor_id=req.actor_id,
            payload=req.payload,
            override_reason=req.override_reason
        )
        return {"status": "success", "gate": updated_gate.model_dump()}
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke)) from ke
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

# ==========================================
# 2. AGENT SYSTEM & ORCHESTRATION ENDPOINTS
# ==========================================

@app.get("/api/v1/agents")
def list_agents():
    """Liệt kê toàn bộ các Clinical Agent đã đăng ký trong Registry."""
    return {"agents": agent_registry.list_all()}

@app.post("/api/v1/agents/{agent_id}/run")
def run_agent(agent_id: str, context: ClinicalContext):
    """Kích hoạt một Clinical Agent độc lập theo OOP Template Method."""
    try:
        result = orchestrator.run_agent(agent_id, context)
        return result.model_dump()
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke)) from ke
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

class WorkflowStepRequest(BaseModel):
    stage: str # "intake", "diagnosis", "treatment", "monitoring", "discharge"
    context: ClinicalContext

@app.post("/api/v1/workflow/step")
def step_workflow(req: WorkflowStepRequest):
    """Tiến trình luồng lâm sàng theo từng Giai đoạn (Stage 1 -> 5)."""
    try:
        step_result = orchestrator.step_stage(req.stage, req.context)
        return step_result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve)) from ve
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

class EditOrderRequest(BaseModel):
    care_plan: dict[str, Any]
    editor_role: str
    editor_id: str

@app.post("/api/v1/orders/edit")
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

# ==========================================
# 3. EVENT STORE & AUDIT LOGS ENDPOINTS
# ==========================================

@app.get("/api/v1/events")
def get_events(aggregate_id: str | None = None, event_type: str | None = None):
    """Truy vấn Append-Only Event Store phục vụ kiểm thảo tử vong & thanh tra y tế."""
    if aggregate_id:
        events = event_store.get_by_aggregate(aggregate_id)
    else:
        events = event_store.query(event_type=event_type)
    return {"total": len(events), "events": [e.model_dump() for e in events]}
