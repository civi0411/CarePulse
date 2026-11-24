"""Diagnostic Confirm & Pivot Handler (ICLSHandler)."""
from __future__ import annotations

from core.agents.turn.handlers.base import ICLSHandler
from core.agents.turn.models import DiagnosisDiff, OrderDiffItem, TurnExecutionState
from core.domain.evidence import ContinuityAndDischargeGateItem


class DiagnosticPivotHandler(ICLSHandler):
    """Cơ chế 1: Confirm/Pivot chẩn đoán từ Hình ảnh, ECG, Dengue NS1/PLT, Ruột thừa & Gút."""

    @property
    def handler_name(self) -> str:
        return "diagnostic_pivot"

    def handle(self, state: TurnExecutionState) -> None:
        event = state.event
        curr_icd10 = state.curr_icd10
        curr_diag = state.encounter.primary_diagnosis
        text_desc = f"{event.code} {event.name} {event.text_value or ''}".lower()

        if event.modality in ("imaging", "functional"):
            self._handle_imaging_pivot(state, curr_icd10, curr_diag, text_desc)
        elif event.modality in ("blood_lab", "fluid_lab"):
            if ("ns1" in text_desc or "dengue" in text_desc) and any(p in text_desc for p in ("pos", "dương", "+")):
                state.diag_diff = DiagnosisDiff(
                    action="PIVOT",
                    previous_icd10=curr_icd10,
                    new_icd10="A97.1",
                    new_title="Sốt xuất huyết Dengue có dấu hiệu cảnh báo",
                    certainty="CONFIRMED",
                    supporting_fact_ids=[event.event_id],
                    rationale="Test nhanh Dengue NS1 dương tính xác nhận Sốt xuất huyết Dengue (QĐ 2760/QĐ-BYT).",
                )
            elif ("urat" in text_desc or "urate" in text_desc) and any(p in text_desc for p in ("pos", "dương", "+")):
                state.diag_diff = DiagnosisDiff(
                    action="CONFIRM",
                    previous_icd10=curr_icd10,
                    new_icd10="M10.0",
                    new_title="Cơn viêm khớp Gút cấp",
                    certainty="CONFIRMED",
                    supporting_fact_ids=[event.event_id],
                    rationale="Soi dịch khớp thấy tinh thể urat khẳng định Cơn viêm khớp Gút cấp.",
                )

    def _handle_imaging_pivot(
        self, state: TurnExecutionState, curr_icd10: str, curr_diag: object, text_desc: str
    ) -> None:
        event = state.event
        matched_pivot = False
        target_icd, target_name, target_dept = "", "", ""

        for pt in state.gates.get("pivot_triggers", []):
            keywords = [k.lower() for k in pt.get("source_keywords", [])]
            if any(kw in text_desc for kw in keywords):
                matched_pivot = True
                target_icd = pt.get("target_icd10", "K26.5")
                target_name = pt.get("target_condition_name", "Thủng tạng rỗng")
                target_dept = pt.get("target_department", "surgery")
                break

        if not matched_pivot:
            pivot_rules = (
                (("find_pneumoperitoneum_free_air", "liềm hơi", "khí tự do", "hơi tự do"), "K26.5", "Thủng tạng rỗng (Liềm hơi dưới hoành)", "surgery"),
                (("find_pneumothorax_tension", "tràn khí màng phổi áp lực", "tràn khí áp lực"), "J93.0", "Tràn khí màng phổi áp lực", "thoracic_surgery"),
                (("find_ecg_st_elevation_stemi", "stemi", "st chênh lên"), "I21.0", "Nhồi máu cơ tim ST chênh lên (Code STEMI)", "cardiology_cath_lab"),
                (("find_brain_hemorrhage_intracranial", "xuất huyết não", "xuất huyết nội sọ"), "I61.9", "Xuất huyết nội sọ", "neurosurgery"),
                (("find_us_appendicitis", "viêm ruột thừa"), "K35.8", "Viêm ruột thừa cấp", "surgery"),
            )
            for kws, icd, name, dept in pivot_rules:
                if any(k in text_desc for k in kws):
                    matched_pivot, target_icd, target_name, target_dept = True, icd, name, dept
                    break

        if matched_pivot:
            state.diag_diff = DiagnosisDiff(
                action="PIVOT",
                previous_icd10=curr_icd10,
                new_icd10=target_icd,
                new_title=target_name,
                certainty="PIVOTED",
                supporting_fact_ids=[event.event_id],
                rationale=f"Kết quả {event.modality.upper()} '{event.name}' xác nhận {target_name}. Lật chẩn đoán và chuyển khoa {target_dept.upper()}.",
                target_department=target_dept,
            )
            state.order_diffs.append(
                OrderDiffItem(
                    action="DISCONTINUE",
                    drug_name="Toàn bộ phác đồ Nội khoa ban đầu",
                    reason=f"Chuyển phác đồ cấp cứu sang chuyên khoa {target_dept.upper()} do lật chẩn đoán sang {target_name}.",
                    supporting_fact_ids=[event.event_id],
                )
            )
            state.order_diffs.append(
                OrderDiffItem(
                    action="ADD_NEW",
                    drug_name="Gói dịch truyền hồi sức & Kháng sinh dự phòng ngoại khoa",
                    intent="RESCUE",
                    reason=f"Chuẩn bị can thiệp phẫu thuật khẩn cấp cho {target_name}.",
                    supporting_fact_ids=[event.event_id],
                )
            )
            state.continuity_gates.append(
                ContinuityAndDischargeGateItem(
                    gate_type="PERIOPERATIVE_HANDOVER",
                    description=f"Bàn giao phẫu thuật cấp cứu ({target_name}): Đảo ngược kháng đông, nhịn ăn uống hoàn toàn, lập 2 đường truyền lớn, dự trù máu.",
                    status="BLOCKED",
                    handover_notes=f"Lật chẩn đoán sang {target_name}. Khóa xuất viện và đình chỉ phác đồ nội khoa cũ.",
                )
            )
            state.triggers_selective_409 = True
            self._append_perioperative_anticoag_reversals(state)
            return

        if curr_diag and getattr(curr_diag, "certainty", None) == "WORKING":
            if any(kw in text_desc for kw in ("đông đặc", "thâm nhiễm", "pneumonia", "consolidation")):
                title = getattr(curr_diag, "title", curr_icd10)
                state.diag_diff = DiagnosisDiff(
                    action="CONFIRM",
                    previous_icd10=curr_icd10,
                    new_icd10=curr_icd10,
                    new_title=title,
                    certainty="CONFIRMED",
                    supporting_fact_ids=[event.event_id],
                    rationale=f"X-quang ngực thẳng xác nhận tổn thương đông đặc thùy phổi phù hợp với {title}.",
                )

    @staticmethod
    def _append_perioperative_anticoag_reversals(state: TurnExecutionState) -> None:
        encounter = state.encounter
        active_med_names = [o.item_name.lower() for o in encounter.orders if o.status == "active"]
        active_med_names += [m.lower() for m in encounter.active_medications]
        for tail in getattr(state.timeline, "active_pk_tails", []):
            active_med_names.append(tail.drug_name.lower())

        ev_id = state.event.event_id
        reversals = (
            (("warfarin",), "Phytomenadione (Vitamin K1) 10mg IV + Phức hợp 4F-PCC 25-50 IU/kg", "Hóa giải khẩn cấp Warfarin cho phẫu thuật cấp cứu bụng (CONF-SURG-WARFARIN)."),
            (("heparin", "enoxaparin"), "Protamine sulfate 1mg trung hòa 100 IU UFH / 1mg Enoxaparin", "Trung hòa Heparin chuẩn bị phẫu thuật cấp cứu (CONF-SURG-HEPARIN)."),
            (("dabigatran",), "Idarucizumab (Praxbind) 5g IV", "Giải độc đặc hiệu Dabigatran cho cấp cứu ngoại khoa (CONF-SURG-DABIGATRAN)."),
            (("rivaroxaban", "apixaban"), "Andexanet alfa / Phức hợp 4F-PCC 50 IU/kg IV", "Hóa giải thuốc ức chế yếu tố Xa cho cấp cứu ngoại khoa (CONF-SURG-FACTOR-XA)."),
        )
        for tokens, drug_name, reason in reversals:
            if any(t in m for m in active_med_names for t in tokens):
                state.order_diffs.append(OrderDiffItem(action="ADD_NEW", drug_name=drug_name, intent="RESCUE", reason=reason, supporting_fact_ids=[ev_id]))

        has_asp = any("aspirin" in m for m in active_med_names)
        has_p2y = any(p in m for m in active_med_names for p in ("clopidogrel", "ticagrelor", "prasugrel"))
        if has_asp and has_p2y:
            state.order_diffs.append(
                OrderDiffItem(
                    action="ADD_NEW",
                    drug_name="Truyền khối tiểu cầu (Platelet transfusion) + Hội chẩn Tim mạch - Ngoại (MDT Hemostasis)",
                    intent="RESCUE",
                    reason="DAPT KHÔNG CÓ CHẤT GIẢI ĐỘC ĐẶC HIỆU (NO antidote). Tuyệt đối không dùng Idarucizumab, Andexanet hay Protamine (CONF-SURG-DAPT).",
                    supporting_fact_ids=[ev_id],
                )
            )

