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
from core.pharmacist.chat.router import router as pharmacist_chat_router
from core.rag.clinical_nlp import clinical_nlp_extractor
from core.safety.deterministic_grid import safety_grid

app = FastAPI(
    title="CarePulse Clinical AI Co-Pilot & Workflow API",
    version="1.0.0",
    description="Backend API phục vụ Doctor Workstation và Nurse Station (Tích hợp AI Safety Shield & Human Gates)"
)

# Cấu hình CORS an toàn theo tiêu chuẩn W3C
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from backend.app.presentation.nurse_api import router as nurse_router  # noqa: E402
from backend.app.presentation.api_v1.chat_api import router as unified_chat_router  # noqa: E402

app.include_router(nurse_router)
app.include_router(unified_chat_router)

# Trợ lý dược sĩ: chatbox soát y lệnh có nguồn (core/pharmacist). Thư viện nặng nạp muộn; thiếu thì trả "degraded".
app.include_router(pharmacist_chat_router, prefix="/api/v1/pharmacist")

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
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe)) from pe
    except ValueError as ve:
        raise HTTPException(status_code=409, detail=str(ve)) from ve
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

# ==========================================
# 4. CLINICAL NLP & ENCOUNTER RAG WORKSPACE
# ==========================================

class NLPExtractRequest(BaseModel):
    text: str

@app.post("/api/v1/clinical/nlp/extract")
def extract_clinical_nlp(req: NLPExtractRequest):
    """Bóc tách thực thể triệu chứng tự do và phủ định (Medical NegEx)."""
    res = clinical_nlp_extractor.extract(req.text)
    return {
        "raw_text": req.text,
        "positive_symptoms": res.positive_symptoms,
        "negated_symptoms": res.negated_symptoms,
        "positive_antecedents": res.positive_antecedents,
        "entities": [
            {
                "raw_term": e.raw_term,
                "canonical_id": e.canonical_id,
                "evidence_code": e.evidence_code,
                "is_negated": e.is_negated,
                "duration": e.duration,
                "severity": e.severity,
                "confidence": e.confidence
            }
            for e in res.entities
        ]
    }

from core.infrastructure.in_memory_encounter_repo import encounter_repository

@app.get("/api/v1/encounters")
def list_encounters(limit: int = 50):
    """Liệt kê danh sách các đợt khám/điều trị (hỗ trợ mô phỏng EMR cho pitching)."""
    encs = encounter_repository.list_encounters(limit=limit)
    return {
        "total": len(encs),
        "encounters": [e.model_dump() for e in encs]
    }

@app.get("/api/v1/encounters/{encounter_id}")
def get_encounter(encounter_id: str):
    """Truy xuất chi tiết hồ sơ bệnh án theo encounter_id."""
    enc = encounter_repository.get_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy hồ sơ đợt khám: {encounter_id}")
    return enc.model_dump()

@app.get("/api/v1/encounters/{encounter_id}/gates")
def get_encounter_gates(encounter_id: str):
    """Lấy trạng thái 4 Human Gates của một Encounter cụ thể."""
    gates = orchestrator.get_gate_states(encounter_id)
    return {
        "encounter_id": encounter_id,
        "gates": {k: v.model_dump() for k, v in gates.items()}
    }

@app.post("/api/v1/encounters/{encounter_id}/gates/{gate_id}/approve")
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

# ==========================================
# 5. CARE PLAN (CP03 NANDA-NIC-NOC) ENDPOINTS
# ==========================================

from core.nursing.care_plan_kb import care_plan_kb

@app.get("/api/v1/care-plans")
def list_care_plans():
    """Liệt kê 21 quy trình chăm sóc điều dưỡng chuẩn hóa từ cơ sở dữ liệu CP03."""
    return {"procedures": care_plan_kb.list_procedures()}

@app.get("/api/v1/care-plans/search")
def search_care_plans(q: str, limit: int = 5):
    """Tìm kiếm đoạn quy trình liên quan theo từ khóa (có trích dẫn nguồn sách)."""
    chunks = care_plan_kb.search_chunks(query=q, limit=limit)
    return {"query": q, "total": len(chunks), "chunks": chunks}

@app.get("/api/v1/care-plans/{qt_id}")
def get_care_plan(qt_id: str):
    """Truy xuất cây phân cấp NANDA-NIC-NOC đầy đủ của một quy trình."""
    plan = care_plan_kb.load_procedure(qt_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Quy trình {qt_id} không tồn tại hoặc chưa số hóa.")
    return plan

# ==========================================
# 6. KNOWLEDGE GRAPH EXPLORER & QUERY ENDPOINTS
# ==========================================

from core.kg.service import kg_service

@app.get("/api/v1/kg/stats")
def get_kg_stats():
    """Lấy thống kê tổng quan toàn bộ Clinical Knowledge Graph."""
    return kg_service.get_stats()

@app.get("/api/v1/kg/nodes")
def search_kg_nodes(q: str = "", node_type: str | None = None, limit: int = 20):
    """Tìm kiếm và tra cứu node trong Knowledge Graph."""
    return {"query": q, "nodes": kg_service.search_nodes(query=q, node_type=node_type, limit=limit)}

@app.get("/api/v1/kg/nodes/{node_id}")
def get_kg_node_detail(node_id: str):
    """Xem chi tiết thuộc tính và các kết nối lân cận của một node."""
    detail = kg_service.get_node_details(node_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Node {node_id} không tồn tại trong Knowledge Graph.")
    return detail

@app.get("/api/v1/kg/subgraph")
def get_kg_subgraph(focus: str | None = None, depth: int = 1, max_nodes: int = 40):
    """Trích xuất đồ thị con phục vụ trực quan hóa (Visualization)."""
    return kg_service.get_subgraph(focus_node=focus, depth=depth, max_nodes=max_nodes)

class PatientSubgraphRequest(BaseModel):
    symptoms: list[str] = []
    condition_icd: str | None = "J18.9"
    active_meds: list[str] = []
    proposed_drug: str | None = None

@app.post("/api/v1/kg/patient-subgraph")
def get_patient_kg_subgraph(req: PatientSubgraphRequest):
    """Trích xuất đồ thị tri thức cá thể hóa theo ca bệnh của bệnh nhân."""
    return kg_service.get_patient_clinical_subgraph(
        symptoms=req.symptoms,
        condition_icd=req.condition_icd,
        active_meds=req.active_meds,
        proposed_drug=req.proposed_drug
    )

