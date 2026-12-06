"""Trạng thái khoa phòng trong bộ nhớ (bản demo): điều phối mỏng qua 3 Mixin chuyên trách."""
import copy
import logging
from pathlib import Path
import threading
from typing import Any, Optional, Union

logger = logging.getLogger(__name__)

from core.domain.events import Actor, DomainEvent, Provenance
from core.domain.ports import Principal
from core.infrastructure.events.store import event_store
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.clinical_domains.nursing.assistant.knowledge import UNAPPROVED
from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
from core.infrastructure.repositories.ward_state_store import WardStateStore

from . import knowledge as kb
from . import nursing, orders
from .cases import load_cases
from .cls_cascade import DiagnosisAndCLSCascadeMixin
from .exceptions_queue import PharmacistExceptionQueueMixin
from .orders import ROLES, OrderError, now
from .sync_and_orders import WardSyncAndOrdersMixin

ACTOR_ROLE = {
    "doctor_order": "attending_physician", "doctor_drug": "clinical_pharmacist", "nurse": "charge_nurse",
    "doctor": "attending_physician", "pharmacist": "clinical_pharmacist",
    "attending_physician": "attending_physician", "clinical_pharmacist": "clinical_pharmacist", "charge_nurse": "charge_nurse",
}
SYSTEM = Principal(user_id="system", role="system")


def clean(text: str, limit: int = 1000) -> str:
    return pii_redactor.scrub(str(text or "").strip()[:limit]).text


class WardService(WardSyncAndOrdersMixin, DiagnosisAndCLSCascadeMixin, PharmacistExceptionQueueMixin):
    """Dịch vụ khoa phòng nội trú (kết hợp Đồng bộ, CLS Cascade và Hàng đợi ngoại lệ)."""

    _SYSTEM = SYSTEM
    AGGREGATES = ("CaseRecord", "OrderSheet", "CarePlan")

    def __init__(
        self,
        cases: list[dict] | None = None,
        store: Optional[WardStateStore] = None,
        encounter_repo: Optional[Any] = None,
        thin_ai_store: Optional[Any] = None,
    ):
        self._default_seed = cases if cases is not None else list(load_cases())
        self._seed = list(self._default_seed)
        self._lock = threading.RLock()
        self.store = store or WardStateStore()
        self.encounter_repo = encounter_repo
        self.thin_ai_store = thin_ai_store
        self.scheduler = NursingTaskScheduler()
        self._brief_cache: dict[str, tuple[tuple, dict]] = {}
        self._evidence_cache: dict[str, tuple[tuple, dict]] = {}
        self._careplan_suggestions_cache: dict[str, tuple[tuple, dict]] = {}
        self.reset()

    @property
    def _repo(self):
        if self.encounter_repo is None:
            from core.infrastructure.repositories import encounter_repository
            return encounter_repository
        return self.encounter_repo

    @property
    def _ai_store(self):
        if self.thin_ai_store is None:
            try:
                from core.infrastructure.repositories.thin_ai_store import ThinAIStore
                db_p = Path(__file__).resolve().parents[4] / "data" / "ai_state" / "thin_ai_state.db"
                if db_p.exists():
                    self.thin_ai_store = ThinAIStore(db_p)
            except Exception as e:
                logger.debug("Failed initializing ThinAIStore in WardService: %s", e)
        return self.thin_ai_store

    def reset(self, log: bool = False) -> None:
        with self._lock:
            if log:
                for cid in getattr(self, "cases", {}):
                    self._audit("case.demo_reset", cid, SYSTEM, {}, aggregate="CaseRecord")
            self.cases = {c["id"]: copy.deepcopy(c) for c in self._seed}
            self.sheets = {cid: orders.build_draft(c) for cid, c in self.cases.items()}
            self.plans: dict[str, dict | None] = {cid: None for cid in self.cases}
            self.requests: dict[str, list[dict]] = {cid: [] for cid in self.cases}
            self.plan_comments: dict[str, list[dict]] = {cid: [] for cid in self.cases}
            self.tasks: dict[str, list[dict]] = {cid: [] for cid in self.cases}
            self.exception_reviews: dict[str, dict] = {}
            self._brief_cache.clear()
            self._evidence_cache.clear()
            self._careplan_suggestions_cache.clear()
            if hasattr(self, "store") and self.store:
                self.store.clear_tasks()

    def _resolve_cid(self, cid: str) -> str:
        if cid in self.cases:
            return cid
        for k, v in self.cases.items():
            if v.get("encounterId") == cid:
                return k
        return cid

    def case(self, cid: str) -> dict:
        actual_cid = self._resolve_cid(cid)
        c = self.cases.get(actual_cid)
        if not c:
            try:
                enc = self._repo.get_by_id(actual_cid)
                if not enc:
                    raise OrderError("Không có ca này", 404)
                c = self._sync_case_from_encounter(enc, actual_cid)
                self.cases[actual_cid] = c
                self.sheets.setdefault(actual_cid, orders.build_draft(c))
                self.plans.setdefault(actual_cid, None)
                self.requests.setdefault(actual_cid, [])
                self.plan_comments.setdefault(actual_cid, [])
                self.tasks.setdefault(actual_cid, [])
            except OrderError:
                raise
            except Exception:
                raise OrderError("Không có ca này", 404)
        else:
            enc_id = c.get("encounterId") or c.get("id")
            if enc_id:
                try:
                    enc = self._repo.get_by_id(enc_id)
                    if enc:
                        self._update_case_with_encounter(c, enc)
                except Exception as e:
                    logger.debug("Failed updating case with encounter: %s", e)
        return c

    def viewed(self, cid: str, who: Principal) -> None:
        cid = self._resolve_cid(cid)
        self.case(cid)
        self._audit("case_record.viewed", cid, who, {}, aggregate="CaseRecord")

    def activity(self, cid: str, limit: int = 200) -> list[dict]:
        cid = self._resolve_cid(cid)
        self.case(cid)
        evs = [e for a in self.AGGREGATES for e in event_store.get_by_aggregate(f"{a.lower()}-{cid}")]
        evs.sort(key=lambda e: e.occurred_at, reverse=True)
        return [
            {"id": e.event_id, "at": e.occurred_at.isoformat(), "type": e.event_type, "aggregate": e.aggregate_type,
             "actorRole": e.actor.role, "payload": {k: v for k, v in e.payload.items() if k != "caseId"}}
            for e in evs[:limit]
        ]

    def sheet(self, cid: str) -> dict:
        cid = self._resolve_cid(cid)
        c, s = self.case(cid), self.sheets[cid]
        return {
            **s, "summary": orders.summary(s), "requests": self.requests[cid], "sources": self._sources(s),
            "evidenceBundle": self._build_evidence_bundle(c, s), "audit_sha256": self._compute_audit_sha256(c, s),
        }

    def _sources(self, sheet: dict) -> dict:
        ids: set[str] = set()
        for ln in sheet["lines"]:
            ids.update(ln["sources"])
            for f in ln["safety"]["findings"]:
                ids.update(f["sources"])
            for n in ln["safety"]["nurseNotes"] + ln["notes"]:
                ids.update(n["sources"])
        for a in sheet["assessment"].values():
            ids.update(a.get("sources", []))
        if sheet["pathway"]:
            ids.update(sheet["pathway"]["sources"])
        return {i: kb.source_brief(i) for i in sorted(ids)}

    def _audit(self, event_type: str, cid: str, who: Principal, payload: dict, aggregate: str = "OrderSheet", source_ids: list[str] | None = None) -> None:
        event_store.append(DomainEvent(
            event_type=event_type, aggregate_id=f"{aggregate.lower()}-{cid}", aggregate_type=aggregate,
            actor=Actor(user_id=who.user_id, role=ACTOR_ROLE.get(who.role, "system")),
            payload={"caseId": cid, **payload}, provenance=Provenance(agent_id="ward.order_drafter", source_ids=source_ids or []),
        ))

    def act(self, cid: str, action: str, who: Union[Principal, str], line_id: str | None = None, **kw) -> dict:
        who = orders._coerce_principal(who)
        with self._lock:
            cid = self._resolve_cid(cid)
            c, s = self.case(cid), self.sheets[cid]
            before = s["status"]
            if action == "edit":
                changes = {k: clean(v, 300) for k, v in (kw.get("changes") or {}).items() if isinstance(v, str)}
                ln = orders.edit_line(s, c, line_id, who, changes, clean(kw.get("reason", ""), 500))
                self._audit("order_line.edited", cid, who, {"lineId": ln["id"], "rev": ln["rev"], "fields": sorted(ln["history"][-1]["changes"]), "safety": ln["safety"]["status"]})
            elif action == "add":
                fields = {k: clean(v, 300) for k, v in (kw.get("fields") or {}).items() if isinstance(v, str)}
                ln = orders.add_line(s, c, who, fields, origin=kw.get("origin", "doctor"))
                self._audit("order_line.added", cid, who, {"lineId": ln["id"], "kind": ln["kind"], "origin": ln["origin"], "safety": ln["safety"]["status"]})
            elif action == "remove":
                ln = orders.remove_line(s, c, line_id, who, clean(kw.get("reason", ""), 500))
                self._audit("order_line.removed", cid, who, {"lineId": ln["id"]})
            elif action == "confirm":
                ln = orders.confirm(s, line_id, who, bool(kw.get("value", True)))
                self._audit("order_line.confirmed" if kw.get("value", True) else "order_line.unconfirmed", cid, who, {"lineId": ln["id"], "rev": ln["rev"]})
            elif action == "comment":
                ln = orders.comment(s, line_id, who, clean(kw.get("text", "")))
                self._audit("order_line.commented", cid, who, {"lineId": ln["id"], "rev": ln["rev"], "n": ln["comments"][-1]["n"]})
            elif action == "override":
                rc = str(kw.get("reason_code", ""))
                ln = orders.override_hard_stop(s, line_id, who, reason_code=rc, note=clean(kw.get("note", ""), 500))
                self._audit("orders.override_hard_stop", cid, who, {"lineId": ln["id"], "reasonCode": rc, "safetyVersion": s.get("safety_version", 1), "version": s["version"]})
            else:
                raise OrderError("Thao tác không hợp lệ")
            self._after(cid, before)
            return self.sheet(cid)

    def stat_break_the_glass(self, cid: str, reason: str, who: Union[Principal, str]) -> dict:
        who = orders._coerce_principal(who)
        if who.role != "doctor_order":
            raise OrderError("Chỉ Bác sĩ điều trị mới được kích hoạt STAT Break-the-Glass", 403)
        safe_reason = clean(reason)
        if not safe_reason:
            raise OrderError("Bắt buộc ghi rõ lý do cấp cứu khi kích hoạt STAT Break-the-Glass", 400)
        with self._lock:
            cid = self._resolve_cid(cid)
            s = self.sheets[cid]
            before = s["status"]
            orders.execute_stat_break_the_glass(s, who.user_id, safe_reason)
            self._audit("orders.stat_break_the_glass", cid, who, {
                "reasonLength": len(safe_reason), "version": s["version"],
                "post_audit_tickets": len(s.get("post_audit_tickets", [])), "fullyConfirmed": orders.summary(s)["fullyConfirmed"],
            })
            self._after(cid, before)
            return self.sheet(cid)

    def override_hard_stop(self, cid: str, line_id: str, who: Union[Principal, str], reason_code: str, note: str = "") -> dict:
        who = orders._coerce_principal(who)
        if who.role not in ("doctor_order", "doctor", "attending_physician"):
            raise OrderError("Chỉ Bác sĩ điều trị mới có quyền thực hiện Structured Override chốt chặn an toàn", 403)
        with self._lock:
            cid = self._resolve_cid(cid)
            s = self.sheets[cid]
            before = s["status"]
            orders.override_hard_stop(s, line_id, who, reason_code=reason_code, note=clean(note, 500))
            self._audit("orders.override_hard_stop", cid, who, {
                "lineId": line_id, "reasonCode": reason_code, "safetyVersion": s.get("safety_version", 1), "version": s["version"],
            })
            self._after(cid, before)
            return self.sheet(cid)

    def export_fhir(self, cid: str, who: Union[Principal, str]) -> dict:
        who = orders._coerce_principal(who)
        cid = self._resolve_cid(cid)
        with self._lock:
            bundle = orders.to_fhir(self.sheets[cid], self.case(cid))
            self._audit("orders.exported", cid, who, {"format": "fhir", "version": self.sheets[cid]["version"], "entries": len(bundle["entry"])})
            return bundle

    def mark_printed(self, cid: str, who: Union[Principal, str]) -> str:
        who = orders._coerce_principal(who)
        cid = self._resolve_cid(cid)
        c, s = self.case(cid), self.sheets[cid]
        if s["status"] != "official":
            raise OrderError("Chỉ in được khi y lệnh đã chính thức")
        audit_sha = self._compute_audit_sha256(c, s)
        self._audit("orders.exported", cid, who, {"format": "print", "version": s["version"], "audit_sha256": audit_sha})
        if self._ai_store and hasattr(self._ai_store, "record_audit_event"):
            try:
                self._ai_store.record_audit_event(
                    tenant_id="vinmec-cp", encounter_id=c.get("encounterId") or cid,
                    actor_role=ACTOR_ROLE.get(who.role, who.role), action_type="PRINT_EXPORT", proposal_hash=audit_sha.lower(),
                )
            except (ValueError, RuntimeError, OSError) as exc:
                logger.debug("ThinAIStore print audit skipped: %s", exc)
        return audit_sha

    def careplan(self, cid: str) -> dict:
        cid = self._resolve_cid(cid)
        c, s = self.case(cid), self.sheets[cid]
        locked, plan = s["status"] != "official", self.plans[cid]
        reason = "" if not locked else (
            "Y lệnh đã thay đổi sau khi chốt, chưa đủ xác nhận bác sĩ, dược sĩ. Kế hoạch tạm khóa." if s["wasOfficial"]
            else "Kế hoạch điều dưỡng mở khi y lệnh chính thức (mọi dòng đủ xác nhận bác sĩ, dược sĩ)."
        )
        suggestions_data = None
        if not locked:
            sig = self._case_cache_sig(c, s)
            cached = self._careplan_suggestions_cache.get(cid)
            if cached and cached[0] == sig:
                suggestions_data = cached[1]
            else:
                suggestions_data = nursing.suggestions(c, s)
                self._careplan_suggestions_cache[cid] = (sig, suggestions_data)
        return {
            "locked": locked, "lockReason": reason, "plan": plan, "stale": bool(plan and plan["orderVersion"] != s["version"]),
            "suggestions": suggestions_data, "requests": self.requests[cid], "comments": self.plan_comments[cid], "approval": UNAPPROVED,
        }

    def save_plan(self, cid: str, who: Union[Principal, str], payload: dict) -> dict:
        who = orders._coerce_principal(who)
        with self._lock:
            cid = self._resolve_cid(cid)
            self.case(cid)
            if who.role != "nurse":
                raise OrderError("Chỉ điều dưỡng lập kế hoạch điều dưỡng; bác sĩ xem và góp ý", 403)
            if self.sheets[cid]["status"] != "official":
                raise OrderError("Kế hoạch đang khóa: y lệnh chưa chính thức")
            payload = {**payload, "custom": [clean(x, 300) for x in payload.get("custom", []) if isinstance(x, str)]}
            for it in payload.get("diagnoses", []):
                for n in it.get("nic", []):
                    n["acts"] = [clean(a, 300) for a in n.get("acts", []) if isinstance(a, str)]
            plan, moved = nursing.build_plan(payload)
            prev = self.plans[cid]
            plan.update(version=(prev["version"] + 1) if prev else 1, savedAt=now(), orderVersion=self.sheets[cid]["version"])
            self.plans[cid] = plan
            if self.store:
                self.store.save_plan(cid, plan)
            for text in moved:
                self._request(cid, who, text)
            self._audit("care_plan.saved", cid, who, {
                "version": plan["version"], "diagnoses": [d["code"] for d in plan["diagnoses"]],
                "custom": len(plan["custom"]), "movedToRequests": len(moved),
            }, aggregate="CarePlan", source_ids=nursing.SRC_NNN)
            return {**self.careplan(cid), "moved": moved}

    def classify(self, text: str) -> dict:
        return nursing.authority(clean(text, 300))

    def comment_plan(self, cid: str, who: Union[Principal, str], text: str) -> dict:
        who = orders._coerce_principal(who)
        with self._lock:
            self.case(cid)
            if who.role != "doctor_order":
                raise OrderError("Góp ý kế hoạch dành cho bác sĩ điều trị", 403)
            t = clean(text)
            if not t:
                raise OrderError("Góp ý trống")
            self.plan_comments[cid].append({"role": who.role, "text": t, "at": now(), "planVersion": (self.plans[cid] or {}).get("version")})
            self._audit("care_plan.commented", cid, who, {"n": len(self.plan_comments[cid])}, aggregate="CarePlan")
            return self.careplan(cid)

    def _request(self, cid: str, who: Principal, text: str) -> dict:
        reqs = self.requests[cid]
        r = {"id": f"R{len(reqs) + 1}", "text": text, "status": "open", "at": now(), "lineId": None, "authority": nursing.authority(text)}
        reqs.append(r)
        self._audit("nursing_request.created", cid, who, {"requestId": r["id"], "matched": r["authority"]["matched"]}, aggregate="CarePlan")
        return r

    def add_request(self, cid: str, who: Union[Principal, str], text: str) -> dict:
        who = orders._coerce_principal(who)
        with self._lock:
            self.case(cid)
            if who.role != "nurse":
                raise OrderError("Đề nghị chỉ định y khoa do điều dưỡng gửi", 403)
            t = clean(text, 300)
            if not t:
                raise OrderError("Đề nghị trống")
            self._request(cid, who, t)
            return self.careplan(cid)

    def resolve_request(self, cid: str, rid: str, who: Union[Principal, str], accept: bool) -> dict:
        who = orders._coerce_principal(who)
        with self._lock:
            self.case(cid)
            if who.role != "doctor_order":
                raise OrderError("Chỉ bác sĩ viết y lệnh xử lý đề nghị", 403)
            r = next((x for x in self.requests[cid] if x["id"] == rid), None)
            if not r:
                raise OrderError("Không có đề nghị này", 404)
            if r["status"] != "open":
                raise OrderError("Đề nghị đã được xử lý")
            if accept:
                before = self.sheets[cid]["status"]
                ln = orders.add_line(self.sheets[cid], self.cases[cid], who, {"kind": "other", "text": r["text"], "reason": f"Đề nghị của điều dưỡng ({rid})"}, origin="nurse_request")
                r.update(status="accepted", lineId=ln["id"])
                self._after(cid, before)
            else:
                r["status"] = "dismissed"
            self._audit("nursing_request.resolved", cid, who, {"requestId": rid, "status": r["status"], "lineId": r["lineId"]}, aggregate="CarePlan")
            return self.sheet(cid)

    def nursing_tasks(self, cid: str) -> list[dict]:
        with self._lock:
            cid = self._resolve_cid(cid)
            if not self.tasks.get(cid):
                persisted = self.store.load_tasks(cid)
                if persisted:
                    self.tasks[cid] = persisted
                else:
                    domain_tasks = self.scheduler.schedule_tasks(source=self.case(cid), sheet=self.sheet(cid))
                    self.tasks[cid] = [t.model_dump() for t in domain_tasks]
                    self.store.save_tasks(cid, self.tasks[cid])
            return self.tasks[cid]

    def complete_nursing_task(self, cid: str, task_id: str, who: Union[Principal, str], five_rights: Optional[dict] = None, second_nurse_id: Optional[str] = None, dual_sign_enforced: bool = False) -> dict:
        from core.clinical_domains.nursing.ward.nursing_task_service import complete_nursing_task
        with self._lock:
            cid = self._resolve_cid(cid)
            return complete_nursing_task(
                cid=cid, task_id=task_id, who=who, tasks=self.nursing_tasks(cid), store=self.store,
                audit_fn=self._audit, cases=self.cases, repo=self._repo,
                five_rights=five_rights, second_nurse_id=second_nurse_id, dual_sign_enforced=dual_sign_enforced,
            )

    def hold_nursing_task(self, cid: str, task_id: str, reason: str, who: Union[Principal, str]) -> dict:
        from core.clinical_domains.nursing.ward.nursing_task_service import hold_nursing_task
        with self._lock:
            cid = self._resolve_cid(cid)
            return hold_nursing_task(
                cid=cid, task_id=task_id, reason=reason, who=who, tasks=self.nursing_tasks(cid),
                store=self.store, audit_fn=self._audit, cases=self.cases, requests_map=self.requests, repo=self._repo,
            )


ward = WardService()
ROLE_KEYS = ROLES
