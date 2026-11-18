"""Safety Shield Router."""
from fastapi import APIRouter
from pydantic import BaseModel

from core.clinical_domains.pharmacy.safety_grid import safety_grid

router = APIRouter(prefix="/api/v1/safety", tags=["safety"])


class SafetyCheckRequest(BaseModel):
    proposed_drug: str
    active_meds: list[str]
    egfr: float | None = None
    allergies: list[str] = []


@router.post("/check")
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

