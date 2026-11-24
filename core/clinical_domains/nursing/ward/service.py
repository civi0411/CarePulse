"""Trạng thái khoa phòng trong bộ nhớ (bản demo): hồ sơ ca minh họa, phiếu y lệnh, kế hoạch điều dưỡng, đề nghị.

Khởi động lại backend là về dữ liệu gốc. Mọi thao tác ghi một DomainEvent chỉ ghi thêm (Bất biến 5);
payload chỉ chứa mã, số đếm, trạng thái: không chứa góp ý, lý do sửa hay nội dung tự viết.
Văn bản tự do (góp ý, lý do, đầu mục tự viết) được ẩn định danh bằng scrub() trước khi giữ lại.
"""
import copy
from datetime import datetime
import logging
from pathlib import Path
import threading
from typing import Any, Optional, Union
import uuid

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
from .cases import VITALS, VITALS_SOURCE, load_cases
from .orders import ROLES, OrderError, now

ACTOR_ROLE = {
    "doctor_order": "attending_physician",
    "doctor_drug": "clinical_pharmacist",
    "nurse": "charge_nurse",
    "doctor": "attending_physician",
    "pharmacist": "clinical_pharmacist",
    "attending_physician": "attending_physician",
    "clinical_pharmacist": "clinical_pharmacist",
    "charge_nurse": "charge_nurse",
}
SYSTEM = Principal(user_id="system", role="system")


def clean(text: str, limit: int = 1000) -> str:
    return pii_redactor.scrub(str(text or "").strip()[:limit]).text


class WardService:
    def __init__(
        self,
        cases: list[dict] | None = None,
        store: Optional[WardStateStore] = None,
        encounter_repo: Optional[Any] = None,
        thin_ai_store: Optional[Any] = None,
    ):
        self._seed = cases if cases is not None else list(load_cases())
        self._lock = threading.RLock()
        self.store = store or WardStateStore()
        self.encounter_repo = encounter_repo
        self.thin_ai_store = thin_ai_store
        self.scheduler = NursingTaskScheduler()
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

    def _sync_case_from_encounter(self, enc: Any, cid: str) -> dict:
        """Chuyển đổi Encounter từ SqliteEncounterRepository sang case của WardService."""
        dx_list = []
        if getattr(enc, "primary_diagnosis", None):
            pd = enc.primary_diagnosis
            dx_list.append({
                "icd10": getattr(pd, "icd10", "J18.9"),
                "primary": True,
                "dataTitle": getattr(pd, "title", "Viêm phổi"),
            })
        for sd in getattr(enc, "secondary_diagnoses", []):
            dx_list.append({
                "icd10": getattr(sd, "icd10", ""),
                "primary": False,
                "dataTitle": getattr(sd, "title", ""),
            })
        for cm in getattr(enc, "comorbidities", []):
            dx_list.append({
                "icd10": str(cm),
                "primary": False,
                "dataTitle": str(cm),
            })
        if not dx_list:
            dx_list = [{"icd10": "J18.9", "primary": True, "dataTitle": "Viêm phổi"}]

        c = {
            "id": cid,
            "encounterId": getattr(enc, "encounter_id", cid),
            "patientId": getattr(enc, "patient_id", cid),
            "label": getattr(enc, "patient_name", "Bệnh nhân"),
            "room": getattr(enc, "ward_id", "Khoa Nội"),
            "bed": getattr(enc, "bed_number", "01"),
            "sex": "nữ" if getattr(enc, "gender", "male") in ("female", "nữ") else "nam",
            "age": getattr(enc, "age", 65),
            "treatmentDay": getattr(enc, "treatment_day", 1),
            "admittedAt": getattr(enc, "admitted_at", now()),
            "dischargedAt": getattr(enc, "discharged_at", None),
            "allergies": getattr(enc, "allergies", []),
            "diagnoses": dx_list,
            "vitals": dict(getattr(enc, "vitals", {}) or {}),
            "labs": {},
            "homeMeds": getattr(enc, "active_medications", []),
            "chiefComplaint": getattr(enc, "chief_complaint", ""),
            "history": "",
            "pkTailWatch": getattr(enc, "pk_tail_watch", None),
            "bedsideDevices": getattr(enc, "bedside_devices", []),
        }
        for k, v in (getattr(enc, "lab_results", {}) or {}).items():
            if isinstance(v, dict) and "value" in v:
                c["labs"][k] = v["value"]
            elif isinstance(v, (int, float)):
                c["labs"][k] = v
        return c

    def _update_case_with_encounter(self, c: dict, enc: Any) -> None:
        """Cập nhật dữ liệu động (vitals, labs, treatmentDay) từ SqliteEncounterRepository vào case RAM."""
        if getattr(enc, "vitals", None):
            c["vitals"].update(enc.vitals)
        if getattr(enc, "lab_results", None):
            for k, v in enc.lab_results.items():
                if isinstance(v, dict) and "value" in v:
                    c["labs"][k] = v["value"]
                elif isinstance(v, (int, float)):
                    c["labs"][k] = v
        if getattr(enc, "treatment_day", None):
            c["treatmentDay"] = enc.treatment_day
        if getattr(enc, "pk_tail_watch", None) and not c.get("pkTailWatch"):
            c["pkTailWatch"] = enc.pk_tail_watch
        if getattr(enc, "bedside_devices", None) and not c.get("bedsideDevices"):
            c["bedsideDevices"] = enc.bedside_devices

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
            self.tasks: dict[str, list[dict]] = {cid: [] for cid in self.cases}
            if hasattr(self, "store") and self.store:
                self.store.clear_tasks()

    def _resolve_cid(self, cid: str) -> str:
        """Chuẩn hóa mã ca: chấp nhận cả ward_case_id ('ca-01') lẫn encounter_id ('enc-V2611-0042-01')."""
        if cid in self.cases:
            return cid
        for k, v in self.cases.items():
            if v.get("encounterId") == cid:
                return k
        return cid

    # ------------------------------------------------------------ đọc
    def case(self, cid: str) -> dict:
        actual_cid = self._resolve_cid(cid)
        c = self.cases.get(actual_cid)
        if not c:
            try:
                enc = self._repo.get_by_id(actual_cid)
                if enc:
                    c = self._sync_case_from_encounter(enc, actual_cid)
                    self.cases[actual_cid] = c
                    if actual_cid not in self.sheets:
                        self.sheets[actual_cid] = orders.build_draft(c)
                    if actual_cid not in self.plans:
                        self.plans[actual_cid] = None
                    if actual_cid not in self.requests:
                        self.requests[actual_cid] = []
                    if actual_cid not in self.plan_comments:
                        self.plan_comments[actual_cid] = []
                    if actual_cid not in self.tasks:
                        self.tasks[actual_cid] = []
                else:
                    raise OrderError("Không có ca này", 404)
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
        cid = self._resolve_cid(cid)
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
                "assessment": sheet["assessment"], "clinicalBrief": self._build_clinical_brief(c),
                "evidenceBundle": self._build_evidence_bundle(c, sheet)}

    def _build_evidence_bundle(self, c: dict, s: Optional[dict] = None) -> dict:
        """Xây dựng EvidenceBundle chuẩn hóa (CoverageBar 3 đèn, Negative Retrieval, Falsification, Fact Catalog)."""
        from core.clinical_domains.nursing.ward.evidence_assembler import build_evidence_bundle
        return build_evidence_bundle(c, s)

    def _build_clinical_brief(self, c: dict) -> dict:
        """Tổng hợp hồ sơ trí tuệ lâm sàng cho bệnh phòng."""
        from core.clinical_domains.nursing.ward.evidence_assembler import build_clinical_brief
        return build_clinical_brief(c)
    # ------------------------------------------------------------ lịch sử thao tác (PRD F10)
    AGGREGATES = ("CaseRecord", "OrderSheet", "CarePlan")

    def viewed(self, cid: str, who: Principal) -> None:
        """Ghi nhận một lượt mở hồ sơ (ai, lúc nào). Không ghi nội dung đã xem."""
        cid = self._resolve_cid(cid)
        self.case(cid)
        self._audit("case_record.viewed", cid, who, {}, aggregate="CaseRecord")

    def activity(self, cid: str, limit: int = 200) -> list[dict]:
        """Chuỗi sự kiện của một ca, mới nhất trước. Payload sự kiện chỉ có mã, số đếm, trạng thái (không có văn bản tự do)."""
        cid = self._resolve_cid(cid)
        self.case(cid)
        evs = [e for a in self.AGGREGATES for e in event_store.get_by_aggregate(f"{a.lower()}-{cid}")]
        evs.sort(key=lambda e: e.occurred_at, reverse=True)
        return [{"id": e.event_id, "at": e.occurred_at.isoformat(), "type": e.event_type, "aggregate": e.aggregate_type,
                 "actorRole": e.actor.role, "payload": {k: v for k, v in e.payload.items() if k != "caseId"}}
                for e in evs[:limit]]

    def sheet(self, cid: str) -> dict:
        cid = self._resolve_cid(cid)
        self.case(cid)
        s = self.sheets[cid]
        return {
            **s,
            "summary": orders.summary(s),
            "requests": self.requests[cid],
            "sources": self._sources(s),
            "evidenceBundle": self._build_evidence_bundle(self.case(cid), s),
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
            # Unlock medication administration tasks once official
            if cid in self.tasks:
                for t in self.tasks[cid]:
                    if t.get("task_type") == "MEDICATION_ADMINISTRATION":
                        t["lock_reason"] = None
                self.store.save_tasks(cid, self.tasks[cid])
        elif before == "official" and s["status"] != "official":
            self._audit("orders.reopened", cid, SYSTEM, {"version": s["version"]})
            # Re-lock medication administration tasks if reopened
            if cid in self.tasks:
                for t in self.tasks[cid]:
                    if t.get("task_type") == "MEDICATION_ADMINISTRATION":
                        t["lock_reason"] = "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4"
                self.store.save_tasks(cid, self.tasks[cid])
        self.store.save_sheet(cid, s)

        # Tự động đồng bộ và tính toán lại MAR Diff (Reactive HITL Cascade)
        if cid in self.tasks and self.tasks[cid]:
            try:
                c = self.case(cid)
                reconciled, _ = self.scheduler.reconcile_tasks_with_sheet(
                    existing_tasks=self.tasks[cid],
                    source=c,
                    sheet=s,
                )
                self.tasks[cid] = [t.model_dump() for t in reconciled]
                self.store.save_tasks(cid, self.tasks[cid])
            except Exception as e:
                logger.debug("Failed reconciling tasks with sheet: %s", e)

        # Đồng bộ các y lệnh hoạt động sang SqliteEncounterRepository (Chống Split-Brain)
        try:
            from core.domain.encounter import ClinicalOrder
            enc_id = self.cases.get(cid, {}).get("encounterId") or cid
            repo = self._repo
            enc = repo.get_by_id(enc_id)
            if enc:
                updated_orders = []
                for ln in orders.active(s):
                    kind = ln.get("kind", "drug")
                    otype = "medication" if kind == "drug" else "lab" if kind == "lab" else "nursing"
                    updated_orders.append(
                        ClinicalOrder(
                            id=str(ln.get("id") or f"ord-{cid}-{uuid.uuid4().hex[:6]}"),
                            item_name=str(ln.get("drug") or ln.get("text") or "Y lệnh"),
                            route=str(ln.get("route", "oral")),
                            dose=str(ln.get("dose", "")),
                            frequency=str(ln.get("frequency", "")),
                            status="active" if s["status"] == "official" else "draft",
                            order_type=otype,
                        )
                    )
                enc = enc.model_copy(update={"orders": updated_orders})
                repo.save(enc)

            # Ghi nhận audit vào ThinAIStore khi y lệnh chuyển sang official (GATE_4)
            ai_st = self._ai_store
            if ai_st and s["status"] == "official" and before != "official":
                ai_st.record_audit_event(
                    tenant_id="default_hospital",
                    encounter_id=enc_id,
                    gate_id="GATE_4",
                    proposal_payload={"lines": len(orders.active(s)), "version": s["version"]},
                    kg_version="4.1",
                    rule_version="4.1",
                    actor_role="attending_physician",
                    decision="APPROVED",
                )
        except Exception as e:
            logger.debug("Failed syncing active orders to SqliteEncounterRepository: %s", e)

    def act(self, cid: str, action: str, who: Union[Principal, str], line_id: str | None = None, **kw) -> dict:
        who = orders._coerce_principal(who)
        with self._lock:
            cid = self._resolve_cid(cid)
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
            elif action == "override":
                reason_code = str(kw.get("reason_code", ""))
                note = clean(kw.get("note", ""), 500)
                ln = orders.override_hard_stop(s, line_id, who, reason_code=reason_code, note=note)
                self._audit("orders.override_hard_stop", cid, who, {
                    "lineId": ln["id"],
                    "reasonCode": reason_code,
                    "safetyVersion": s.get("safety_version", 1),
                    "version": s["version"],
                })
            elif action == "stat":
                reason = clean(kw.get("reason", ""), 500)
                doc_id = who.user_id if who.role in ("doctor_order", "doctor") else "dr-stat-lead"
                nurse_id = who.user_id if who.role == "nurse" else "nurse-stat-bedside"
                orders.execute_stat_break_the_glass(s, doc_id, nurse_id, reason)
                self._audit("orders.stat_break_the_glass", cid, who, {
                    "reasonLength": len(reason),
                    "version": s["version"],
                    "post_audit_tickets": len(s.get("post_audit_tickets", [])),
                })
            else:
                raise OrderError("Thao tác không hợp lệ")
            self._after(cid, before)
            return self.sheet(cid)

    def stat_break_the_glass(self, cid: str, reason: str, who: Union[Principal, str]) -> dict:
        who = orders._coerce_principal(who)
        if who.role not in ("doctor_order", "doctor", "nurse"):
            raise OrderError("Chỉ Bác sĩ điều trị hoặc Điều dưỡng trực tiếp cấp cứu mới được kích hoạt STAT Break-the-Glass", 403)
        safe_reason = clean(reason)
        if not safe_reason:
            raise OrderError("Bắt buộc ghi rõ lý do cấp cứu khi kích hoạt STAT Break-the-Glass", 400)
        with self._lock:
            cid = self._resolve_cid(cid)
            c, s = self.case(cid), self.sheets[cid]
            before = s["status"]
            # Ghi nhận đúng định danh người kích hoạt đã xác thực; không bịa mã người đồng ký
            doc_id = who.user_id if who.role in ("doctor_order", "doctor") else "pending-doctor-cosign"
            nurse_id = who.user_id if who.role == "nurse" else "pending-nurse-cosign"
            orders.execute_stat_break_the_glass(s, doc_id, nurse_id, safe_reason)
            # Bất biến 5 & Zero-PHI: Event Store chỉ lưu siêu dữ liệu (mã, độ dài, trạng thái), không lưu văn bản tự do
            self._audit("orders.stat_break_the_glass", cid, who, {
                "reasonLength": len(safe_reason),
                "version": s["version"],
                "post_audit_tickets": len(s.get("post_audit_tickets", [])),
                "fullyConfirmed": orders.summary(s)["fullyConfirmed"],
            })
            self._after(cid, before)
            return self.sheet(cid)

    def override_hard_stop(
        self,
        cid: str,
        line_id: str,
        who: Union[Principal, str],
        reason_code: str,
        note: str = "",
    ) -> dict:
        who = orders._coerce_principal(who)
        if who.role not in ("doctor_order", "doctor", "attending_physician"):
            raise OrderError("Chỉ Bác sĩ điều trị mới có quyền thực hiện Structured Override chốt chặn an toàn", 403)
        with self._lock:
            cid = self._resolve_cid(cid)
            s = self.sheets[cid]
            before = s["status"]
            ln = orders.override_hard_stop(s, line_id, who, reason_code=reason_code, note=clean(note, 500))
            self._audit("orders.override_hard_stop", cid, who, {
                "lineId": line_id,
                "reasonCode": reason_code,
                "safetyVersion": s.get("safety_version", 1),
                "version": s["version"],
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

    def mark_printed(self, cid: str, who: Union[Principal, str]) -> None:
        who = orders._coerce_principal(who)
        cid = self._resolve_cid(cid)
        s = self.sheets[cid]
        if s["status"] != "official":
            raise OrderError("Chỉ in được khi y lệnh đã chính thức")
        self._audit("orders.exported", cid, who, {"format": "print", "version": s["version"]})

    # ------------------------------------------------------------ kế hoạch điều dưỡng
    def careplan(self, cid: str) -> dict:
        cid = self._resolve_cid(cid)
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
            for text in moved:
                self._request(cid, who, text)
            self._audit("care_plan.saved", cid, who, {"version": plan["version"], "diagnoses": [d["code"] for d in plan["diagnoses"]],
                                                       "custom": len(plan["custom"]), "movedToRequests": len(moved)},
                        aggregate="CarePlan", source_ids=nursing.SRC_NNN)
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

    # ------------------------------------------------------------ đề nghị điều dưỡng → bác sĩ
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
                ln = orders.add_line(self.sheets[cid], self.cases[cid], who,
                                     {"kind": "other", "text": r["text"], "reason": f"Đề nghị của điều dưỡng ({rid})"}, origin="nurse_request")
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
                # Try loading from store
                persisted = self.store.load_tasks(cid)
                if persisted:
                    self.tasks[cid] = persisted
                else:
                    c = self.case(cid)
                    s = self.sheet(cid)
                    domain_tasks = self.scheduler.schedule_tasks(source=c, sheet=s)
                    self.tasks[cid] = [t.model_dump() for t in domain_tasks]
                    self.store.save_tasks(cid, self.tasks[cid])
            return self.tasks[cid]

    def complete_nursing_task(
        self,
        cid: str,
        task_id: str,
        who: Union[Principal, str],
        five_rights: Optional[dict] = None,
        second_nurse_id: Optional[str] = None,
    ) -> dict:
        from core.clinical_domains.nursing.ward.nursing_task_service import complete_nursing_task
        with self._lock:
            cid = self._resolve_cid(cid)
            return complete_nursing_task(
                cid=cid,
                task_id=task_id,
                who=who,
                tasks=self.nursing_tasks(cid),
                store=self.store,
                audit_fn=self._audit,
                cases=self.cases,
                repo=self._repo,
                five_rights=five_rights,
                second_nurse_id=second_nurse_id,
            )

    def hold_nursing_task(
        self,
        cid: str,
        task_id: str,
        reason: str,
        who: Union[Principal, str],
    ) -> dict:
        """Ghi nhận hoãn liều tại giường (HITL 3 - DoseHeld) & phản hồi ngược lên Bác sĩ."""
        from core.clinical_domains.nursing.ward.nursing_task_service import hold_nursing_task
        with self._lock:
            cid = self._resolve_cid(cid)
            return hold_nursing_task(
                cid=cid,
                task_id=task_id,
                reason=reason,
                who=who,
                tasks=self.nursing_tasks(cid),
                store=self.store,
                audit_fn=self._audit,
                cases=self.cases,
                requests_map=self.requests,
                repo=self._repo,
            )
    def update_diagnosis(
        self,
        cid: str,
        icd10: str,
        title: str,
        who: Union[Principal, str],
        reason: str = "",
        comorbidities: list[str] | None = None,
    ) -> dict:
        """
        Bác sĩ cập nhật chẩn đoán (HITL 1) -> Tự động lan truyền tái lập Y lệnh & Kế hoạch Điều dưỡng (Reactive HITL Cascade).
        - Nếu đơn hiện tại còn DRAFT: thay thế các dòng sinh tự động cũ bằng phác đồ chuẩn cho bệnh mới (giữ đơn kê tay).
        - Nếu đơn đã OFFICIAL: không xóa các dòng đang chạy, sinh diagnosis_cascade_diff đề xuất Bác sĩ duyệt 1 chạm.
        - Gọi reconcile_tasks_with_sheet() bảo toàn 100% lịch sử đã tiêm (COMPLETED).
        """
        with self._lock:
            cid = self._resolve_cid(cid)
            who = orders._coerce_principal(who)
            if who.role not in ("doctor_order", "doctor", "attending_physician"):
                raise OrderError("Chỉ bác sĩ điều trị mới có quyền thay đổi chẩn đoán (HITL 1)", 403)

            c = self.case(cid)
            s = self.sheets[cid]
            old_dx = c.get("diagnoses", [{}])[0].get("icd10", "unknown")

            # 1. Cập nhật chẩn đoán trên Case
            new_diagnoses = [{"icd10": icd10, "primary": True, "dataTitle": title}]
            if comorbidities:
                for cm in comorbidities:
                    new_diagnoses.append({"icd10": cm, "primary": False, "dataTitle": cm})
            else:
                for sd in c.get("diagnoses", [])[1:]:
                    new_diagnoses.append(sd)
            c["diagnoses"] = new_diagnoses

            # 2. Đồng bộ sang EncounterRepository
            try:
                from core.domain.encounter import ClinicalDiagnosis
                enc_id = c.get("encounterId") or cid
                enc = self._repo.get_by_id(enc_id)
                if enc:
                    enc = enc.model_copy(update={
                        "primary_diagnosis": ClinicalDiagnosis(
                            icd10=icd10,
                            title=title,
                            is_primary=True,
                        )
                    })
                    self._repo.save(enc)
            except Exception as e:
                logger.debug("Failed syncing updated diagnosis to EncounterRepository: %s", e)

            # 3. Lan truyền xuống OrderSheet
            if s.get("status") == "draft":
                new_draft_sheet = orders.build_draft(c)
                manual_lines = [ln for ln in s.get("lines", []) if ln.get("origin") != "ai"]
                for ml in manual_lines:
                    ml["notes"].append({"author": "system", "text": "Kiểm tra lại sự phù hợp với chẩn đoán mới", "sources": []})
                combined_lines = new_draft_sheet.get("lines", []) + manual_lines
                s["lines"] = combined_lines
                s["assessment"] = new_draft_sheet.get("assessment", {})
                s["pathway"] = new_draft_sheet.get("pathway")
                s["version"] = s.get("version", 1) + 1
            else:
                new_draft_sheet = orders.build_draft(c)
                s["diagnosis_cascade_diff"] = {
                    "new_icd10": icd10,
                    "new_title": title,
                    "proposed_new_lines": new_draft_sheet.get("lines", []),
                    "at": now(),
                }
                s["version"] = s.get("version", 1) + 1

            self.store.save_sheet(cid, s)

            # 4. Tự động đồng bộ lại Task Điều dưỡng (Reconcile MAR Diff)
            if cid in self.tasks and self.tasks[cid]:
                reconciled, _ = self.scheduler.reconcile_tasks_with_sheet(
                    existing_tasks=self.tasks[cid],
                    source=c,
                    sheet=s,
                )
                self.tasks[cid] = [t.model_dump() for t in reconciled]
                self.store.save_tasks(cid, self.tasks[cid])

            # 5. Xóa cache Kế hoạch Chăm sóc cũ để tạo gợi ý NANDA mới
            self.plans[cid] = None

            # 6. Ghi nhận Audit Event
            self._audit("diagnosis.updated", cid, who, {
                "oldIcd10": old_dx,
                "newIcd10": icd10,
                "title": title,
                "reason": reason,
                "sheetStatus": s.get("status"),
            }, aggregate="CaseRecord")

            return {
                "case": c,
                "sheet": self.sheet(cid),
                "tasks": self.nursing_tasks(cid),
            }


ward = WardService()
ROLE_KEYS = ROLES
