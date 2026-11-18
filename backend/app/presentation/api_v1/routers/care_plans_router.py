"""Care Plans Router (CP03 NANDA-NIC-NOC)."""
from fastapi import APIRouter, HTTPException

from core.clinical_domains.nursing.care_plan_kb import care_plan_kb

router = APIRouter(prefix="/api/v1/care-plans", tags=["care-plans"])


@router.get("")
def list_care_plans():
    """Liệt kê 21 quy trình chăm sóc điều dưỡng chuẩn hóa từ cơ sở dữ liệu CP03."""
    return {"procedures": care_plan_kb.list_procedures()}


@router.get("/search")
def search_care_plans(q: str, limit: int = 5):
    """Tìm kiếm đoạn quy trình liên quan theo từ khóa (có trích dẫn nguồn sách)."""
    chunks = care_plan_kb.search_chunks(query=q, limit=limit)
    return {"query": q, "total": len(chunks), "chunks": chunks}


@router.get("/{qt_id}")
def get_care_plan(qt_id: str):
    """Truy xuất cây phân cấp NANDA-NIC-NOC đầy đủ của một quy trình."""
    plan = care_plan_kb.load_procedure(qt_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Quy trình {qt_id} không tồn tại hoặc chưa số hóa.")
    return plan

