"""Encounters Router."""
from fastapi import APIRouter, HTTPException

from backend.app.presentation.api_v1.routers.workflow_router import ApproveGateRequest
from core.agents.orchestrator import orchestrator
from core.infrastructure.repositories.in_memory_encounter_repo import encounter_repository

router = APIRouter(prefix="/api/v1/encounters", tags=["encounters"])


@router.get("")
def list_encounters(limit: int = 50, patient_id: str | None = None):
    """Liệt kê danh sách các đợt khám/điều trị (hỗ trợ mô phỏng EMR cho pitching và lọc theo bệnh nhân)."""
    if patient_id:
        encs = encounter_repository.get_by_patient_id(patient_id)
    else:
        encs = encounter_repository.list_encounters(limit=limit)
    return {
        "total": len(encs),
        "encounters": [e.model_dump() for e in encs]
    }


@router.get("/patient/{patient_id}")
def get_patient_encounters(patient_id: str):
    """Truy xuất toàn bộ lịch sử các đợt khám của bệnh nhân (Longitudinal Tracking)."""
    encs = encounter_repository.get_by_patient_id(patient_id)
    return {
        "patient_id": patient_id,
        "total": len(encs),
        "encounters": [e.model_dump() for e in encs]
    }


@router.get("/{encounter_id}")
def get_encounter(encounter_id: str):
    """Truy xuất chi tiết hồ sơ bệnh án theo encounter_id."""
    enc = encounter_repository.get_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy hồ sơ đợt khám: {encounter_id}")
    return enc.model_dump()


@router.get("/{encounter_id}/gates")
def get_encounter_gates(encounter_id: str):
    """Lấy trạng thái 4 Human Gates của một Encounter cụ thể."""
    gates = orchestrator.get_gate_states(encounter_id)
    return {
        "encounter_id": encounter_id,
        "gates": {k: v.model_dump() for k, v in gates.items()}
    }


@router.post("/{encounter_id}/gates/{gate_id}/approve")
def approve_encounter_gate(encounter_id: str, gate_id: str, req: ApproveGateRequest):
    """Phê duyệt một Human Gate gắn liền với Encounter ID cụ thể."""
    try:
        updated_gate = orchestrator.approve_gate(
            gate_id=gate_id,
            actor_role=req.actor_role,
            actor_id=req.actor_id,
            payload=req.payload,
            override_reason=req.override_reason,
            encounter_id=encounter_id
        )
        return {"status": "success", "encounter_id": encounter_id, "gate": updated_gate.model_dump()}
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke)) from ke
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe)) from pe
    except ValueError as ve:
        raise HTTPException(status_code=409, detail=str(ve)) from ve
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

