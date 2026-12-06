"""Encounters Router."""
from fastapi import APIRouter, Depends, HTTPException

from backend.app.presentation.api_v1.auth import current_principal
from backend.app.presentation.api_v1.routers.workflow_router import ApproveGateRequest
from core.agents.clinical_facades import encounter_facade
from core.agents.orchestrator import orchestrator
from core.agents.turn_engine import CLSEvent
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/encounters", tags=["6. Ca bệnh EMR & Cổng Kiểm soát Con người"])


@router.get("")
def list_encounters(limit: int = 50, patient_id: str | None = None, encounter_type: str | None = None):
    """Liệt kê danh sách các đợt khám/điều trị (hỗ trợ lọc theo bệnh nhân và hình thức Nội trú / Ngoại trú)."""
    if patient_id:
        encs = encounter_facade.get_by_patient_id(patient_id)
        if encounter_type:
            encs = [e for e in encs if e.encounter_type == encounter_type.lower()]
    else:
        encs = encounter_facade.list_encounters(limit=limit, encounter_type=encounter_type)
    return {
        "total": len(encs),
        "encounters": [e.model_dump() for e in encs]
    }


@router.get("/patient/{patient_id}")
def get_patient_encounters(patient_id: str):
    """Truy xuất toàn bộ lịch sử các đợt khám của bệnh nhân (Longitudinal Tracking)."""
    encs = encounter_facade.get_by_patient_id(patient_id)
    return {
        "patient_id": patient_id,
        "total": len(encs),
        "encounters": [e.model_dump() for e in encs]
    }


@router.get("/{encounter_id}")
def get_encounter(encounter_id: str):
    """Truy xuất chi tiết hồ sơ bệnh án theo encounter_id."""
    enc = encounter_facade.get_by_id(encounter_id)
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
def approve_encounter_gate(
    encounter_id: str,
    gate_id: str,
    req: ApproveGateRequest,
    who: Principal = Depends(current_principal),
):
    """Phê duyệt một Human Gate gắn liền với Encounter ID cụ thể (bắt buộc xác thực Principal)."""
    try:
        updated_gate = orchestrator.approve_gate(
            gate_id=gate_id,
            actor_role=who.role,
            actor_id=who.user_id,
            payload=req.payload,
            override_reason=req.override_reason,
            encounter_id=encounter_id,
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


@router.get("/{encounter_id}/clinical-brief")
def get_encounter_clinical_brief(encounter_id: str):
    """Tổng hợp hồ sơ trí tuệ lâm sàng: Specialty Hub, Cụm bệnh CKM/Lão khoa, 2-3 Phương án thuốc, SBAR, MAR Handover & Dặn dò thân nhân."""
    enc = encounter_facade.get_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy hồ sơ đợt khám: {encounter_id}")
    return orchestrator.build_clinical_brief(enc)


@router.post("/{encounter_id}/cls-trigger")
def trigger_cls_event(encounter_id: str, event: CLSEvent):
    """Kích hoạt ClinicalTurnEngine khi có kết quả cận lâm sàng mới (T_0 -> T_1 -> T_k), trả về DiagnosisDiff & OrderDiff."""
    enc = encounter_facade.get_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy hồ sơ đợt khám: {encounter_id}")
    result = orchestrator.process_cls_event(enc, event)
    return result.model_dump()


@router.post("/ingest-fhir")
def ingest_fhir_bundle(bundle: dict):
    """Nạp một gói tin HL7 FHIR R4 Bundle (từ HIS mirror hoặc hệ thống Vinmec) vào CarePulse."""
    enc, errors = encounter_facade.ingest_fhir(bundle)
    if errors:
        raise HTTPException(status_code=422, detail={"message": "FHIR Bundle không hợp lệ", "errors": errors})
    return {
        "status": "ingested",
        "encounter_id": enc.encounter_id,
        "encounter": enc.model_dump(),
    }


@router.get("/{encounter_id}/export-fhir")
def export_encounter_to_fhir(encounter_id: str):
    """Xuất hồ sơ đợt khám thành HL7 FHIR R4 Bundle chuẩn."""
    enc = encounter_facade.get_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy hồ sơ đợt khám: {encounter_id}")
    return encounter_facade.export_fhir(enc)

