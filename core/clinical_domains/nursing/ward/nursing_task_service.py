"""
Ward Nursing Task & MAR Synchronization Helper.
Tách logic tác vụ điều dưỡng tại giường (5 Đúng, Double-Check IPSG 3, DoseHeld & đồng bộ MAR) khỏi WardService.
"""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Callable, Optional, Union

from core.clinical_domains.nursing.ward import orders
from core.clinical_domains.nursing.ward.orders import OrderError
from core.domain.ports import Principal

logger = logging.getLogger("WardNursingTaskService")


def _sync_mar_entry(
    repo: Any,
    enc_id: str,
    admin_id: str,
    target: dict,
    *,
    status: str,
    dose_given: str,
    user_id: str,
    valid_time: str,
    reason_not_given: Optional[str] = None,
) -> None:
    try:
        from core.domain.encounter import MedicationAdministration

        enc = repo.get_by_id(enc_id)
        if not enc:
            return
        mar_entry = MedicationAdministration(
            administration_id=admin_id,
            order_id=str(target.get("order_id") or target.get("task_id", "ord-unknown")),
            item_name=str(target.get("medication_name") or target.get("title") or target.get("description", "Thuốc")),
            route=str(target.get("route", "oral")),
            dose_given=dose_given,
            status=status,
            reason_not_given=reason_not_given,
            administered_by=user_id,
            valid_time=valid_time,
        )
        mar_list = list(getattr(enc, "medication_administrations", []) or [])
        mar_list.append(mar_entry)
        repo.save(enc.model_copy(update={"medication_administrations": mar_list}))
    except Exception as e:
        logger.debug("Failed saving medication administration on task execution: %s", e)


def complete_nursing_task(
    *,
    cid: str,
    task_id: str,
    who: Union[Principal, str],
    tasks: list[dict],
    store: Any,
    audit_fn: Callable[..., None],
    cases: dict[str, dict],
    repo: Any,
    five_rights: Optional[dict] = None,
    second_nurse_id: Optional[str] = None,
    dual_sign_enforced: bool = False,
) -> dict:
    who_p = orders._coerce_principal(who)
    target = next((t for t in tasks if t["task_id"] == task_id), None)
    if not target:
        raise OrderError(f"Không tìm thấy nhiệm vụ {task_id}", 404)
    if target.get("lock_reason"):
        raise OrderError(f"Nhiệm vụ đang bị khóa an toàn: {target['lock_reason']}", 400)
    if dual_sign_enforced and target.get("requires_double_check") and not second_nurse_id:
        raise OrderError("Thuốc nguy cơ cao (JCI IPSG 3) bắt buộc phải có chữ ký đối kiểm độc lập của điều dưỡng thứ 2", 400)
    if five_rights:
        req_keys = ("right_patient", "right_drug", "right_dose", "right_route", "right_time")
        if not all(five_rights.get(k) is True for k in req_keys):
            raise OrderError("Quy tắc 5 Đúng (JCI IPSG 1) chưa được xác nhận đầy đủ", 400)
        five_rights["verified_at"] = datetime.now().isoformat()
        if second_nurse_id:
            five_rights["second_nurse_id"] = second_nurse_id
        target["five_rights"] = five_rights

    target["status"] = "COMPLETED"
    target["executed_by"] = who_p.user_id
    target["executed_at"] = datetime.now().isoformat()
    if second_nurse_id:
        target["double_check_nurse_id"] = second_nurse_id

    store.save_tasks(cid, tasks)
    audit_fn("nursing_task.completed", cid, who_p, {
        "taskId": task_id,
        "taskType": target.get("task_type"),
        "doubleCheck": bool(second_nurse_id),
    })

    enc_id = cases.get(cid, {}).get("encounterId") or cid
    _sync_mar_entry(
        repo,
        enc_id,
        f"mar-{task_id[:12]}",
        target,
        status="completed",
        dose_given=str(target.get("dose", "")),
        user_id=who_p.user_id,
        valid_time=target["executed_at"],
    )
    return target


def hold_nursing_task(
    *,
    cid: str,
    task_id: str,
    reason: str,
    who: Union[Principal, str],
    tasks: list[dict],
    store: Any,
    audit_fn: Callable[..., None],
    cases: dict[str, dict],
    requests_map: dict[str, list[dict]],
    repo: Any,
) -> dict:
    who_p = orders._coerce_principal(who)
    target = next((t for t in tasks if t["task_id"] == task_id), None)
    if not target:
        raise OrderError(f"Không tìm thấy nhiệm vụ {task_id}", 404)

    now_str = datetime.now().isoformat()
    target["status"] = "HELD"
    target["held_reason"] = reason
    target["executed_by"] = who_p.user_id
    target["executed_at"] = now_str

    reason_lower = (reason or "").lower()
    c = cases[cid]
    if any(k in reason_lower for k in ("nôn", "non", "khong uong", "không uống", "npo", "chảy máu", "sặc")):
        c["oral_tolerance"] = False
        c["held_medication_alert"] = f"Điều dưỡng hoãn liều {target.get('title')}: {reason}"
        requests_map[cid].append({
            "id": f"R{len(requests_map[cid]) + 1}",
            "text": f"BN không dung nạp đường uống ({reason}). Đề xuất Bác sĩ chuyển thuốc sang đường tiêm tĩnh mạch (PO-to-IV).",
            "status": "open",
            "at": now_str,
            "lineId": target.get("order_id"),
            "authority": {"role": "nurse", "matched": "intolerant_oral"},
        })

    store.save_tasks(cid, tasks)
    audit_fn("nursing_task.held", cid, who_p, {
        "taskId": task_id,
        "reason": reason,
        "oralTolerance": c.get("oral_tolerance", True),
    })

    enc_id = cases.get(cid, {}).get("encounterId") or cid
    _sync_mar_entry(
        repo,
        enc_id,
        f"mar-held-{task_id[:12]}",
        target,
        status="held",
        dose_given="0",
        user_id=who_p.user_id,
        valid_time=now_str,
        reason_not_given=reason,
    )
    return target

