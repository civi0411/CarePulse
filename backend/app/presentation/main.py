"""
CarePulse FastAPI Main Application.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

from core.contracts import GATE_MAPPING, GATE_ORDER
from core.safety.deterministic_grid import safety_grid
from core.events.store import event_store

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

@app.get("/health")
def health():
    return {"status": "ok", "app": "CarePulse", "version": "1.0.0"}

class SafetyCheckRequest(BaseModel):
    proposed_drug: str
    active_meds: List[str]
    egfr: Optional[float] = None
    allergies: List[str] = []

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
        "order": GATE_ORDER
    }

