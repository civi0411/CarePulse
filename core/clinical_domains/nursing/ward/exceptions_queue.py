"""Hàng đợi ngoại lệ Dược lâm sàng (STAT, Override, QĐ 5631, CLS) cho WardService."""
from __future__ import annotations

from typing import Any, Union

from core.domain.ports import Principal
from core.clinical_domains.nursing.ward import orders
from core.clinical_domains.nursing.ward.orders import OrderError


class PharmacistExceptionQueueMixin:
    """Mixin quản lý hàng đợi ngoại lệ Dược lâm sàng & duyệt hậu kiểm NĐ 131."""

    _QD5631_RESTRICTED_ABX = (
        "meropenem", "imipenem", "ertapenem", "vancomycin", "linezolid",
        "colistin", "piperacillin", "cefepime", "ceftazidime", "levofloxacin", "moxifloxacin",
    )

    def _collect_case_tickets(self, cid: str, sheet: dict, seen: set[str], ts_now: str) -> list[dict]:
        case = self.cases.get(cid, {})
        enc_id = case.get("encounterId") or cid
        out: list[dict] = []

        for t in sheet.get("post_audit_tickets", []):
            tid = str(t.get("ticket_id") or "")
            if not tid or tid in seen:
                continue
            seen.add(tid)
            rev = self.exception_reviews.get(tid, {})
            out.append({
                "ticket_id": tid, "case_id": cid, "encounter_id": enc_id,
                "ticket_type": t.get("ticket_type") or ("STAT_POST_AUDIT" if "STAT" in tid else "DOCTOR_HARD_STOP_OVERRIDE"),
                "priority": t.get("priority", "HIGH"),
                "drug_name": t.get("drug_name") or ", ".join(t.get("drugs", [])),
                "reason": t.get("clinical_rationale") or t.get("reason") or "",
                "created_at": t.get("created_at") or sheet.get("createdAt") or ts_now,
                "status": rev.get("status", "PENDING_REVIEW" if t.get("status", "PENDING") == "PENDING" else "REVIEWED"),
                "reviewed_by": rev.get("reviewed_by"), "reviewed_at": rev.get("reviewed_at"),
                "review_action": rev.get("action"), "review_note": rev.get("note"),
                "recommended_dose": rev.get("recommended_dose"),
            })

        for t in case.get("exception_tickets", []):
            tid = str(t.get("ticket_id") or "")
            if not tid or tid in seen:
                continue
            seen.add(tid)
            rev = self.exception_reviews.get(tid, {})
            out.append({
                "ticket_id": tid, "case_id": cid, "encounter_id": enc_id,
                "ticket_type": t.get("category") or "AMS_RESTRICTED_ANTIBIOTIC",
                "priority": t.get("priority", "HIGH"),
                "drug_name": t.get("drug_name") or "",
                "reason": t.get("summary_vi") or t.get("reason") or "",
                "created_at": t.get("created_at") or ts_now,
                "status": rev.get("status", "PENDING_REVIEW"),
                "reviewed_by": rev.get("reviewed_by"), "reviewed_at": rev.get("reviewed_at"),
                "review_action": rev.get("action"), "review_note": rev.get("note"),
                "recommended_dose": rev.get("recommended_dose"),
            })

        for ln in orders.active(sheet):
            if ln.get("kind") != "drug":
                continue
            drug_l = (ln.get("drug") or "").lower()
            if any(ab in drug_l for ab in self._QD5631_RESTRICTED_ABX):
                tid = f"TICKET-QD5631-{cid}-{ln['id']}"
                if tid in seen:
                    continue
                seen.add(tid)
                rev = self.exception_reviews.get(tid, {})
                out.append({
                    "ticket_id": tid, "case_id": cid, "encounter_id": enc_id,
                    "ticket_type": "AMS_RESTRICTED_ANTIBIOTIC", "priority": "HIGH",
                    "drug_name": ln.get("drug", ""),
                    "reason": f"Kháng sinh cần quản lý theo QĐ 5631/QĐ-BYT ({ln.get('dose', '')} {ln.get('route', '')} {ln.get('frequency', '')})".strip(),
                    "created_at": sheet.get("officialAt") or sheet.get("createdAt") or ts_now,
                    "status": rev.get("status", "PENDING_REVIEW"),
                    "reviewed_by": rev.get("reviewed_by"), "reviewed_at": rev.get("reviewed_at"),
                    "review_action": rev.get("action"), "review_note": rev.get("note"),
                    "recommended_dose": rev.get("recommended_dose"),
                })
        return out

    def list_pharmacist_exceptions(self) -> list[dict]:
        """Tổng hợp hàng đợi ngoại lệ bất đồng bộ cho Dược sĩ lâm sàng."""
        with self._lock:
            items: list[dict] = []
            seen: set[str] = set()
            ts_now = orders.now()
            for cid, sheet in self.sheets.items():
                items.extend(self._collect_case_tickets(cid, sheet, seen, ts_now))
            items.sort(key=lambda x: (0 if x["status"] == "PENDING_REVIEW" else 1, x["created_at"]))
            return items

    def review_pharmacist_exception(
        self,
        ticket_id: str,
        who: Union[Principal, str],
        action: str = "confirm_safe",
        note: str = "",
        recommended_dose: str = "",
    ) -> dict:
        """Dược sĩ ghi nhận hậu kiểm hoặc gửi khuyến nghị chỉnh liều 1 chạm về Bác sĩ."""
        from core.clinical_domains.nursing.ward.service import clean

        who = orders._coerce_principal(who)
        if who.role not in ("doctor_drug", "doctor_order", "system"):
            raise OrderError("Chỉ Dược sĩ lâm sàng hoặc Bác sĩ có quyền duyệt hàng đợi ngoại lệ", 403)
        if action not in ("confirm_safe", "recommend_adjustment"):
            raise OrderError("Hành động hậu kiểm phải là 'confirm_safe' hoặc 'recommend_adjustment'", 400)

        with self._lock:
            target = next((t for t in self.list_pharmacist_exceptions() if t["ticket_id"] == ticket_id), None)
            if not target:
                raise OrderError(f"Không tìm thấy ticket ngoại lệ '{ticket_id}'", 404)

            reviewed_at = orders.now()
            clean_note, clean_dose = clean(note, 500), clean(recommended_dose, 200)
            self.exception_reviews[ticket_id] = {
                "status": "REVIEWED", "reviewed_by": who.user_id, "reviewed_at": reviewed_at,
                "action": action, "note": clean_note, "recommended_dose": clean_dose,
            }
            cid = target["case_id"]
            sheet = self.sheets.get(cid)
            if sheet:
                for t in sheet.get("post_audit_tickets", []):
                    if t.get("ticket_id") == ticket_id:
                        t.update(status="REVIEWED", reviewed_by=who.user_id, reviewed_at=reviewed_at)

            forwarded_request = None
            if action == "recommend_adjustment" and cid in self.requests:
                rec_text = f"[Khuyến nghị Dược lâm sàng · {target['drug_name']}]"
                if clean_dose:
                    rec_text += f" Đề xuất liều: {clean_dose}."
                if clean_note:
                    rec_text += f" Lý do: {clean_note}"
                forwarded_request = {
                    "id": f"PHARM-REC-{len(self.requests[cid]) + 1}",
                    "text": rec_text, "status": "open", "at": reviewed_at, "lineId": None,
                    "authority": {"authority": "ORDER_REQUIRED", "matched": ["chinh_lieu_duoc_lam_sang"]},
                    "source": "pharmacist_exception_queue", "ticket_id": ticket_id,
                }
                self.requests[cid].append(forwarded_request)

            self._audit("pharmacist.exception_reviewed", cid, who, {
                "ticketId": ticket_id, "action": action, "forwardedToDoctor": forwarded_request is not None,
            })
            return {
                **target, "status": "REVIEWED", "reviewed_by": who.user_id, "reviewed_at": reviewed_at,
                "review_action": action, "review_note": clean_note, "recommended_dose": clean_dose,
                "forwarded_request": forwarded_request,
            }

