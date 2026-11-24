"""API khoa phòng theo người bệnh: /api/v1/ward/* (PRD F2–F7, dữ liệu minh họa).

Mọi route cần token Bearer đã ký. Danh tính và vai người thao tác lấy từ token (current_principal),
không lấy từ body/query; core kiểm quyền theo vai và tách bạch ba người xác nhận trên từng dòng.
"""
from typing import Any, Dict, Literal, Optional
import time

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import current_principal
from core.clinical_domains.nursing.ward.orders import OrderError
from core.clinical_domains.nursing.ward.service import ward
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/ward", tags=["ward"], dependencies=[Depends(current_principal)])
Role = Literal["doctor_order", "doctor_drug", "nurse", "doctor", "pharmacist"]
NO_STORE = {"Cache-Control": "no-store"}

_IDEMPOTENCY_CACHE: dict[str, tuple[float, Any]] = {}
_IDEMPOTENCY_TTL_SECONDS = 300.0


def _check_idempotency(key: Optional[str]) -> Optional[Any]:
    if not key:
        return None
    now = time.time()
    expired = [k for k, (ts, _) in _IDEMPOTENCY_CACHE.items() if now - ts > _IDEMPOTENCY_TTL_SECONDS]
    for k in expired:
        _IDEMPOTENCY_CACHE.pop(k, None)
    if key in _IDEMPOTENCY_CACHE:
        return _IDEMPOTENCY_CACHE[key][1]
    return None


def _store_idempotency(key: Optional[str], data: Any) -> None:
    if key:
        _IDEMPOTENCY_CACHE[key] = (time.time(), data)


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
    CLSEventBody,
    ClassifyBody,
    CompleteTaskBody,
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
def add_line(
    cid: str,
    body: AddBody,
    who: Principal = Depends(current_principal),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    return _run_with_lock(
        cid,
        body.expected_version,
        idempotency_key,
        ward.act,
        cid,
        "add",
        who,
        fields=body.line.model_dump(),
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
        expected_safety_version=body.expected_safety_version,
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
    from core.infrastructure.governance.kill_switch import kill_switch
    if not kill_switch.is_enabled("enable_mar_soft_hold"):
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
    """
    Tiếp nhận sự kiện Cận lâm sàng Tk (TurnEngine):
    - Đánh giá phân cấp thẩm quyền Tier A (LIS/RIS) hoặc Tier C (AI Model).
    - Thực thi ClinicalTurnEngine.process_cls_event() kích hoạt phanh an toàn hoặc chuyển hướng ngoại khoa.
    - Đồng bộ ngược Encounter + Orders sang WardService và patients.db.
    """
    import uuid
    from core.agents.turn_engine import ClinicalTurnEngine, CLSEvent

    actual_cid = ward.cases.get(cid, {}).get("encounterId") or cid
    repo = ward._repo
    enc = repo.get_by_id(actual_cid)
    if not enc:
        from core.domain.encounter import Encounter, ClinicalDiagnosis
        case_rec = ward.record(cid)
        enc = Encounter(
            encounter_id=actual_cid,
            patient_id=actual_cid,
            patient_name=case_rec.get("name", "Bệnh nhân"),
            age=case_rec.get("age", 60),
            primary_diagnosis=ClinicalDiagnosis(
                icd10=case_rec.get("primaryIcd10", "J18.9"),
                title=case_rec.get("primaryDiagnosis", "Viêm phổi"),
            ),
        )

    evt = CLSEvent(
        event_id=f"EVT-{cid[:8]}-{uuid.uuid4().hex[:6]}",
        encounter_id=actual_cid,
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
    )

    engine = ClinicalTurnEngine(thin_ai_store=ward._ai_store)
    result = engine.process_cls_event(enc, evt)

    # Đồng bộ các đề xuất thay đổi y lệnh (nếu có) vào ward sheet
    if result.status in ("SUCCESS_COMMITTED", "PENDING_CLINICIAN_CONFIRM"):
        for o in result.order_diffs:
            try:
                ward.act(
                    cid,
                    "add",
                    who,
                    fields={
                        "kind": "drug",
                        "drug": getattr(o, "drug_name", getattr(o, "drug", "")),
                        "dose": "",
                        "route": "",
                        "frequency": "",
                        "duration": "",
                        "text": "",
                        "reason": f"Đề xuất từ CLS {body.name}: {o.reason}",
                    },
                )
            except (OSError, RuntimeError, ValueError) as exc:
                logger.warning("ThinAIStore write skipped during CLS event: %s", exc)

        # Áp dụng các chỉ thị Soft-Hold tự động trên MAR của Điều dưỡng
        for m_diff in getattr(result, "nursing_mar_diffs", []):
            if m_diff.instruction_type == "AUTO_HOLD_DOSE" and m_diff.drug_name:
                for t in ward.tasks.get(cid, []):
                    if (
                        t.get("status") in ("pending", "in_progress")
                        and m_diff.drug_name.lower() in (t.get("label") or "").lower()
                    ):
                        t["status"] = "held"
                        t["note"] = f"SOFT-HOLD CLS: {m_diff.reason}"

        ward.cases.setdefault(cid, {}).setdefault("events", []).append({
            "type": "cls_event_processed",
            "tier": body.tier,
            "status": result.status,
            "code": body.code,
            "name": body.name,
            "processed_at": result.processed_at,
        })

    return JSONResponse(result.model_dump(), headers=NO_STORE)


@router.post("/patients/{cid}/discharge")
def discharge_patient(cid: str, who: Principal = Depends(current_principal)):
    """
    Xuất viện ca bệnh:
    - Đánh dấu xuất viện trên WardService.
    - Kích hoạt thời hạn lưu trữ TTL 48h trên ThinAIStore (set_encounter_discharged).
    """
    from datetime import datetime, timezone
    actual_cid = ward.cases.get(cid, {}).get("encounterId") or cid
    now_iso = datetime.now(timezone.utc).isoformat()
    if cid in ward.cases:
        ward.cases[cid]["dischargedAt"] = now_iso

    ttl_count = 0
    if ward._ai_store:
        try:
            ttl_count = ward._ai_store.set_encounter_discharged(actual_cid, ttl_hours=48)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("ThinAIStore TTL update skipped on discharge: %s", exc)

    return JSONResponse({
        "ok": True,
        "encounter_id": actual_cid,
        "discharged_at": now_iso,
        "proposals_ttl_activated": ttl_count,
        "ttl_hours": 48,
    }, headers=NO_STORE)


@router.post("/reset")
def reset():
    """Khôi phục dữ liệu minh họa gốc (chỉ trạng thái trong bộ nhớ; Event Store vẫn giữ nguyên)."""
    ward.reset(log=True)
    return {"ok": True}


@router.get("/governance/kill-switches")
def get_kill_switches(who: Principal = Depends(current_principal)):
    """Tra cứu trạng thái toàn bộ công tắc ngắt an toàn và nhật ký kiểm toán."""
    from core.infrastructure.governance.kill_switch import kill_switch
    return JSONResponse({
        "switches": kill_switch.get_all_switches(),
        "audit_trail": kill_switch.get_audit_trail(),
    }, headers=NO_STORE)


@router.post("/governance/kill-switches/{feature_name}")
def update_kill_switch(
    feature_name: str,
    body: KillSwitchUpdateBody,
    who: Principal = Depends(current_principal),
):
    """Cập nhật trạng thái một công tắc ngắt an toàn (chỉ Bác sĩ / Admin có thẩm quyền)."""
    from core.infrastructure.governance.kill_switch import kill_switch
    try:
        changed = kill_switch.set_switch(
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
