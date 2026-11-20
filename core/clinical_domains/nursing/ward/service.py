"""Trạng thái khoa phòng trong bộ nhớ (bản demo): hồ sơ ca minh họa, phiếu y lệnh, kế hoạch điều dưỡng, đề nghị.

Khởi động lại backend là về dữ liệu gốc. Mọi thao tác ghi một DomainEvent chỉ ghi thêm (Bất biến 5);
payload chỉ chứa mã, số đếm, trạng thái: không chứa góp ý, lý do sửa hay nội dung tự viết.
Văn bản tự do (góp ý, lý do, đầu mục tự viết) được ẩn định danh bằng scrub() trước khi giữ lại.
"""
import copy
import threading

from core.domain.events import Actor, DomainEvent, Provenance
from core.domain.ports import Principal
from core.infrastructure.events.store import event_store
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.clinical_domains.nursing.assistant.knowledge import UNAPPROVED

from . import knowledge as kb
from . import nursing, orders
from .cases import VITALS, VITALS_SOURCE, load_cases
from .orders import ROLES, OrderError, now

ACTOR_ROLE = {"doctor_order": "attending_physician", "doctor_drug": "drug_reviewing_physician", "nurse": "charge_nurse"}
SYSTEM = Principal(user_id="system", role="system")


def clean(text: str, limit: int = 1000) -> str:
    return pii_redactor.scrub(str(text or "").strip()[:limit]).text


class WardService:
    def __init__(self, cases: list[dict] | None = None):
        self._seed = cases if cases is not None else list(load_cases())
        self._lock = threading.RLock()
        self.reset()

    def reset(self, log: bool = False) -> None:
        with self._lock:
            if log:  # Event Store chỉ ghi thêm: đánh dấu mốc khôi phục để lịch sử từng ca không bị hiểu nhầm
                for cid in getattr(self, "cases", {}):
                    self._audit("case.demo_reset", cid, SYSTEM, {}, aggregate="CaseRecord")
            self.cases = {c["id"]: copy.deepcopy(c) for c in self._seed}
            self.sheets = {cid: orders.build_draft(c) for cid, c in self.cases.items()}
            self.plans: dict[str, dict | None] = {cid: None for cid in self.cases}
            self.requests: dict[str, list[dict]] = {cid: [] for cid in self.cases}
            self.plan_comments: dict[str, list[dict]] = {cid: [] for cid in self.cases}

    # ------------------------------------------------------------ đọc
    def case(self, cid: str) -> dict:
        c = self.cases.get(cid)
        if not c:
            raise OrderError("Không có ca này", 404)
        return c

    def list_cases(self) -> list[dict]:
        out = []
        for cid, c in self.cases.items():
            sheet = self.sheets[cid]
            out.append({**self._head(c), "orders": orders.summary(sheet), "mode": sheet["mode"],
                        "plan": "saved" if self.plans[cid] else "none",
                        "openRequests": sum(r["status"] == "open" for r in self.requests[cid])})
        return out

    def _head(self, c: dict) -> dict:
        icd = kb.icd10()
        # Chẩn đoán ngoài danh mục ICD-10 của kho tri thức: hiện tên trong hồ sơ, gắn known=False để giao diện báo rõ
        dx = [{"icd10": d["icd10"], "primary": d.get("primary", False),
               "title": icd[d["icd10"]]["title"] if d["icd10"] in icd else (d.get("dataTitle") or d["icd10"]), "known": d["icd10"] in icd}
              for d in c["diagnoses"]]
        return {"id": c["id"], "patientId": c.get("patientId", ""), "label": c["label"], "room": c["room"], "bed": c["bed"],
                "sex": c["sex"], "age": c["age"], "treatmentDay": c["treatmentDay"], "admittedAt": c["admittedAt"],
                "dischargedAt": c.get("dischargedAt"), "allergies": c["allergies"], "diagnoses": dx}

    def record(self, cid: str) -> dict:
        c = self.case(cid)
        ranges = kb.lab_ranges()
        labs = []
        for loinc, value in c["labs"].items():
            r = ranges.get(loinc, {})
            meta = (c.get("labMeta") or {}).get(loinc, {})
            lo, hi = r.get("normal_min"), r.get("normal_max")
            prev = (c.get("previousLabs") or {}).get(loinc)
            flag = "high" if hi is not None and value > hi else "low" if lo is not None and value < lo else "normal"
            labs.append({"loinc": loinc, "name": r.get("display") or meta.get("name", loinc), "value": value, "unit": r.get("unit") or meta.get("unit", ""),
                         "min": lo, "max": hi, "flag": flag, "previous": prev, "note": r.get("clinical_interpretation", "")})
        vitals = [{"key": v["key"], "label": v["label"], "value": c["vitals"][v["key"]], "unit": v["unit"], "ref": v["ref"],
                   "flag": "abnormal" if v["bad"](c["vitals"][v["key"]]) else "normal"} for v in VITALS if v["key"] in c["vitals"]]
        sheet = self.sheets[cid]
        ids = {VITALS_SOURCE, *(i for a in sheet["assessment"].values() for i in a.get("sources", []))}
        return {**self._head(c), "sources": {i: kb.source_brief(i) for i in sorted(ids)}, "chiefComplaint": c["chiefComplaint"], "history": c["history"], "homeMeds": c["homeMeds"],
                "nursing": {k: v for k, v in (c.get("nursing") or {}).items() if k != "notes"},
                "vitals": vitals, "vitalsSource": VITALS_SOURCE, "labs": labs, "labsSource": "lab_reference_ranges.yaml (LOINC)",
                "assessment": sheet["assessment"]}

    # ------------------------------------------------------------ lịch sử thao tác (PRD F10)
    AGGREGATES = ("CaseRecord", "OrderSheet", "CarePlan")

    def viewed(self, cid: str, who: Principal) -> None:
        """Ghi nhận một lượt mở hồ sơ (ai, lúc nào). Không ghi nội dung đã xem."""
        self.case(cid)
        self._audit("case_record.viewed", cid, who, {}, aggregate="CaseRecord")

    def activity(self, cid: str, limit: int = 200) -> list[dict]:
        """Chuỗi sự kiện của một ca, mới nhất trước. Payload sự kiện chỉ có mã, số đếm, trạng thái (không có văn bản tự do)."""
        self.case(cid)
        evs = [e for a in self.AGGREGATES for e in event_store.get_by_aggregate(f"{a.lower()}-{cid}")]
        evs.sort(key=lambda e: e.occurred_at, reverse=True)
        return [{"id": e.event_id, "at": e.occurred_at.isoformat(), "type": e.event_type, "aggregate": e.aggregate_type,
                 "actorRole": e.actor.role, "payload": {k: v for k, v in e.payload.items() if k != "caseId"}}
                for e in evs[:limit]]

    def sheet(self, cid: str) -> dict:
        self.case(cid)
        s = self.sheets[cid]
        return {**s, "summary": orders.summary(s), "requests": self.requests[cid], "sources": self._sources(s)}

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

    # ------------------------------------------------------------ y lệnh
    def _audit(self, event_type: str, cid: str, who: Principal, payload: dict, aggregate: str = "OrderSheet", source_ids: list[str] | None = None) -> None:
        event_store.append(DomainEvent(
            event_type=event_type, aggregate_id=f"{aggregate.lower()}-{cid}", aggregate_type=aggregate,
            actor=Actor(user_id=who.user_id, role=ACTOR_ROLE.get(who.role, "system")),
            payload={"caseId": cid, **payload}, provenance=Provenance(agent_id="ward.order_drafter", source_ids=source_ids or []),
        ))

    def _after(self, cid: str, before: str) -> None:
        s = self.sheets[cid]
        if before != "official" and s["status"] == "official":
            self._audit("orders.official", cid, SYSTEM, {"version": s["version"], "lines": len(orders.active(s))})
        elif before == "official" and s["status"] != "official":
            self._audit("orders.reopened", cid, SYSTEM, {"version": s["version"]})

    def act(self, cid: str, action: str, who: Principal, line_id: str | None = None, **kw) -> dict:
        with self._lock:
            c, s = self.case(cid), self.sheets[cid]
            before = s["status"]
            if action == "edit":
                changes = {k: clean(v, 300) for k, v in (kw.get("changes") or {}).items() if isinstance(v, str)}
                ln = orders.edit_line(s, c, line_id, who, changes, clean(kw.get("reason", ""), 500))
                self._audit("order_line.edited", cid, who, {"lineId": ln["id"], "rev": ln["rev"], "fields": sorted(ln["history"][-1]["changes"]),
                                                             "safety": ln["safety"]["status"]})
            elif action == "add":
                fields = {k: clean(v, 300) for k, v in (kw.get("fields") or {}).items() if isinstance(v, str)}
                ln = orders.add_line(s, c, who, fields, origin=kw.get("origin", "doctor"))
                self._audit("order_line.added", cid, who, {"lineId": ln["id"], "kind": ln["kind"], "origin": ln["origin"], "safety": ln["safety"]["status"]})
            elif action == "remove":
                ln = orders.remove_line(s, c, line_id, who, clean(kw.get("reason", ""), 500))
                self._audit("order_line.removed", cid, who, {"lineId": ln["id"]})
            elif action == "confirm":
                ln = orders.confirm(s, line_id, who, bool(kw.get("value", True)))
                self._audit("order_line.confirmed" if kw.get("value", True) else "order_line.unconfirmed", cid, who,
                            {"lineId": ln["id"], "rev": ln["rev"]})
            elif action == "comment":
                ln = orders.comment(s, line_id, who, clean(kw.get("text", "")))
                self._audit("order_line.commented", cid, who, {"lineId": ln["id"], "rev": ln["rev"], "n": ln["comments"][-1]["n"]})
            else:
                raise OrderError("Thao tác không hợp lệ")
            self._after(cid, before)
            return self.sheet(cid)

    def export_fhir(self, cid: str, who: Principal) -> dict:
        with self._lock:
            bundle = orders.to_fhir(self.sheets[cid], self.case(cid))
            self._audit("orders.exported", cid, who, {"format": "fhir", "version": self.sheets[cid]["version"], "entries": len(bundle["entry"])})
            return bundle

    def mark_printed(self, cid: str, who: Principal) -> None:
        s = self.sheets[cid]
        if s["status"] != "official":
            raise OrderError("Chỉ in được khi y lệnh đã chính thức")
        self._audit("orders.exported", cid, who, {"format": "print", "version": s["version"]})

    # ------------------------------------------------------------ kế hoạch điều dưỡng
    def careplan(self, cid: str) -> dict:
        c, s = self.case(cid), self.sheets[cid]
        locked = s["status"] != "official"
        plan = self.plans[cid]
        reason = ""
        if locked:
            reason = ("Y lệnh đã thay đổi sau khi chốt, chưa đủ ba xác nhận. Kế hoạch tạm khóa." if s["wasOfficial"]
                      else "Kế hoạch điều dưỡng mở khi y lệnh chính thức (mọi dòng đủ ba xác nhận).")
        return {"locked": locked, "lockReason": reason, "plan": plan, "stale": bool(plan and plan["orderVersion"] != s["version"]),
                "suggestions": None if locked else nursing.suggestions(c, s), "requests": self.requests[cid],
                "comments": self.plan_comments[cid], "approval": UNAPPROVED}

    def save_plan(self, cid: str, who: Principal, payload: dict) -> dict:
        with self._lock:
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
            for text in moved:
                self._request(cid, who, text)
            self._audit("care_plan.saved", cid, who, {"version": plan["version"], "diagnoses": [d["code"] for d in plan["diagnoses"]],
                                                       "custom": len(plan["custom"]), "movedToRequests": len(moved)},
                        aggregate="CarePlan", source_ids=nursing.SRC_NNN)
            return {**self.careplan(cid), "moved": moved}

    def classify(self, text: str) -> dict:
        return nursing.authority(clean(text, 300))

    def comment_plan(self, cid: str, who: Principal, text: str) -> dict:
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

    # ------------------------------------------------------------ đề nghị điều dưỡng → bác sĩ
    def _request(self, cid: str, who: Principal, text: str) -> dict:
        reqs = self.requests[cid]
        r = {"id": f"R{len(reqs) + 1}", "text": text, "status": "open", "at": now(), "lineId": None, "authority": nursing.authority(text)}
        reqs.append(r)
        self._audit("nursing_request.created", cid, who, {"requestId": r["id"], "matched": r["authority"]["matched"]}, aggregate="CarePlan")
        return r

    def add_request(self, cid: str, who: Principal, text: str) -> dict:
        with self._lock:
            self.case(cid)
            if who.role != "nurse":
                raise OrderError("Đề nghị chỉ định y khoa do điều dưỡng gửi", 403)
            t = clean(text, 300)
            if not t:
                raise OrderError("Đề nghị trống")
            self._request(cid, who, t)
            return self.careplan(cid)

    def resolve_request(self, cid: str, rid: str, who: Principal, accept: bool) -> dict:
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
                ln = orders.add_line(self.sheets[cid], self.cases[cid], who,
                                     {"kind": "other", "text": r["text"], "reason": f"Đề nghị của điều dưỡng ({rid})"}, origin="nurse_request")
                r.update(status="accepted", lineId=ln["id"])
                self._after(cid, before)
            else:
                r["status"] = "dismissed"
            self._audit("nursing_request.resolved", cid, who, {"requestId": rid, "status": r["status"], "lineId": r["lineId"]}, aggregate="CarePlan")
            return self.sheet(cid)


ward = WardService()
ROLE_KEYS = ROLES
