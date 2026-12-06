"""Hành động lâm sàng & Khối R&D/EarlyWarning tách khỏi WardCoordinator (mọi hàm <= 75 dòng)."""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Union

from core.agents.council.conformal_gate import HierarchicalMondrianConformalGate
from core.clinical_domains.nursing.ward import orders
from core.clinical_domains.nursing.ward.orders import OrderError
from core.domain.ports import Principal
from core.infrastructure.governance.feedback_loop import ClinicianAction

logger = logging.getLogger("WardCoordinatorActions")


class WardClinicalActionsMixin:
    """Mixin chứa các hành động điều phối bệnh phòng (Transfer, ApplyRegimen, ConfirmAllSafe, Foley AKI, Feedback)."""

    @staticmethod
    def _evaluate_conformal_uncertainty(c: dict, enriched_labs: List[dict], stale_items: List[dict]) -> Dict[str, Any]:
        gate = HierarchicalMondrianConformalGate(alpha=0.10)
        dx_list = c.get("diagnoses") or []
        primary = next((d for d in dx_list if d.get("primary")), dx_list[0] if dx_list else {})
        p_icd = str(primary.get("icd10") or "GENERAL")
        vitals_count = len([v for v in (c.get("vitals") or {}).values() if v is not None])
        evidence_ratio = min(0.94, 0.45 + 0.08 * min(len(enriched_labs), 4) + 0.03 * min(vitals_count, 4) - 0.12 * min(len(stale_items), 2))
        secondary_probs: Dict[str, float] = {}
        rem = round(max(0.04, 1.0 - evidence_ratio), 2)
        others = [str(d.get("icd10")) for d in dx_list if d.get("icd10") and d.get("icd10") != p_icd]
        if others:
            share = round(rem / len(others), 2)
            for oc in others:
                secondary_probs[oc] = max(0.02, share)
        else:
            secondary_probs["UNRESOLVED_DIFFERENTIAL"] = rem
        decision = gate.evaluate(
            {p_icd: round(evidence_ratio, 2), **secondary_probs},
            syndrome_cluster="GENERAL",
            age_group="ELDERLY" if int(c.get("age") or 0) >= 65 else "ADULT",
            severity_tier="MODERATE",
        )
        return decision.model_dump()

    @staticmethod
    def _evaluate_early_warning_tier_b(c: dict, aki_alert: Optional[dict]) -> Optional[Dict[str, Any]]:
        from core.domain.paraclinical import LOINCCanonicalResolver
        from core.infrastructure.ml.early_warning import EarlyWarningResult

        labs, vitals = dict(c.get("labs") or {}), dict(c.get("vitals") or {})
        drivers: List[str] = []
        risk = 0.15
        cr, lact = LOINCCanonicalResolver.get_value(labs, "creatinine"), LOINCCanonicalResolver.get_value(labs, "lactate")
        sbp, spo2 = vitals.get("sbp"), vitals.get("spo2")

        if aki_alert and aki_alert.get("triggered"):
            risk += 0.45
            drivers.append(f"Thiểu niệu Foley {aki_alert.get('ml_per_kg_hr')} mL/kg/h")
        if cr is not None and cr >= 150:
            risk += 0.25
            drivers.append(f"Creatinine {cr:.0f} µmol/L")
        if lact is not None and lact >= 2.5:
            risk += 0.30
            drivers.append(f"Lactate {lact:.1f} mmol/L")
        if isinstance(sbp, (int, float)) and sbp < 95:
            risk += 0.25
            drivers.append(f"Huyết áp tâm thu {sbp} mmHg")
        if isinstance(spo2, (int, float)) and spo2 < 92:
            risk += 0.20
            drivers.append(f"SpO2 {spo2}%")

        prob = min(0.95, round(risk, 2))
        if prob < 0.50:
            return None
        res = EarlyWarningResult(
            model_id="carepulse_tier_b_velocity",
            prediction_label="EARLY_DECOMPENSATION_HIGH_RISK" if prob >= 0.70 else "EARLY_DECOMPENSATION_WATCH",
            probability=prob, shap_top_features=drivers[:3],
            suggested_action="Theo dõi sát sinh hiệu/Foley mỗi 1–2h và kiểm tra lại chức năng thận/lactate.",
        )
        return {
            "model_id": res.model_id, "prediction_label": res.prediction_label,
            "probability": res.probability, "shap_top_features": res.shap_top_features,
            "tier": res.tier, "suggested_action": res.suggested_action, "display_color": res.display_color,
        }

    def transfer_department(self, ward_svc: Any, cid: str, *, to_department: str, reason: str, who: Union[Principal, str]) -> Dict[str, Any]:
        from core.clinical_domains.doctor.department_hub import DepartmentHubService

        who_p = orders._coerce_principal(who)
        orders._need(who_p.role, "doctor_order")
        with ward_svc._lock:
            actual_cid = ward_svc._resolve_cid(cid)
            c, sheet = ward_svc.case(actual_cid), ward_svc.sheets[actual_cid]
            from_dept = c.get("department") or "Nội tổng hợp"
            enc = self._to_encounter_snapshot(c, sheet)
            enc.department_id = from_dept
            hub = DepartmentHubService()
            sbar, handover = hub.generate_sbar_summary(enc, to_department=to_department, reason=reason), hub.generate_nursing_handover(enc)
            c["department"] = to_department
            ward_svc._audit("department.transferred", actual_cid, who_p, {"fromDepartment": from_dept, "toDepartment": to_department, "reason": reason[:120]}, aggregate="CaseRecord")
            rec = self.enrich_case_record(c, ward_svc.record(actual_cid), sheet)
            return {"record": rec, "from_department": from_dept, "to_department": to_department, "sbar": sbar.model_dump(), "nursing_handover": handover.model_dump()}

    def evaluate_order_prerequisites(self, ward_svc: Any, cid: str, sheet: dict, line: dict) -> dict:
        from core.agents.turn.prerequisites import PrerequisiteOrderChecker

        if line.get("kind") not in ("lab", "other"):
            return {"safe_to_proceed": True, "prerequisites": [], "warnings": []}
        actual_cid = ward_svc._resolve_cid(cid)
        enc = self._to_encounter_snapshot(ward_svc.case(actual_cid), sheet)
        req_text = f"{line.get('text', '')} {line.get('reason', '')}".strip()
        return PrerequisiteOrderChecker.evaluate(enc, [{"code": req_text, "name": line.get("text", "CLS")}])

    def apply_regimen_option(self, ward_svc: Any, cid: str, option_id: str, who: Union[Principal, str]) -> dict:
        who_p = orders._coerce_principal(who)
        orders._need(who_p.role, "doctor_order")
        with ward_svc._lock:
            actual_cid = ward_svc._resolve_cid(cid)
            c, sheet = ward_svc.case(actual_cid), ward_svc.sheets[actual_cid]
            before = sheet["status"]
            chosen = next((opt for opt in (ward_svc._build_clinical_brief(c).get("regimen_options") or []) if opt.get("option_id") == option_id), None)
            if not chosen:
                raise OrderError(f"Không tìm thấy phương án phác đồ '{option_id}'", 404)
            for ln in sheet["lines"]:
                if not ln.get("removed") and ln.get("origin") == "ai" and ln.get("kind") == "drug":
                    ln.update(removed=True, removeReason=f"Thay thế theo phương án {chosen.get('strategy_label', option_id)}")
            for rec_ord in chosen.get("recommended_orders") or []:
                drug_name = str(rec_ord.get("thuoc") or rec_ord.get("drug") or rec_ord.get("drug_name") or "").strip()
                if drug_name:
                    orders.add_line(sheet, c, who_p, {
                        "kind": "drug",
                        "drug": drug_name,
                        "dose": str(rec_ord.get("lieu") or rec_ord.get("dose") or rec_ord.get("dosage") or ""),
                        "route": str(rec_ord.get("duong_dung") or rec_ord.get("route") or "IV"),
                        "frequency": str(rec_ord.get("tan_suat") or rec_ord.get("frequency") or ""),
                        "duration": str(rec_ord.get("duration") or ""),
                        "reason": str(rec_ord.get("ly_do") or chosen.get("clinical_rationale") or chosen.get("strategy_label") or ""),
                    }, origin="doctor")
            ward_svc._audit("orders.regimen_applied", actual_cid, who_p, {"optionId": option_id, "lines": len(orders.active(sheet))})
            ward_svc._after(actual_cid, before)
            return ward_svc.sheet(actual_cid)

    @staticmethod
    def _is_strictly_clean_line(ln: dict, role: str) -> bool:
        if ln.get("removed") or ln.get("confirm", {}).get(role) or ln.get("highAlert") or ln.get("edited") or ln.get("safetyChanged"):
            return False
        safety = ln.get("safety") or {}
        return safety.get("status") == "ok" and not safety.get("findings")

    def confirm_all_safe(self, ward_svc: Any, cid: str, who: Union[Principal, str], dwell_time_ms: int = 0) -> dict:
        who_p = orders._coerce_principal(who)
        orders._need(who_p.role, *orders.SIGNERS)
        if dwell_time_ms < 0:
            raise OrderError("Thời gian rà duyệt (dwell_time_ms) không hợp lệ", 400)
        with ward_svc._lock:
            actual_cid = ward_svc._resolve_cid(cid)
            sheet = ward_svc.sheets[actual_cid]
            before = sheet["status"]
            clean_lines = [ln for ln in sheet["lines"] if self._is_strictly_clean_line(ln, who_p.role)]
            if not clean_lines:
                raise OrderError("Không có dòng y lệnh nào sạch tuyệt đối (0 cảnh báo, không phải thuốc nguy cơ cao) để xác nhận nhanh.", 400)
            confirmed_items = [ln.get("drug") or ln.get("text") or ln["id"] for ln in clean_lines if orders.confirm(sheet, ln["id"], who_p, True)]
            skipped_count = sum(1 for ln in orders.active(sheet) if not ln.get("confirm", {}).get(who_p.role))
            ward_svc._audit("orders.confirm_all_safe", actual_cid, who_p, {"confirmedCount": len(confirmed_items), "skippedCount": skipped_count, "dwellMs": dwell_time_ms})
            if ward_svc._ai_store:
                try:
                    enc_id = ward_svc.cases.get(actual_cid, {}).get("encounterId") or actual_cid
                    ward_svc._ai_store.record_audit_event(
                        tenant_id="default_hospital", encounter_id=enc_id, gate_id="GATE_4",
                        proposal_payload={"confirmed_items": confirmed_items, "skipped": skipped_count},
                        kg_version="4.1", rule_version="4.1", actor_role=who_p.role, decision="APPROVED", dwell_time_ms=int(dwell_time_ms),
                    )
                except Exception as exc:
                    logger.debug("ThinAIStore dwell_time audit skipped: %s", exc)
            ward_svc._after(actual_cid, before)
            return {"sheet": ward_svc.sheet(actual_cid), "confirmed_count": len(confirmed_items), "confirmed_items": confirmed_items, "skipped_count": skipped_count, "dwell_time_ms": int(dwell_time_ms)}

    @staticmethod
    def _evaluate_kdigo_oliguria(urine_val: float, weight_kg: float, weight_assumed: bool, oliguria_hours: Optional[float] = None) -> Optional[dict]:
        ml_kg_hr = round(urine_val / max(weight_kg, 1.0), 2)
        if ml_kg_hr >= 0.5:
            return None
        confirmed_kdigo = oliguria_hours is not None and oliguria_hours >= 6.0
        prefix = f"CẢNH BÁO THIỂU NIỆU KDIGO AKI (>= {oliguria_hours:g}h)" if confirmed_kdigo else "THEO DÕI THIỂU NIỆU KDIGO SỚM (chưa đủ mốc >= 6h)"
        return {
            "triggered": True, "confirmed_6h": confirmed_kdigo,
            "kdigo_duration_status": "CONFIRMED_6H" if confirmed_kdigo else "EARLY_WARNING_PENDING_6H",
            "stage": "KDIGO_AKI_OLIGURIA_ALERT", "urine_output_ml_hr": urine_val, "ml_per_kg_hr": ml_kg_hr,
            "weight_kg": weight_kg, "weight_assumed": weight_assumed,
            "message": f"{prefix}: Nước tiểu Foley {urine_val:g} mL/giờ ({ml_kg_hr} mL/kg/giờ < 0,5) — Đề nghị Bác sĩ đánh giá tưới máu thận & rà soát thuốc độc thận.",
            "recommended_actions": [
                "Kiểm tra thông thoáng sonde Foley & đánh giá thể tích tuần hoàn",
                "Theo dõi lượng nước tiểu đủ khung >= 6 giờ theo tiêu chuẩn KDIGO",
                "Chỉ định Creatinine / Điện giải đồ & rà soát nhóm thuốc độc thận (NSAID, ACEi/ARB, Aminoglycoside)",
            ],
        }

    def record_bedside_vitals(self, ward_svc: Any, cid: str, vitals_payload: Dict[str, Any], who: Union[Principal, str]) -> dict:
        who_p = orders._coerce_principal(who)
        with ward_svc._lock:
            actual_cid = ward_svc._resolve_cid(cid)
            c = ward_svc.case(actual_cid)
            v = c.setdefault("vitals", {})
            for k in ("temp", "hr", "sbp", "dbp", "rr", "spo2"):
                if vitals_payload.get(k) is not None:
                    v[k] = vitals_payload[k]
            if vitals_payload.get("weight_kg") is not None:
                c["weightKg"] = float(vitals_payload["weight_kg"])
            aki_alert: Optional[Dict[str, Any]] = None
            urine_ml_hr = vitals_payload.get("urine_output_ml_hr")
            if urine_ml_hr is not None:
                urine_val = float(urine_ml_hr)
                weight_kg = float(vitals_payload.get("weight_kg") or c.get("weightKg") or 60.0)
                v["urine_output_ml_hr"] = urine_val
                v["urine_ml_per_kg_hr"] = round(urine_val / max(weight_kg, 1.0), 2)
                aki_alert = self._evaluate_kdigo_oliguria(urine_val, weight_kg, not bool(vitals_payload.get("weight_kg") or c.get("weightKg")))
                c["aki_oliguria_alert"] = aki_alert
                if aki_alert is not None:
                    reqs = ward_svc.requests.setdefault(actual_cid, [])
                    if not any(r.get("source") == "kdigo_foley_guard" and r.get("status") == "open" for r in reqs):
                        reqs.append({"id": f"R{len(reqs) + 1}", "text": aki_alert["message"], "status": "open", "at": orders.now(), "lineId": None, "authority": {"authority": "ORDER_REQUIRED", "matched": ["thieu_nieu_kdigo_aki"]}, "source": "kdigo_foley_guard"})
            ward_svc._audit("vitals.bedside_recorded", actual_cid, who_p, {"akiTriggered": bool(aki_alert), "hasFoley": urine_ml_hr is not None}, aggregate="CaseRecord")
            return {"record": self.enrich_case_record(c, ward_svc.record(actual_cid), ward_svc.sheets[actual_cid]), "aki_alert": aki_alert}

    def record_clinician_feedback(self, ward_svc: Any, cid: str, *, target_type: str, target_id: str, rating: str, note: str, who: Union[Principal, str]) -> dict:
        who_p = orders._coerce_principal(who)
        actual_cid = ward_svc._resolve_cid(cid)
        enc_id = ward_svc.cases.get(actual_cid, {}).get("encounterId") or actual_cid
        action = ClinicianAction.ACCEPTED if rating == "up" else ClinicianAction.REJECTED
        gate_id = {"regimen": "GATE_4", "diagnosis": "GATE_3", "step_down": "GATE_6", "care_note": "GATE_5"}.get(target_type, "GATE_4")
        fb = self._get_feedback_store().record_feedback(
            encounter_id=enc_id, gate_id=gate_id, actor_id=who_p.user_id, actor_role=who_p.role,
            action=action, ai_proposed_data={"target_type": target_type, "target_id": target_id}, clinical_notes=note[:300] if note else None,
        )
        return {"ok": True, "feedback_id": fb.feedback_id, "gate_id": gate_id, "action": fb.action.value}

