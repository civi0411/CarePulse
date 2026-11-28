"""Care Plans Router (CP03 NANDA-NIC-NOC + Hybrid RAG)."""
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.agents.clinical_facades import care_plan_facade
from core.domain.encounter import DeidentifiedClinicalContext

router = APIRouter(prefix="/api/v1/care-plans", tags=["3. Điều dưỡng & Kế hoạch Chăm sóc"])


class DraftCareNoteRequest(BaseModel):
    user_query: str = Field(default="Soạn ghi nhận thực hiện y lệnh / chăm sóc điều dưỡng.")
    mode: Literal["qa", "care_plan", "phieu_cham_soc"] = "phieu_cham_soc"
    current_note: str = ""
    history_entries: list[dict[str, Any]] = Field(default_factory=list)
    clinical_context: DeidentifiedClinicalContext = Field(default_factory=DeidentifiedClinicalContext)
    quy_trinh: str = ""
    icd10: str = ""
    as_of: str = ""
    loai_ghi: Literal["nhan_benh", "theo_doi", "dem", "ban_giao_tua", "nhan_ca", "thu_thuat", "sua_ho_so"] = "theo_doi"
    include_m1_support: bool = True
    include_ocr_draft: bool = False
    use_llm: bool = True


@router.get("")
def list_care_plans():
    """Liệt kê 21 quy trình chăm sóc điều dưỡng chuẩn hóa từ cơ sở dữ liệu CP03."""
    return {"procedures": care_plan_facade.list_procedures()}


@router.get("/search")
def search_care_plans(q: str, limit: int = 5):
    """Tìm kiếm đoạn quy trình liên quan theo từ khóa (có trích dẫn nguồn sách)."""
    chunks = care_plan_facade.search_chunks(query=q, limit=limit)
    return {"query": q, "total": len(chunks), "chunks": chunks}


@router.get("/hybrid-search")
def hybrid_search_care_plans(
    q: str,
    quy_trinh: str = "",
    limit: int = 5,
    include_m1_support: bool = True,
    include_ocr_draft: bool = False,
):
    """Truy xuất Hybrid CP03 qua UnifiedQdrantStore (Dense ONNX + Sparse BM25 + RRF -> Lost-in-the-Middle)."""
    return care_plan_facade.hybrid_search(
        query=q,
        quy_trinh=quy_trinh,
        limit=limit,
        include_m1_support=include_m1_support,
        include_ocr_draft=include_ocr_draft,
    )


@router.get("/retrieval-status")
def get_retrieval_status():
    """Kiểm tra trạng thái chỉ mục UnifiedQdrantStore và LLM Gateway của module Điều dưỡng."""
    return care_plan_facade.retrieval_status()


@router.post("/draft-note")
def draft_care_note(req: DraftCareNoteRequest):
    """Soạn nháp Phiếu chăm sóc MS: 09/BV-01 hoặc Kế hoạch chăm sóc (CP03 Hybrid RAG + Airlock PII)."""
    return care_plan_facade.draft_care_note(
        user_query=req.user_query,
        mode=req.mode,
        current_note=req.current_note,
        history_entries=req.history_entries,
        clinical_context=req.clinical_context,
        quy_trinh=req.quy_trinh,
        icd10=req.icd10,
        as_of=req.as_of,
        loai_ghi=req.loai_ghi,
        include_m1_support=req.include_m1_support,
        include_ocr_draft=req.include_ocr_draft,
        use_llm=req.use_llm,
    )


@router.get("/{qt_id}")
def get_care_plan(qt_id: str):
    """Truy xuất cây phân cấp NANDA-NIC-NOC đầy đủ của một quy trình."""
    plan = care_plan_facade.load_procedure(qt_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Quy trình {qt_id} không tồn tại hoặc chưa số hóa.")
    return plan

