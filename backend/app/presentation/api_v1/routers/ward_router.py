"""API khoa phòng theo người bệnh: /api/v1/ward/* (PRD F2–F7, dữ liệu minh họa).

Mọi route cần token Bearer đã ký. Danh tính và vai người thao tác lấy từ token (current_principal),
không lấy từ body/query; core kiểm quyền theo vai và tách bạch ba người xác nhận trên từng dòng.
"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import current_principal
from core.clinical_domains.nursing.ward.orders import OrderError
from core.clinical_domains.nursing.ward.service import ward
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/ward", tags=["ward"], dependencies=[Depends(current_principal)])
NO_STORE = {"Cache-Control": "no-store"}


class LineFields(BaseModel):
    kind: Literal["drug", "lab", "monitor", "other"] = "drug"
    drug: str = Field("", max_length=200)
    dose: str = Field("", max_length=80)
    route: str = Field("", max_length=40)
    frequency: str = Field("", max_length=200)
    duration: str = Field("", max_length=80)
    text: str = Field("", max_length=300)
    reason: str = Field("", max_length=300)


class EditBody(BaseModel):
    changes: dict[str, str]
    reason: str = Field(max_length=500)


class AddBody(BaseModel):
    line: LineFields


class ReasonBody(BaseModel):
    reason: str = Field(max_length=500)


class ConfirmBody(BaseModel):
    value: bool = True


class TextBody(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class PlanBody(BaseModel):
    plan: dict


class ResolveBody(BaseModel):
    accept: bool


def _run(fn, *args, **kw):
    try:
        return JSONResponse(fn(*args, **kw), headers=NO_STORE)
    except OrderError as e:
        raise HTTPException(e.status, str(e)) from e


@router.get("/patients")
def patients():
    return _run(ward.list_cases)


@router.get("/patients/{cid}")
def patient(cid: str):
    return _run(ward.record, cid)


@router.post("/patients/{cid}/viewed")
def viewed(cid: str, who: Principal = Depends(current_principal)):
    """Ghi nhật ký một lượt mở hồ sơ (người, vai, thời điểm). Không ghi nội dung."""
    def run():
        ward.viewed(cid, who)
        return {"ok": True}
    return _run(run)


@router.get("/patients/{cid}/activity")
def activity(cid: str, limit: int = 200):
    """Lịch sử thao tác trên hồ sơ (PRD F10) từ Event Store chỉ ghi thêm: mã sự kiện, vai, thời điểm, số đếm."""
    return _run(ward.activity, cid, max(1, min(limit, 500)))


@router.get("/patients/{cid}/note")
def care_note_draft(cid: str):
    """Nháp phiếu chăm sóc 09/BV-01 từ hồ sơ, y lệnh chính thức và kế hoạch đã lưu (chỉ đọc, không ghi phiếu)."""
    from core.clinical_domains.nursing.ward.chat import CaseTools

    def run():
        a = CaseTools(ward, cid).answer("note")
        return {"note": a["note"], "headline": a["headline"]}
    return _run(run)


@router.get("/patients/{cid}/orders")
def get_orders(cid: str):
    return _run(ward.sheet, cid)


@router.post("/patients/{cid}/orders/lines")
def add_line(cid: str, body: AddBody, who: Principal = Depends(current_principal)):
    return _run(ward.act, cid, "add", who, fields=body.line.model_dump())


@router.post("/patients/{cid}/orders/lines/{lid}/edit")
def edit_line(cid: str, lid: str, body: EditBody, who: Principal = Depends(current_principal)):
    return _run(ward.act, cid, "edit", who, lid, changes=body.changes, reason=body.reason)


@router.post("/patients/{cid}/orders/lines/{lid}/remove")
def remove_line(cid: str, lid: str, body: ReasonBody, who: Principal = Depends(current_principal)):
    return _run(ward.act, cid, "remove", who, lid, reason=body.reason)


@router.post("/patients/{cid}/orders/lines/{lid}/confirm")
def confirm_line(cid: str, lid: str, body: ConfirmBody, who: Principal = Depends(current_principal)):
    return _run(ward.act, cid, "confirm", who, lid, value=body.value)


@router.post("/patients/{cid}/orders/lines/{lid}/comment")
def comment_line(cid: str, lid: str, body: TextBody, who: Principal = Depends(current_principal)):
    return _run(ward.act, cid, "comment", who, lid, text=body.text)


@router.get("/patients/{cid}/orders/export/fhir")
def export_fhir(cid: str, who: Principal = Depends(current_principal)):
    return _run(ward.export_fhir, cid, who)


@router.post("/patients/{cid}/orders/export/print")
def mark_printed(cid: str, who: Principal = Depends(current_principal)):
    """Ghi nhật ký lượt in phiếu (phiếu do trình duyệt dựng và in)."""
    def run():
        ward.mark_printed(cid, who)
        return {"ok": True}
    return _run(run)


@router.get("/patients/{cid}/careplan")
def careplan(cid: str):
    return _run(ward.careplan, cid)


@router.post("/patients/{cid}/careplan")
def save_plan(cid: str, body: PlanBody, who: Principal = Depends(current_principal)):
    return _run(ward.save_plan, cid, who, body.plan)


@router.post("/patients/{cid}/careplan/comment")
def comment_plan(cid: str, body: TextBody, who: Principal = Depends(current_principal)):
    return _run(ward.comment_plan, cid, who, body.text)


@router.post("/patients/{cid}/requests")
def add_request(cid: str, body: TextBody, who: Principal = Depends(current_principal)):
    return _run(ward.add_request, cid, who, body.text)


@router.post("/patients/{cid}/requests/{rid}/resolve")
def resolve_request(cid: str, rid: str, body: ResolveBody, who: Principal = Depends(current_principal)):
    return _run(ward.resolve_request, cid, rid, who, body.accept)


class ClassifyBody(BaseModel):
    text: str = Field(min_length=1, max_length=300)


@router.post("/classify")
def classify(body: ClassifyBody):
    """Xem trước: đầu mục tự viết là việc điều dưỡng tự làm được hay cần y lệnh bác sĩ."""
    return _run(ward.classify, body.text)


@router.post("/reset")
def reset():
    """Khôi phục dữ liệu minh họa gốc (chỉ trạng thái trong bộ nhớ; Event Store vẫn giữ nguyên)."""
    ward.reset(log=True)
    return {"ok": True}
