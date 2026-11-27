"""Đồng bộ Encounter, Render Hồ sơ Bệnh án & Reconcile MAR/Y lệnh cho WardService."""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Optional
import uuid

from core.clinical_domains.nursing.ward import knowledge as kb
from core.clinical_domains.nursing.ward import orders
from core.clinical_domains.nursing.ward.cases import VITALS, VITALS_SOURCE

logger = logging.getLogger(__name__)


class WardSyncAndOrdersMixin:
    """Mixin đồng bộ dữ liệu HIS/Sandbox, cache EvidenceBundle và cập nhật y lệnh sau hành động."""

    def _sync_case_from_encounter(self, enc: Any, cid: str) -> dict:
        dx_list = []
        if getattr(enc, "primary_diagnosis", None):
            pd = enc.primary_diagnosis
            dx_list.append({"icd10": getattr(pd, "icd10", "J18.9"), "primary": True, "dataTitle": getattr(pd, "title", "Viêm phổi")})
        for sd in getattr(enc, "secondary_diagnoses", []):
            dx_list.append({"icd10": getattr(sd, "icd10", ""), "primary": False, "dataTitle": getattr(sd, "title", "")})
        for cm in getattr(enc, "comorbidities", []):
            dx_list.append({"icd10": str(cm), "primary": False, "dataTitle": str(cm)})
        if not dx_list:
            dx_list = [{"icd10": "J18.9", "primary": True, "dataTitle": "Viêm phổi"}]

        c = {
            "id": cid, "encounterId": getattr(enc, "encounter_id", cid),
            "patientId": getattr(enc, "patient_id", cid), "label": getattr(enc, "patient_name", "Bệnh nhân"),
            "room": getattr(enc, "ward_id", "Khoa Nội"), "bed": getattr(enc, "bed_number", "01"),
            "sex": "nữ" if getattr(enc, "gender", "male") in ("female", "nữ") else "nam",
            "age": getattr(enc, "age", 65), "treatmentDay": getattr(enc, "treatment_day", 1),
            "admittedAt": getattr(enc, "admitted_at", orders.now()),
            "dischargedAt": getattr(enc, "discharged_at", None),
            "allergies": getattr(enc, "allergies", []), "diagnoses": dx_list,
            "vitals": dict(getattr(enc, "vitals", {}) or {}), "labs": {},
            "homeMeds": getattr(enc, "active_medications", []),
            "chiefComplaint": getattr(enc, "chief_complaint", ""), "history": "",
            "pkTailWatch": getattr(enc, "pk_tail_watch", None),
            "bedsideDevices": getattr(enc, "bedside_devices", []),
        }
        for k, v in (getattr(enc, "lab_results", {}) or {}).items():
            val = v.get("value") if isinstance(v, dict) else v
            if isinstance(val, (int, float)):
                c["labs"][k] = val
        return c

    def _update_case_with_encounter(self, c: dict, enc: Any) -> None:
        if getattr(enc, "vitals", None):
            c["vitals"].update(enc.vitals)
        for k, v in (getattr(enc, "lab_results", None) or {}).items():
            val = v.get("value") if isinstance(v, dict) else v
            if isinstance(val, (int, float)):
                c["labs"][k] = val
        if getattr(enc, "treatment_day", None):
            c["treatmentDay"] = enc.treatment_day
        if getattr(enc, "pk_tail_watch", None) and not c.get("pkTailWatch"):
            c["pkTailWatch"] = enc.pk_tail_watch
        if getattr(enc, "bedside_devices", None) and not c.get("bedsideDevices"):
            c["bedsideDevices"] = enc.bedside_devices

    def list_cases(self) -> list[dict]:
        from core.domain.paraclinical import resolve_case_body_systems
        ranges = kb.lab_ranges()
        out = []
        for cid, c in self.cases.items():
            sheet = self.sheets[cid]
            ord_sum = orders.summary(sheet)
            triage_alerts = self._collect_triage_alerts(c, ranges)
            open_reqs = sum(r["status"] == "open" for r in self.requests[cid])
            ai_level = (
                "critical" if (ord_sum["blocked"] > 0 or (c.get("aki_oliguria_alert") or {}).get("triggered"))
                else "watch" if (ord_sum["warnings"] > 0 or ord_sum["status"] != "official" or open_reqs > 0 or triage_alerts)
                else "ok"
            )
            out.append({
                **self._head(c), "orders": ord_sum, "mode": sheet["mode"],
                "plan": "saved" if self.plans[cid] else "none", "openRequests": open_reqs,
                "triageAlerts": triage_alerts, "aiLevel": ai_level,
                "bodySystem": resolve_case_body_systems(c.get("diagnoses") or []),
                "hasPharmacyException": bool(
                    ord_sum["blocked"] > 0 or sheet.get("stat_break_the_glass")
                    or any(ln.get("overridden") for ln in sheet.get("lines", []))
                ),
            })
        return out

    @staticmethod
    def _collect_triage_alerts(c: dict, ranges: dict) -> list[str]:
        alerts: list[str] = []
        if (c.get("aki_oliguria_alert") or {}).get("triggered"):
            alerts.append("KDIGO AKI thiểu niệu")
        for v in VITALS:
            k = v["key"]
            if k in (c.get("vitals") or {}) and v["bad"](c["vitals"][k]):
                alerts.append(f"{v['label']} {c['vitals'][k]} {v['unit']}".strip())
                if len(alerts) >= 3:
                    return alerts
        for loinc, val in (c.get("labs") or {}).items():
            r = ranges.get(loinc, {})
            lo, hi = r.get("normal_min"), r.get("normal_max")
            name = (r.get("display") or loinc).split(" (")[0]
            if hi is not None and val > hi:
                alerts.append(f"{name} {val} ↑")
            elif lo is not None and val < lo:
                alerts.append(f"{name} {val} ↓")
            if len(alerts) >= 3:
                break
        return alerts

    def _head(self, c: dict) -> dict:
        from core.domain.paraclinical import resolve_case_body_systems
        icd = kb.icd10()
        dx = [
            {"icd10": d["icd10"], "primary": bool(d.get("primary", False)),
             "title": icd[d["icd10"]]["title"] if d["icd10"] in icd else (d.get("dataTitle") or d["icd10"]),
             "known": d["icd10"] in icd}
            for d in c["diagnoses"]
        ]
        return {
            "id": c["id"], "patientId": c.get("patientId", ""), "label": c["label"], "room": c["room"], "bed": c["bed"],
            "sex": c["sex"], "age": c["age"], "treatmentDay": c["treatmentDay"], "admittedAt": c["admittedAt"],
            "dischargedAt": c.get("dischargedAt"), "allergies": c["allergies"], "diagnoses": dx,
            "bodySystem": resolve_case_body_systems(dx),
        }

    def record(self, cid: str) -> dict:
        cid = self._resolve_cid(cid)
        c = self.case(cid)
        ranges = kb.lab_ranges()
        labs = []
        for loinc, value in c["labs"].items():
            r = ranges.get(loinc, {})
            meta = (c.get("labMeta") or {}).get(loinc, {})
            lo, hi = r.get("normal_min"), r.get("normal_max")
            flag = "high" if hi is not None and value > hi else "low" if lo is not None and value < lo else "normal"
            labs.append({
                "loinc": loinc, "name": r.get("display") or meta.get("name", loinc), "value": value,
                "unit": r.get("unit") or meta.get("unit", ""), "min": lo, "max": hi, "flag": flag,
                "previous": (c.get("previousLabs") or {}).get(loinc), "note": r.get("clinical_interpretation", ""),
            })
        vitals = [
            {"key": v["key"], "label": v["label"], "value": c["vitals"][v["key"]], "unit": v["unit"], "ref": v["ref"],
             "flag": "abnormal" if v["bad"](c["vitals"][v["key"]]) else "normal"}
            for v in VITALS if v["key"] in c["vitals"]
        ]
        sheet = self.sheets[cid]
        ids = {VITALS_SOURCE, *(i for a in sheet["assessment"].values() for i in a.get("sources", []))}
        return {
            **self._head(c), "sources": {i: kb.source_brief(i) for i in sorted(ids)},
            "chiefComplaint": c["chiefComplaint"], "history": c["history"], "homeMeds": c["homeMeds"],
            "nursing": {k: v for k, v in (c.get("nursing") or {}).items() if k != "notes"},
            "vitals": vitals, "vitalsSource": VITALS_SOURCE, "labs": labs, "labsSource": "lab_reference_ranges.yaml (LOINC)",
            "diagnosticReports": list(c.get("diagnosticReports") or []),
            "microbiologyAst": list(c.get("microbiologyAst") or []),
            "serviceRequests": list(c.get("serviceRequests") or []),
            "bedsideDevices": list(c.get("bedsideDevices") or []),
            "assessment": sheet["assessment"], "clinicalBrief": self._build_clinical_brief(c),
            "evidenceBundle": self._build_evidence_bundle(c, sheet), "audit_sha256": self._compute_audit_sha256(c, sheet),
        }

    @staticmethod
    def _compute_audit_sha256(c: dict, sheet: dict) -> str:
        payload = {
            "caseId": sheet.get("caseId", c.get("id", "")), "version": sheet.get("version", 1),
            "safety_version": sheet.get("safety_version", 1), "status": sheet.get("status", "draft"),
            "officialVersion": sheet.get("officialVersion"), "diagnoses": [d.get("icd10") for d in c.get("diagnoses", [])],
            "vitals": c.get("vitals", {}), "labs": c.get("labs", {}),
            "lines": [
                {"id": ln.get("id"), "kind": ln.get("kind"), "drug": ln.get("drug"), "dose": ln.get("dose"),
                 "route": ln.get("route"), "frequency": ln.get("frequency"), "overridden": bool(ln.get("overridden")),
                 "removed": bool(ln.get("removed"))}
                for ln in sheet.get("lines", [])
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest().upper()

    @staticmethod
    def _case_cache_sig(c: dict, s: Optional[dict] = None) -> tuple:
        return (
            c.get("id"), s.get("version") if s else 0, s.get("status") if s else "",
            tuple(sorted((str(k), v) for k, v in (c.get("vitals") or {}).items())),
            tuple(sorted((str(k), v) for k, v in (c.get("labs") or {}).items())),
            tuple((d.get("icd10"), bool(d.get("primary"))) for d in (c.get("diagnoses") or [])),
            tuple(c.get("allergies") or []), tuple(c.get("homeMeds") or []), c.get("treatmentDay"),
        )

    def _build_evidence_bundle(self, c: dict, s: Optional[dict] = None) -> dict:
        cid, sig = c.get("id", ""), self._case_cache_sig(c, s)
        cached = self._evidence_cache.get(cid)
        if cached and cached[0] == sig:
            return cached[1]
        from core.clinical_domains.nursing.ward.evidence_assembler import build_evidence_bundle
        res = build_evidence_bundle(c, s)
        self._evidence_cache[cid] = (sig, res)
        return res

    def _build_clinical_brief(self, c: dict) -> dict:
        cid = c.get("id", "")
        sig = self._case_cache_sig(c, self.sheets.get(cid))
        cached = self._brief_cache.get(cid)
        if cached and cached[0] == sig:
            return cached[1]
        from core.clinical_domains.nursing.ward.evidence_assembler import build_clinical_brief
        res = build_clinical_brief(c)
        self._brief_cache[cid] = (sig, res)
        return res

    def _after(self, cid: str, before: str) -> None:
        s = self.sheets[cid]
        if before != "official" and s["status"] == "official":
            self._audit("orders.official", cid, self._SYSTEM, {"version": s["version"], "lines": len(orders.active(s))})
            self._toggle_med_task_locks(cid, None)
        elif before == "official" and s["status"] != "official":
            self._audit("orders.reopened", cid, self._SYSTEM, {"version": s["version"]})
            self._toggle_med_task_locks(cid, "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4")
        self.store.save_sheet(cid, s)
        self._reconcile_tasks_after_sheet(cid, s)
        self._sync_orders_to_repo(cid, s, before)

    def _toggle_med_task_locks(self, cid: str, lock_reason: Optional[str]) -> None:
        if cid in self.tasks:
            for t in self.tasks[cid]:
                if t.get("task_type") == "MEDICATION_ADMINISTRATION":
                    t["lock_reason"] = lock_reason
            self.store.save_tasks(cid, self.tasks[cid])

    def _reconcile_tasks_after_sheet(self, cid: str, s: dict) -> None:
        if cid in self.tasks and self.tasks[cid]:
            try:
                reconciled, _ = self.scheduler.reconcile_tasks_with_sheet(existing_tasks=self.tasks[cid], source=self.case(cid), sheet=s)
                self.tasks[cid] = [t.model_dump() for t in reconciled]
                self.store.save_tasks(cid, self.tasks[cid])
            except Exception as e:
                logger.debug("Failed reconciling tasks with sheet: %s", e)

    def _sync_orders_to_repo(self, cid: str, s: dict, before: str) -> None:
        try:
            from core.domain.encounter import ClinicalOrder
            enc_id = self.cases.get(cid, {}).get("encounterId") or cid
            enc = self._repo.get_by_id(enc_id)
            if enc:
                updated_orders = [
                    ClinicalOrder(
                        id=str(ln.get("id") or f"ord-{cid}-{uuid.uuid4().hex[:6]}"),
                        item_name=str(ln.get("drug") or ln.get("text") or "Y lệnh"),
                        route=str(ln.get("route", "oral")), dose=str(ln.get("dose", "")), frequency=str(ln.get("frequency", "")),
                        status="active" if s["status"] == "official" else "draft",
                        order_type="medication" if ln.get("kind", "drug") == "drug" else "lab" if ln.get("kind") == "lab" else "nursing",
                    )
                    for ln in orders.active(s)
                ]
                self._repo.save(enc.model_copy(update={"orders": updated_orders}))
            ai_st = self._ai_store
            if ai_st and s["status"] == "official" and before != "official":
                ai_st.record_audit_event(
                    tenant_id="default_hospital", encounter_id=enc_id, gate_id="GATE_4",
                    proposal_payload={"lines": len(orders.active(s)), "version": s["version"]},
                    kg_version="4.1", rule_version="4.1", actor_role="attending_physician", decision="APPROVED",
                )
        except Exception as e:
            logger.debug("Failed syncing active orders to SqliteEncounterRepository: %s", e)

