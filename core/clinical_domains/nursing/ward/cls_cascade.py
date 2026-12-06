"""Lan truyền Chẩn đoán (HITL 1), Sự kiện CLS & Xuất viện TTL 48h cho WardService."""
from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Optional, Union
import uuid

from core.domain.ports import Principal, get_cls_processor
from core.clinical_domains.nursing.ward import orders
from core.clinical_domains.nursing.ward.orders import OrderError

logger = logging.getLogger(__name__)


class DiagnosisAndCLSCascadeMixin:
    """Mixin xử lý reactive diagnosis cascade, sự kiện CLS đa phương thức và discharge TTL 48h."""

    def _sync_dx_to_repo(self, c: dict, cid: str, icd10: str, title: str) -> None:
        try:
            from core.domain.encounter import ClinicalDiagnosis
            enc = self._repo.get_by_id(c.get("encounterId") or cid)
            if enc:
                self._repo.save(
                    enc.model_copy(update={"primary_diagnosis": ClinicalDiagnosis(icd10=icd10, title=title, is_primary=True)})
                )
        except Exception as e:
            logger.debug("Failed syncing updated diagnosis to EncounterRepository: %s", e)

    def _apply_cls_diffs(self, cid: str, name: str, tier: str, code: str, result: Any, who: Principal) -> None:
        sheet = self.sheets.get(cid) or {}
        for o in result.order_diffs:
            action = str(getattr(o, "action", "ADD_NEW") or "ADD_NEW").upper()
            drug_target = str(getattr(o, "drug_name", getattr(o, "drug", "")) or "").strip()
            reason_txt = f"Đề xuất từ CLS {name}: {getattr(o, 'reason', '')}".strip()
            try:
                if action in ("DISCONTINUE", "STOP", "HOLD"):
                    matched_line = next(
                        (
                            ln for ln in (sheet.get("lines") or [])
                            if not ln.get("removed")
                            and drug_target
                            and drug_target.lower() in str(ln.get("drug") or ln.get("text") or "").lower()
                        ),
                        None,
                    )
                    if matched_line:
                        self.act(cid, "remove", who, line_id=matched_line["id"], reason=reason_txt)
                    else:
                        sheet.setdefault("cls_safety_directives", []).append({
                            "action": action,
                            "target": drug_target,
                            "reason": reason_txt,
                        })
                elif action in ("ADJUST_DOSE", "STEP_DOWN"):
                    matched_line = next(
                        (
                            ln for ln in (sheet.get("lines") or [])
                            if not ln.get("removed")
                            and drug_target
                            and drug_target.lower() in str(ln.get("drug") or "").lower()
                        ),
                        None,
                    )
                    new_dose = str(getattr(o, "new_dose", getattr(o, "dose", "")) or "")
                    new_route = str(getattr(o, "new_route", getattr(o, "route", "")) or "")
                    if matched_line and (new_dose or new_route):
                        changes = {}
                        if new_dose:
                            changes["dose"] = new_dose
                        if new_route:
                            changes["route"] = new_route
                        self.act(cid, "edit", who, line_id=matched_line["id"], fields=changes, reason=reason_txt)
                    elif drug_target:
                        self.act(
                            cid, "add", who,
                            fields={
                                "kind": "drug", "drug": drug_target,
                                "dose": new_dose, "route": new_route or ("PO" if action == "STEP_DOWN" else ""),
                                "frequency": str(getattr(o, "frequency", "") or ""),
                                "duration": "", "text": "", "reason": reason_txt,
                            },
                        )
                elif drug_target:
                    self.act(
                        cid, "add", who,
                        fields={
                            "kind": "drug", "drug": drug_target,
                            "dose": str(getattr(o, "new_dose", getattr(o, "dose", "")) or ""),
                            "route": str(getattr(o, "new_route", getattr(o, "route", "")) or ""),
                            "frequency": str(getattr(o, "frequency", "") or ""),
                            "duration": "", "text": "", "reason": reason_txt,
                        },
                    )
            except (OSError, RuntimeError, ValueError, OrderError) as exc:
                logger.warning("CLS order diff skipped during CLS event (%s %s): %s", action, drug_target, exc)

        for m_diff in getattr(result, "nursing_mar_diffs", []):
            if m_diff.instruction_type == "AUTO_HOLD_DOSE" and m_diff.drug_name:
                for t in self.tasks.get(cid, []):
                    if t.get("status") in ("pending", "in_progress") and m_diff.drug_name.lower() in (t.get("label") or "").lower():
                        t["status"] = "held"
                        t["note"] = f"SOFT-HOLD CLS: {m_diff.reason}"

        for p_ticket in getattr(result, "pharmacy_tickets", []):
            t_dict = p_ticket.model_dump() if hasattr(p_ticket, "model_dump") else dict(p_ticket)
            t_dict.setdefault("case_id", cid)
            self.cases.setdefault(cid, {}).setdefault("exception_tickets", []).append(t_dict)

        self.cases.setdefault(cid, {}).setdefault("events", []).append({
            "type": "cls_event_processed", "tier": tier, "status": result.status,
            "code": code, "name": name, "processed_at": result.processed_at,
        })

    def update_diagnosis(
        self,
        cid: str,
        icd10: str,
        title: str,
        who: Union[Principal, str],
        reason: str = "",
        comorbidities: list[str] | None = None,
    ) -> dict:
        """Cập nhật chẩn đoán (HITL 1) -> Tự động lan truyền Y lệnh & MAR Điều dưỡng."""
        with self._lock:
            cid = self._resolve_cid(cid)
            who = orders._coerce_principal(who)
            if who.role not in ("doctor_order", "doctor", "attending_physician"):
                raise OrderError("Chỉ bác sĩ điều trị mới có quyền thay đổi chẩn đoán (HITL 1)", 403)
            c, s = self.case(cid), self.sheets[cid]
            old_dx = c.get("diagnoses", [{}])[0].get("icd10", "unknown")

            new_dx = [{"icd10": icd10, "primary": True, "dataTitle": title}]
            if comorbidities:
                new_dx.extend({"icd10": cm, "primary": False, "dataTitle": cm} for cm in comorbidities)
            else:
                new_dx.extend(c.get("diagnoses", [])[1:])
            c["diagnoses"] = new_dx
            self._sync_dx_to_repo(c, cid, icd10, title)

            new_draft = orders.build_draft(c)
            if s.get("status") == "draft":
                manual = [ln for ln in s.get("lines", []) if ln.get("origin") != "ai"]
                for ml in manual:
                    ml["notes"].append({"author": "system", "text": "Kiểm tra lại sự phù hợp với chẩn đoán mới", "sources": []})
                s["lines"] = new_draft.get("lines", []) + manual
                s["assessment"] = new_draft.get("assessment", {})
                s["pathway"] = new_draft.get("pathway")
            else:
                s["diagnosis_cascade_diff"] = {
                    "new_icd10": icd10, "new_title": title,
                    "proposed_new_lines": new_draft.get("lines", []), "at": orders.now(),
                }
            s["version"] = s.get("version", 1) + 1
            self.store.save_sheet(cid, s)

            if cid in self.tasks and self.tasks[cid]:
                reconciled, _ = self.scheduler.reconcile_tasks_with_sheet(existing_tasks=self.tasks[cid], source=c, sheet=s)
                self.tasks[cid] = [t.model_dump() for t in reconciled]
                self.store.save_tasks(cid, self.tasks[cid])

            self.plans[cid] = None
            self._audit("diagnosis.updated", cid, who, {
                "oldIcd10": old_dx, "newIcd10": icd10, "title": title, "reason": reason, "sheetStatus": s.get("status"),
            }, aggregate="CaseRecord")
            return {"case": c, "sheet": self.sheet(cid), "tasks": self.nursing_tasks(cid)}

    def process_cls_event(
        self,
        cid: str,
        *,
        tier: str,
        modality: str,
        code: str,
        name: str,
        value: Any = None,
        unit: str = "",
        text_value: Optional[str] = None,
        data_payload: Optional[dict] = None,
        status: str = "final",
        supersedes_fact_id: Optional[str] = None,
        who: Principal,
    ) -> dict:
        """Xử lý sự kiện cận lâm sàng Tk qua CLS processor và đồng bộ y lệnh / MAR."""
        from core.domain.encounter import ClinicalDiagnosis, Encounter

        processor = get_cls_processor()
        if processor is None:
            raise RuntimeError("CLS processor chưa được đăng ký.")

        actual_cid = self.cases.get(cid, {}).get("encounterId") or cid
        enc = self._repo.get_by_id(actual_cid)
        if not enc:
            case_rec = self.record(cid)
            enc = Encounter(
                encounter_id=actual_cid, patient_id=actual_cid,
                patient_name=case_rec.get("name", "Bệnh nhân"), age=case_rec.get("age", 60),
                primary_diagnosis=ClinicalDiagnosis(
                    icd10=case_rec.get("primaryIcd10", "J18.9"),
                    title=case_rec.get("primaryDiagnosis", "Viêm phổi"),
                ),
            )
        payload = {
            "event_id": f"EVT-{cid[:8]}-{uuid.uuid4().hex[:6]}", "encounter_id": actual_cid,
            "tier": tier, "modality": modality, "code": code, "name": name,
            "value": value, "unit": unit or "", "text_value": text_value,
            "data_payload": data_payload, "status": status, "supersedes_fact_id": supersedes_fact_id,
        }
        result = processor(enc, payload, thin_ai_store=self._ai_store)
        if result.status in ("SUCCESS_COMMITTED", "PENDING_CLINICIAN_CONFIRM"):
            with self._lock:
                self._apply_cls_diffs(cid, name, tier, code, result, who)
        return result.model_dump()

    def discharge_patient(self, cid: str) -> dict:
        """Đánh dấu xuất viện và kích hoạt thời hạn lưu trữ TTL 48h trên ThinAIStore."""
        actual_cid = self.cases.get(cid, {}).get("encounterId") or cid
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock:
            if cid in self.cases:
                self.cases[cid]["dischargedAt"] = now_iso
        ttl_count = 0
        if self._ai_store:
            try:
                ttl_count = self._ai_store.set_encounter_discharged(actual_cid, ttl_hours=48)
            except (OSError, RuntimeError, ValueError) as exc:
                logger.warning("ThinAIStore TTL update skipped on discharge: %s", exc)
        return {
            "ok": True, "encounter_id": actual_cid, "discharged_at": now_iso,
            "proposals_ttl_activated": ttl_count, "ttl_hours": 48,
        }

