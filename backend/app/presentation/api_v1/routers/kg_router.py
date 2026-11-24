"""Knowledge Graph Explorer Router."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.infrastructure.kg.service import kg_service

router = APIRouter(prefix="/api/v1/kg", tags=["knowledge-graph"])


class PatientSubgraphRequest(BaseModel):
    symptoms: list[str] = []
    condition_icd: str | None = "J18.9"
    active_meds: list[str] = []
    proposed_drug: str | None = None


@router.get("/stats")
def get_kg_stats():
    """Lấy thống kê tổng quan toàn bộ Clinical Knowledge Graph."""
    return kg_service.get_stats()


@router.get("/nodes")
def search_kg_nodes(q: str = "", node_type: str | None = None, limit: int = 20):
    """Tìm kiếm và tra cứu node trong Knowledge Graph."""
    return {"query": q, "nodes": kg_service.search_nodes(query=q, node_type=node_type, limit=limit)}


@router.get("/nodes/{node_id}")
def get_kg_node_detail(node_id: str):
    """Xem chi tiết thuộc tính và các kết nối lân cận của một node."""
    detail = kg_service.get_node_details(node_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Node {node_id} không tồn tại trong Knowledge Graph.")
    return detail


@router.get("/subgraph")
def get_kg_subgraph(focus: str | None = None, depth: int = 1, max_nodes: int = 40):
    """Trích xuất đồ thị con phục vụ trực quan hóa (Visualization)."""
    return kg_service.get_subgraph(focus_node=focus, depth=depth, max_nodes=max_nodes)


@router.post("/patient-subgraph")
def get_patient_kg_subgraph(req: PatientSubgraphRequest):
    """Trích xuất đồ thị tri thức cá thể hóa theo ca bệnh của bệnh nhân."""
    return kg_service.get_patient_clinical_subgraph(
        symptoms=req.symptoms,
        condition_icd=req.condition_icd,
        active_meds=req.active_meds,
        proposed_drug=req.proposed_drug
    )


@router.get("/iv-incompatibility")
def check_iv_incompatibility(drug_a: str, drug_b: str, age_days: int | None = None):
    """Kiểm tra tương kỵ đường truyền tĩnh mạch (Y-site) giữa 2 hoạt chất."""
    return {
        "drug_a": drug_a,
        "drug_b": drug_b,
        "age_days": age_days,
        "incompatibilities": kg_service.check_iv_incompatibility(drug_a=drug_a, drug_b=drug_b, age_days=age_days),
    }


@router.get("/lactation-risk/{drug_name}")
def get_lactation_risk(drug_name: str):
    """Tra cứu nguy cơ an toàn sử dụng thuốc trong thời kỳ cho con bú (LactMed)."""
    risk = kg_service.get_lactation_safety(drug_name)
    if not risk:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy dữ liệu cho con bú của hoạt chất '{drug_name}'.")
    return risk


@router.get("/hub-cluster/{icd_code}")
def get_hub_cluster_for_condition(icd_code: str):
    """Tra cứu Khoa chuyên khoa (Hub) và Cụm bệnh (Cluster) cho mã ICD-10."""
    return kg_service.get_hub_and_cluster_for_condition(icd_code)


@router.get("/nanda/{nanda_id}")
def get_nanda_care_plan(nanda_id: str):
    """Tra cứu cấu trúc chăm sóc điều dưỡng NANDA -> NOC -> NIC."""
    plan = kg_service.get_nanda_care_plan(nanda_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy chẩn đoán điều dưỡng NANDA '{nanda_id}'.")
    return plan


@router.get("/contraindicated/{drug_name}")
def get_contraindicated_drugs(drug_name: str):
    """Liệt kê các cặp thuốc chống chỉ định tuyệt đối theo QĐ 5948/QĐ-BYT."""
    return {
        "drug": drug_name,
        "contraindications": kg_service.get_byt_5948_contraindications(drug_name),
    }


