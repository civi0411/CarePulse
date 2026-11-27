"""Safety Shield Router."""
from fastapi import APIRouter
from pydantic import BaseModel

from core.agents.clinical_facades import safety_facade

router = APIRouter(prefix="/api/v1/safety", tags=["2. An toàn Thuốc & Hậu kiểm Dược"])


class SafetyCheckRequest(BaseModel):
    proposed_drug: str
    active_meds: list[str]
    egfr: float | None = None
    allergies: list[str] = []


@router.post("/check")
def check_safety(req: SafetyCheckRequest):
    """Phanh An toàn Dược (Real-Time Safety Shield) dành cho Bác sĩ."""
    return safety_facade.check(
        proposed_drug=req.proposed_drug,
        active_meds=req.active_meds,
        egfr=req.egfr,
        allergies=req.allergies,
    )


@router.get("/cds-services")
def cds_discovery():
    """HL7 CDS Hooks 2.0 Discovery Endpoint."""
    return safety_facade.cds_discovery()


@router.post("/cds-services/carepulse-order-select")
def cds_order_select(request: dict):
    """HL7 CDS Hooks 2.0 Order-Select Hook Handler."""
    return safety_facade.cds_order_select(request)

