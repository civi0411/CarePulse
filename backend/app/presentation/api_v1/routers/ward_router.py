"""API khoa phòng theo người bệnh: /api/v1/ward/* (PRD F2–F7, dữ liệu minh họa).

Mọi route cần token Bearer đã ký. Danh tính và vai người thao tác lấy từ token (current_principal),
không lấy từ body/query; core kiểm quyền theo vai và tách bạch ba người xác nhận trên từng dòng.
"""
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import current_principal
from core.agents.clinical_facades import OrderError, create_idempotency_store, system_facade, ward
from core.agents.ward_coordinator import ward_coordinator
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/ward", tags=["1. Bệnh phòng & Y lệnh (Làn 1)"], dependencies=[Depends(current_principal)])
Role = Literal["doctor_order", "doctor_drug", "nurse", "doctor", "pharmacist"]
NO_STORE = {"Cache-Control": "no-store"}

_IDEMPOTENCY_STORE = create_idempotency_store(ttl_seconds=300.0)


def _check_idempotency(key: Optional[str]) -> Optional[Any]:
    return _IDEMPOTENCY_STORE.get(key)


def _store_idempotency(key: Optional[str], data: Any) -> None:
    _IDEMPOTENCY_STORE.set(key, data)


def _check_version(sheet: dict, expected_version: Optional[int], expected_safety_version: Optional[int] = None) -> None:
    # Selective 409: Nếu có expected_safety_version, chỉ chặn 409 khi có sự kiện can thiệp an toàn
    if expected_safety_version is not None:
        current_safety_ver = sheet.get("safety_version", 1)
        if expected_safety_version != current_safety_ver:
            raise HTTPException(
                status_code=409,
                detail=f"Xung đột an toàn lâm sàng: hồ sơ có thay đổi nguy cơ an toàn (safety_version hiện tại {current_safety_ver} != mong đợi {expected_safety_version}). Vui lòng tải lại trang để thấy dữ liệu mới nhất.",
            )
        return

    if expected_version is None:
        return
    current_ver = sheet.get("version", 1)
    if expected_version != current_ver:
        raise HTTPException(
            status_code=409,
            detail=f"Xung đột phiên bản: ca bệnh đã được cập nhật lên phiên bản {current_ver}. Vui lòng tải lại trang để thấy dữ liệu mới nhất.",
        )


from backend.app.presentation.api_v1.schemas.ward_schemas import (
    AddBody,
    ApplyRegimenBody,
    BedsideVitalsBody,
    CLSEventBody,
    ClassifyBody,
    ClinicianFeedbackBody,
    CompleteTaskBody,
    ConfirmAllSafeBody,
    ConfirmBody,
    EditBody,
    FiveRightsBody,
    HoldTaskBody,
    KillSwitchUpdateBody,
    LineFields,
    OverrideBody,
    PlanBody,
    ReasonBody,
    ResolveBody,
    StatBreakBody,
    TextBody,
    TransferDepartmentBody,
    UpdateDiagnosisBody,
)
def _run(fn, *args, **kw):
    try:
        return JSONResponse(fn(*args, **kw), headers=NO_STORE)
    except OrderError as e:
        raise HTTPException(e.status, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(503, f"Dịch vụ lâm sàng chưa sẵn sàng: {e}") from e


def _run_with_lock(
    cid: str,
    expected_version: Optional[int],
    idempotency_key: Optional[str],
    fn,
    *args,
    expected_safety_version: Optional[int] = None,
    **kw,
):
    cached = _check_idempotency(idempotency_key)
    if cached is not None:
        return JSONResponse(cached, headers=NO_STORE)

    if expected_version is not None or expected_safety_version is not None:
        sheet = ward.sheet(cid)
        _check_version(sheet, expected_version, expected_safety_version)

    try:
        res = fn(*args, **kw)
        _store_idempotency(idempotency_key, res)
        return JSONResponse(res, headers=NO_STORE)
    except OrderError as e:
        raise HTTPException(e.status, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(503, f"Dịch vụ lâm sàng chưa sẵn sàng: {e}") from e


@router.get("/patients")
def patients():
    return _run(ward.list_cases)


@router.get("/patients/{cid}")
def patient(cid: str):
    def run():
        actual_cid = ward._resolve_cid(cid)
        rec = ward.record(actual_cid)
        return ward_coordinator.enrich_case_record(ward.case(actual_cid), rec, ward.sheets[actual_cid])
    return _run(run)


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
    from core.agents.clinical_facades import nurse_assistant_facade
    return _run(nurse_assistant_facade.draft_ward_note, cid)


@router.get("/patients/{cid}/orders")
def get_orders(cid: str):
    return _run(ward.sheet, cid)


@router.post("/patients/{cid}/orders/lines")
def add_line(
    cid: str,
    body: AddBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    def _add_and_precheck():
        sheet = ward.act(cid, "add", who, fields=body.line.model_dump())
        if body.line.kind in ("lab", "other") and sheet.get("lines"):
            last_ln = sheet["lines"][-1]
            pre = ward_coordinator.evaluate_order_prerequisites(ward, cid, sheet, last_ln)
            prereqs = pre.get("prerequisites") or []
            if prereqs:
                findings = last_ln.setdefault("safety", {}).setdefault("findings", [])
                for pr in prereqs:
                    findings.append({
                        "level": "block" if "BLOCK" in str(pr.get("status", "")) else "warning",
                        "kind": "cls_prerequisite",
                        "severity": "MAJOR",
                        "title": f"Tiền điều kiện CLS: {pr.get('test_name', 'Chỉ định')}",
                        "text": pr.get("message", ""),
                        "action": "Kiểm tra & hoàn tất điều kiện trước khi thực hiện CLS",
                        "sources": [pr.get("source_id", "src-vn-duoc-thu-2022")],
                    })
                if last_ln["safety"].get("status") == "ok":
                    last_ln["safety"]["status"] = "warning"
        return sheet

    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        _add_and_precheck,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/orders/lines/{lid}/edit")
def edit_line(
    cid: str,
    lid: str,
    body: EditBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.act,
        cid,
        "edit",
        who,
        lid,
        changes=body.changes,
        reason=body.reason,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/orders/lines/{lid}/remove")
def remove_line(
    cid: str,
    lid: str,
    body: ReasonBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.act,
        cid,
        "remove",
        who,
        lid,
        reason=body.reason,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/orders/lines/{lid}/confirm")
def confirm_line(
    cid: str,
    lid: str,
    body: ConfirmBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.act,
        cid,
        "confirm",
        who,
        lid,
        value=body.value,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/orders/{lid}/override")
@router.post("/patients/{cid}/orders/lines/{lid}/override")
def override_line(
    cid: str,
    lid: str,
    body: OverrideBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Bác sĩ điều trị ghi đè chốt an toàn 1 chạm (Structured Override) và tự động đẩy vé hậu kiểm Dược sĩ lâm sàng."""
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.override_hard_stop,
        cid,
        lid,
        who,
        reason_code=body.reason_code,
        note=body.note or "",
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/orders/lines/{lid}/comment")
def comment_line(cid: str, lid: str, body: TextBody, who: Principal = Depends(current_principal)):
    return _run(ward.act, cid, "comment", who, lid, text=body.text)


@router.post("/patients/{cid}/orders/stat-break-the-glass")
def stat_break_the_glass(
    cid: str,
    body: StatBreakBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Kích hoạt khẩn cấp STAT Break-the-Glass: Giờ vàng < 300ms, y lệnh có hiệu lực ngay."""
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.stat_break_the_glass,
        cid,
        body.reason,
        who,
        expected_safety_version=body.expected_safety_version,
    )


@router.get("/patients/{cid}/orders/export/fhir")
def export_fhir(cid: str, who: Principal = Depends(current_principal)):
    return _run(ward.export_fhir, cid, who)


@router.post("/patients/{cid}/orders/export/print")
def mark_printed(cid: str, who: Principal = Depends(current_principal)):
    """Ghi nhật ký lượt in phiếu và trả về mã kiểm toán SHA-256 thật."""
    def run():
        audit_sha = ward.mark_printed(cid, who)
        return {"ok": True, "audit_sha256": audit_sha}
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


@router.post("/classify")
def classify(body: ClassifyBody):
    """Xem trước: đầu mục tự viết là việc điều dưỡng tự làm được hay cần y lệnh bác sĩ."""
    return _run(ward.classify, body.text)


@router.get("/patients/{cid}/tasks")
def nursing_tasks(cid: str):
    """Lấy danh sách nhiệm vụ điều dưỡng 24 giờ (MAR / Theo dõi / Rút máu / Chăm sóc thiết bị)."""
    return _run(ward.nursing_tasks, cid)


@router.post("/patients/{cid}/tasks/{tid}/complete")
def complete_task(
    cid: str,
    tid: str,
    body: CompleteTaskBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Ký xác nhận hoàn tất nhiệm vụ điều dưỡng và bảng kiểm 5 Đúng (hỗ trợ Idempotency-Key và Optimistic Locking)."""
    five_rights_dict = body.five_rights.model_dump() if body.five_rights else None
    dual_enforced = ward_coordinator.build_ward_feature_config()["high_alert_dual_sign_enforced"]
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.complete_nursing_task,
        cid,
        tid,
        who,
        five_rights_dict,
        body.second_nurse_id,
        dual_enforced,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/orders/apply-regimen")
def apply_regimen_option(
    cid: str,
    body: ApplyRegimenBody,
    who: Principal = Depends(current_principal),
):
    """Áp dụng 1 chạm một phương án phác đồ đã chọn vào Phiếu y lệnh nháp."""
    return _run(ward_coordinator.apply_regimen_option, ward, cid, body.option_id, who)


@router.post("/patients/{cid}/orders/confirm-all-safe", deprecated=True, include_in_schema=False)
def confirm_all_safe(
    cid: str,
    body: ConfirmAllSafeBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Xác nhận hàng loạt CHỈ cho dòng sạch hoàn toàn (0 cảnh báo, không High-Alert), ghi dwell_time_ms."""
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward_coordinator.confirm_all_safe,
        ward,
        cid,
        who,
        body.dwell_time_ms,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/vitals")
def record_bedside_vitals(
    cid: str,
    body: BedsideVitalsBody,
    who: Principal = Depends(current_principal),
):
    """Điều dưỡng nhập nhanh Sinh hiệu / Nước tiểu Foley tại giường -> tự kích hoạt KDIGO AKI khi < 0.5 mL/kg/h."""
    return _run(ward_coordinator.record_bedside_vitals, ward, cid, body.model_dump(exclude_none=True), who)


@router.post("/patients/{cid}/feedback")
def record_clinician_feedback(
    cid: str,
    body: ClinicianFeedbackBody,
    who: Principal = Depends(current_principal),
):
    """Ghi nhận đánh giá 👍/👎 của nhân viên y tế vào ThinAIStore."""
    return _run(
        ward_coordinator.record_clinician_feedback,
        ward,
        cid,
        target_type=body.target_type,
        target_id=body.target_id,
        rating=body.rating,
        note=body.note,
        who=who,
    )


@router.post("/patients/{cid}/diagnosis")
def update_diagnosis(
    cid: str,
    body: UpdateDiagnosisBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Bác sĩ cập nhật chẩn đoán chính (HITL 1) và kích hoạt Reactive Cascade tái lập Y lệnh & Kế hoạch Điều dưỡng."""
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.update_diagnosis,
        cid,
        body.icd10,
        body.title,
        who,
        body.reason,
        body.comorbidities,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/tasks/{tid}/hold")
def hold_task(
    cid: str,
    tid: str,
    body: HoldTaskBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Điều dưỡng hoãn liều tại giường (HITL 3 - DoseHeld) & tự động phản hồi ngược lên Bác sĩ."""
    if not system_facade.is_feature_enabled("enable_mar_soft_hold"):
        raise HTTPException(status_code=403, detail="Tính năng hoãn cữ MAR đang tạm thời bị khóa bởi Kill Switch quản trị.")

    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.hold_nursing_task,
        cid,
        tid,
        body.reason,
        who,
        expected_safety_version=body.expected_safety_version,
    )


@router.post("/patients/{cid}/cls-event")
def post_cls_event(cid: str, body: CLSEventBody, who: Principal = Depends(current_principal)):
    """Tiếp nhận sự kiện Cận lâm sàng Tk và ủy quyền xử lý sang WardService."""
    return _run(
        ward.process_cls_event,
        cid,
        tier=body.tier,
        modality=body.modality,
        code=body.code,
        name=body.name,
        value=body.value,
        unit=body.unit or "",
        text_value=body.text_value,
        data_payload=body.data_payload,
        status=body.status,
        supersedes_fact_id=body.supersedes_fact_id,
        who=who,
    )


@router.post("/patients/{cid}/discharge")
def discharge_patient(cid: str, who: Principal = Depends(current_principal)):
    """Xuất viện ca bệnh và kích hoạt thời hạn lưu trữ TTL 48h trên ThinAIStore."""
    return _run(ward.discharge_patient, cid)


@router.post("/patients/{cid}/transfer")
def transfer_department(
    cid: str,
    body: TransferDepartmentBody,
    who: Principal = Depends(current_principal),
):
    """Chuyển khoa nội bộ trong bệnh viện kèm SBAR & bàn giao MAR."""
    return _run(
        ward_coordinator.transfer_department,
        ward,
        cid,
        to_department=body.to_department,
        reason=body.reason,
        who=who,
    )


@router.post("/reset")
def reset():
    """Khôi phục dữ liệu minh họa gốc (chỉ trạng thái trong bộ nhớ; Event Store vẫn giữ nguyên)."""
    ward.reset(log=True)
    return {"ok": True}


@router.get("/governance/kill-switches")
def get_kill_switches(who: Principal = Depends(current_principal)):
    """Tra cứu trạng thái toàn bộ công tắc ngắt an toàn và nhật ký kiểm toán."""
    return JSONResponse(system_facade.get_kill_switches(), headers=NO_STORE)


@router.post("/governance/kill-switches/{feature_name}")
def update_kill_switch(
    feature_name: str,
    body: KillSwitchUpdateBody,
    who: Principal = Depends(current_principal),
):
    """Cập nhật trạng thái một công tắc ngắt an toàn (chỉ Bác sĩ / Admin có thẩm quyền)."""
    if who.role not in ("doctor_order", "supervisor", "admin"):
        raise HTTPException(status_code=403, detail="Chỉ Bác sĩ điều trị / Quản trị viên mới được phép thay đổi Kill Switch.")
    try:
        changed = system_facade.set_kill_switch(
            feature_name=feature_name,
            enabled=body.enabled,
            updated_by=f"{who.role}:{who.user_id}",
            reason=body.reason or "Governance operational update",
        )
        return JSONResponse({
            "ok": True,
            "feature_name": feature_name,
            "enabled": body.enabled,
            "changed": changed,
        }, headers=NO_STORE)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
