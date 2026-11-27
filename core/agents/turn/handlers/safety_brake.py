"""Safety Brake & Titration Handler (ICLSHandler — ATC-Driven, Zero Inline Imports)."""
from __future__ import annotations

from core.agents.turn.handlers.base import ICLSHandler
from core.agents.turn.models import OrderDiffItem, TurnExecutionState
from core.domain.evidence import NursingMARDiffInstruction, PharmacistExceptionTicket
from core.domain.paraclinical import LOINCCanonicalResolver
from core.infrastructure.kg.drug_normalizer import DrugNormalizer

_NSAID_ATC_PREFIX = ("M01A",)
_RENAL_ADJUST_KEYWORDS = ("levofloxacin", "meropenem", "vancomycin", "pregabalin")
_K_SPARING_KEYWORDS = ("spironolactone", "enalapril", "perindopril", "losartan", "kcl")
_QT_PROLONGING_ATC = ("J01MA", "J01FA", "N05AD", "A04AA", "C01BD")
_QT_FALLBACK_KEYWORDS = ("levofloxacin", "ciprofloxacin", "azithromycin", "clarithromycin", "haloperidol")
_ANTICOAG_WARFARIN_KEYWORDS = ("warfarin", "sintrom", "acenocoumarol")
_BLEEDING_ATC_PREFIX = ("B01A", "M01A")
_BLEEDING_FALLBACK_KEYWORDS = ("aspirin", "clopidogrel", "ticagrelor", "warfarin", "heparin", "enoxaparin", "ibuprofen", "meloxicam", "diclofenac")
_TDM_KEYWORDS = ("vancomycin", "amikacin", "gentamicin")


def _matches_atc_or_name(drug_name: str, atc_prefixes: tuple[str, ...], fallback_keywords: tuple[str, ...]) -> bool:
    low = drug_name.lower()
    if any(k in low for k in fallback_keywords):
        return True
    norm = DrugNormalizer.normalize(drug_name)
    atc = str(norm.get("atc_code") or "").upper()
    return bool(atc and atc.startswith(atc_prefixes))


class SafetyBrakeHandler(ICLSHandler):
    """Cơ chế 2: Phanh an toàn KDIGO AKI, Renal, Kali, QTc, INR, TDM & Dengue Giảm tiểu cầu nặng."""

    @property
    def handler_name(self) -> str:
        return "safety_brake"

    def handle(self, state: TurnExecutionState) -> None:
        self._apply_bundle_layers(state)
        self._apply_renal_brake(state)
        self._apply_hyperkalemia_brake(state)
        self._apply_qtc_brake(state)
        self._apply_inr_brake(state)
        self._apply_dengue_platelet_brake(state)
        self._apply_tdm_review(state)

    @staticmethod
    def _hold_order(state: TurnExecutionState, order: object, disc_reason: str, hold_reason: str, action_required: str, source_id: str) -> None:
        oid = getattr(order, "id", "") or ""
        iname = getattr(order, "item_name", "")
        state.order_diffs.append(
            OrderDiffItem(
                action="DISCONTINUE",
                drug_name=iname,
                current_regimen=getattr(order, "dose", None),
                reason=disc_reason,
                supporting_fact_ids=[state.event.event_id],
                supersedes_order_id=oid,
            )
        )
        state.nursing_mar_diffs.append(
            NursingMARDiffInstruction(
                instruction_type="AUTO_HOLD_DOSE",
                order_id=oid,
                drug_name=iname,
                reason=hold_reason,
                action_required=action_required,
                priority="STAT",
                source_id=source_id,
            )
        )
        state.triggers_selective_409 = True

    def _apply_bundle_layers(self, state: TurnExecutionState) -> None:
        l1 = state.bundle.get("layer_1_sanity", {})
        if l1.get("status") == "IMPLAUSIBLE_SAMPLE_ERROR":
            state.safety_alerts.append({"type": "IMPLAUSIBLE_SAMPLE_ERROR", "message": l1.get("detail")})

        for rf in state.bundle.get("layer_2_panic_red_flags", []):
            state.safety_alerts.append(rf)

        l3 = state.bundle.get("layer_3_longitudinal_delta", {})
        if l3.get("delta_status") != "KDIGO_AKI_SURGE":
            return

        state.triggers_selective_409 = True
        state.safety_alerts.append({
            "type": "CRITICAL_KDIGO_AKI_SURGE",
            "stage": l3.get("kdigo_stage"),
            "value": state.event.value,
            "message": l3.get("message"),
        })
        state.pharmacy_tickets.append(
            PharmacistExceptionTicket(
                ticket_type="AKI_POLYPHARMACY_REVIEW",
                encounter_id=state.encounter.encounter_id,
                drug_name="Phác đồ thuốc đào thải qua thận",
                clinical_rationale=l3.get("message", "Tổn thương thận cấp KDIGO."),
                urgency="EMERGENCY",
                suggested_action="Dừng ngay phác đồ SADMANS và hội chẩn Thận - Lọc máu.",
                source_id="src-kdigo-aki-2012",
            )
        )
        for trig in state.bundle.get("layer_5_pharmacotherapy_triggers", []):
            if trig.get("action") == "HOLD_SADMANS":
                state.nursing_mar_diffs.append(
                    NursingMARDiffInstruction(
                        instruction_type="AUTO_HOLD_DOSE",
                        order_id=trig.get("order_id", ""),
                        drug_name=trig.get("drug_name", ""),
                        reason=f"KDIGO AKI ({l3.get('kdigo_stage')}): Tăng Creatinine {l3.get('delta_abs_umol')} µmol/L. Soft-hold SADMANS.",
                        action_required="Khóa cữ thuốc trên MAR, không cấp phát và báo Bác sĩ điều trị.",
                        priority="STAT",
                        source_id="src-kdigo-aki-2012",
                    )
                )

    def _apply_renal_brake(self, state: TurnExecutionState) -> None:
        val = state.event.value
        if not LOINCCanonicalResolver.matches(state.event.code, "egfr", "creatinine") or val is None or val >= 30.0:
            return

        state.safety_alerts.append({
            "type": "CRITICAL_RENAL_BRAKE",
            "code": state.event.code,
            "value": val,
            "message": f"eGFR = {val:.1f} mL/phút (< 30). Kích hoạt phanh an toàn thận!",
        })
        state.triggers_selective_409 = True
        state.pharmacy_tickets.append(
            PharmacistExceptionTicket(
                ticket_type="AKI_POLYPHARMACY_REVIEW",
                encounter_id=state.encounter.encounter_id,
                drug_name="Phác đồ thuốc đào thải qua thận",
                clinical_rationale=f"eGFR tụt xuống {val:.1f} mL/phút (< 30). Nguy cơ tích lũy độc tính và suy thận cấp tiến triển.",
                urgency="EMERGENCY",
                suggested_action="Thẩm định toàn diện danh mục thuốc, giảm liều các thuốc đào thải qua thận và dừng ngay các phối hợp độc thận.",
                source_id="src-by-ams-2020",
            )
        )
        for o in state.encounter.orders:
            if _matches_atc_or_name(o.item_name, _NSAID_ATC_PREFIX, ("meloxicam", "celecoxib", "ibuprofen", "ketorolac")):
                self._hold_order(
                    state,
                    o,
                    f"Đình chỉ khẩn cấp NSAID do eGFR = {val:.1f} mL/phút (nguy cơ hoại tử ống thận cấp).",
                    f"eGFR = {val:.1f} mL/phút (< 30). Soft-hold NSAID trên MAR.",
                    "Khóa cữ NSAID trên MAR, không cấp phát và báo bác sĩ điều trị.",
                    "src-nurse-cp03",
                )
            elif any(adj in o.item_name.lower() for adj in _RENAL_ADJUST_KEYWORDS):
                state.order_diffs.append(
                    OrderDiffItem(
                        action="ADJUST_DOSE",
                        drug_name=o.item_name,
                        current_regimen=o.dose,
                        proposed_regimen="Chỉnh liều theo eGFR < 30 mL/phút (giảm 50% liều hoặc giãn khoảng cách liều)",
                        intent="TARGETED",
                        reason=f"Chức năng thận suy giảm (eGFR = {val:.1f}). Hiệu chỉnh liều chống tích lũy độc tính.",
                        supporting_fact_ids=[state.event.event_id],
                        supersedes_order_id=o.id,
                    )
                )

    def _apply_hyperkalemia_brake(self, state: TurnExecutionState) -> None:
        val = state.event.value
        if not LOINCCanonicalResolver.matches(state.event.code, "potassium") or val is None or val <= 5.5:
            return
        state.safety_alerts.append({
            "type": "CRITICAL_HYPERKALEMIA_BRAKE",
            "value": val,
            "message": f"Kali máu = {val:.1f} mmol/L (> 5.5). Nguy cơ loạn nhịp thất!",
        })
        for o in state.encounter.orders:
            if _matches_atc_or_name(o.item_name, ("C09A", "C09C", "C03DA"), _K_SPARING_KEYWORDS):
                self._hold_order(
                    state,
                    o,
                    f"Ngưng khẩn cấp thuốc giữ Kali do Kali máu = {val:.1f} mmol/L.",
                    f"Kali máu = {val:.1f} mmol/L (> 5.5). Nguy cơ loạn nhịp thất.",
                    "Soft-hold ngay cữ thuốc giữ Kali trên MAR.",
                    "src-nurse-cp03",
                )

    def _apply_qtc_brake(self, state: TurnExecutionState) -> None:
        val = state.event.value
        if not LOINCCanonicalResolver.matches(state.event.code, "qtc") or val is None or val <= 500.0:
            return
        state.safety_alerts.append({
            "type": "CRITICAL_QTC_PROLONGATION",
            "value": val,
            "message": f"Khoảng QTc = {val:.0f} ms (> 500 ms). Nguy cơ xoắn đỉnh (Torsades de pointes)!",
        })
        for o in state.encounter.orders:
            if _matches_atc_or_name(o.item_name, _QT_PROLONGING_ATC, _QT_FALLBACK_KEYWORDS):
                self._hold_order(
                    state,
                    o,
                    f"Đình chỉ khẩn cấp thuốc kéo dài QT do QTc = {val:.0f} ms. Đề xuất đổi sang nhóm kháng sinh an toàn tim mạch.",
                    f"Khoảng QTc = {val:.0f} ms (> 500 ms). Nguy cơ xoắn đỉnh.",
                    "Soft-hold cữ thuốc kéo dài QT trên MAR, theo dõi monitor tim liên tục.",
                    "src-nurse-cp03",
                )

    def _apply_inr_brake(self, state: TurnExecutionState) -> None:
        val = state.event.value
        if not LOINCCanonicalResolver.matches(state.event.code, "inr") or val is None or val < 4.0:
            return
        state.safety_alerts.append({
            "type": "CRITICAL_INR_BLEEDING_RISK",
            "value": val,
            "message": f"INR = {val:.1f} (>= 4.0). Nguy cơ xuất huyết nghiêm trọng!",
        })
        for o in state.encounter.orders:
            if _matches_atc_or_name(o.item_name, ("B01AA",), _ANTICOAG_WARFARIN_KEYWORDS):
                self._hold_order(
                    state,
                    o,
                    f"Tạm ngưng khẩn cấp kháng đông do INR = {val:.1f} >= 4.0.",
                    f"INR = {val:.1f} (>= 4.0). Nguy cơ xuất huyết cao.",
                    "Soft-hold ngay cữ kháng đông trên MAR, theo dõi dấu hiệu chảy máu.",
                    "src-nurse-cp03",
                )

    def _apply_dengue_platelet_brake(self, state: TurnExecutionState) -> None:
        cl = state.event.code.lower()
        val = state.event.value
        if cl not in ("777-3", "plt", "platelets", "tiểu cầu") or val is None or val >= 50.0:
            return
        state.safety_alerts.append({
            "type": "CRITICAL_THROMBOCYTOPENIA_BLEEDING_BRAKE",
            "value": val,
            "message": f"Tiểu cầu giảm nặng ({val:.1f} G/L < 50 G/L). Cấm NSAIDs, Aspirin & chống đông!",
        })
        for o in state.encounter.orders:
            if _matches_atc_or_name(o.item_name, _BLEEDING_ATC_PREFIX, _BLEEDING_FALLBACK_KEYWORDS):
                self._hold_order(
                    state,
                    o,
                    f"Ngừng khẩn cấp thuốc gây xuất huyết do tiểu cầu = {val:.1f} G/L (< 50 G/L).",
                    f"Tiểu cầu = {val:.1f} G/L (< 50 G/L). Soft-hold thuốc chống đông/NSAIDs.",
                    "Khóa cữ thuốc trên MAR, theo dõi xuất huyết niêm mạc và báo bác sĩ.",
                    "SRC_BYT_DENGUE_2023",
                )

    def _apply_tdm_review(self, state: TurnExecutionState) -> None:
        code_lower = state.event.code.lower()
        active_meds = [o.item_name.lower() for o in state.encounter.orders if o.status == "active"]
        has_tdm = any(any(t in m for t in _TDM_KEYWORDS) for m in active_meds)
        is_renal_event = LOINCCanonicalResolver.matches(state.event.code, "egfr", "creatinine")
        if has_tdm and (is_renal_event or any(k in code_lower for k in ("vancomycin", "trough", "peak", "amikacin", "gentamicin"))):
            state.pharmacy_tickets.append(
                PharmacistExceptionTicket(
                    ticket_type="TDM_DOSING_REQUIRED",
                    encounter_id=state.encounter.encounter_id,
                    drug_name="Vancomycin / Aminoglycoside",
                    clinical_rationale=f"Biến cố cận lâm sàng ({state.event.name}) kích hoạt quy trình TDM cá thể hóa liều dùng AUC/MIC.",
                    suggested_action="Dược sĩ lâm sàng tính toán AUC24h và kiến nghị liều mục tiêu AUC 400-600 mg.h/L theo Hướng dẫn QĐ 5631/QĐ-BYT.",
                    urgency="PRIORITY",
                    source_id="src-by-ams-2020",
                )
            )

