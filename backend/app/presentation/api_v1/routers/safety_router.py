"""Safety Shield Router."""
from fastapi import APIRouter
from pydantic import BaseModel

from core.clinical_domains.pharmacy.safety_grid import safety_grid
from core.clinical_domains.alert_fatigue_policy import alert_fatigue_policy
from core.infrastructure.fhir.cds_hooks import cds_hooks_service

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
    
    raw_alerts = []
    for hb in drug_check.get("hard_blocks", []):
        raw_alerts.append({
            "severity": "CRITICAL",
            "message": hb.get("mechanism") or hb.get("message") or hb.get("action") or str(hb),
            "category": "DRUG_SAFETY",
            "is_hard_stop": True
        })
    for w in drug_check.get("warnings", []):
        raw_alerts.append({
            "severity": "MAJOR" if any(k in str(w).lower() for k in ("chỉnh liều", "egfr", "suy thận")) else "MODERATE",
            "message": w.get("mechanism") or w.get("action") or str(w),
            "category": "DRUG_SAFETY"
        })
    for b in allergy_check.get("blocks", []):
        raw_alerts.append({
            "severity": "CRITICAL",
            "message": b.get("message") or str(b),
            "category": "ALLERGY",
            "is_hard_stop": True
        })
    for w in allergy_check.get("warnings", []):
        raw_alerts.append({
            "severity": "MAJOR",
            "message": w.get("message") or str(w),
            "category": "ALLERGY"
        })

    triaged = alert_fatigue_policy.triage_alerts(raw_alerts)

    return {
        "drug_safety": drug_check,
        "allergy_safety": allergy_check,
        "is_safe_to_prescribe": drug_check["safe"] and allergy_check["safe"],
        "triaged_alerts": triaged.model_dump(),
    }


@router.get("/cds-services")
def cds_discovery():
    """HL7 CDS Hooks 2.0 Discovery Endpoint."""
    return cds_hooks_service.discovery()


@router.post("/cds-services/carepulse-order-select")
def cds_order_select(request: dict):
    """HL7 CDS Hooks 2.0 Order-Select Hook Handler."""
    return cds_hooks_service.handle_order_select(request)

