"""
Clinical Turn Engine (v4.1 — Multi-Agent Intelligence Layer).
Động cơ Chuyển trạng thái Lâm sàng động theo Cận lâm sàng (T_0 -> T_1 -> T_k):
- Tiếp nhận sự kiện CLS (LIS, RIS, AST, ECG) từ DerivedTimeline
- Thực thi 4 cơ chế: Confirm/Pivot, Safety Brake, Empirical->Targeted, Trajectory
- Phân định thẩm quyền Tier A (tự động tính diff) vs Tier C (PENDING_CLINICIAN_CONFIRM)
- Cơ chế Rút lại/Đính chính (Retraction/Correction) kết quả CLS với Selective Stale Invalidation
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
import yaml

from pydantic import BaseModel, Field

from core.agents.turn.handlers import (
    AntimicrobialStewardshipHandler,
    ContinuityAndMARHandler,
    DiagnosticPivotHandler,
    ICLSHandler,
    SafetyBrakeHandler,
)
from core.agents.turn.models import (
    CLSEvent,
    CLSSourceTier,
    CLSTriggerResult,
    DiagnosisCertainty,
    DiagnosisDiff,
    OrderDiffItem,
    OrderIntent,
    TurnExecutionState,
)
from core.clinical_domains.doctor.disposition import load_disease_card
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
from core.clinical_domains.alert_fatigue_policy import alert_fatigue_policy
from core.clinical_domains.doctor.bayesian_ddx import bayesian_ddx_engine
from core.clinical_domains.scoring import scoring_registry
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
)
from core.domain.evidence import (
    ContinuityAndDischargeGateItem,
    NursingMARDiffInstruction,
    PharmacistExceptionTicket,
)
from core.domain.timeline import DerivedTimeline
from core.infrastructure.kg.service import ClinicalKnowledgeGraphService, kg_service
from core.infrastructure.repositories.thin_ai_store import ThinAIStore

logger = logging.getLogger("ClinicalTurnEngine")
_CLS_TRIGGERS_CACHE: Optional[List[Dict[str, Any]]] = None


def _load_cls_triggers() -> List[Dict[str, Any]]:
    global _CLS_TRIGGERS_CACHE
    if _CLS_TRIGGERS_CACHE is not None:
        return _CLS_TRIGGERS_CACHE
    try:
        cls_file = Path(__file__).resolve().parents[2] / "knowledge" / "shared_standards" / "cls_triggers.yaml"
        if cls_file.exists():
            with open(cls_file, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                _CLS_TRIGGERS_CACHE = data.get("cls_triggers", [])
                return _CLS_TRIGGERS_CACHE
    except Exception as e:
        logger.debug("CLS triggers load skipped: %s", e)
    _CLS_TRIGGERS_CACHE = []
    return _CLS_TRIGGERS_CACHE

# Re-export models for backward compatibility
__all__ = [
    "CLSSourceTier",
    "DiagnosisCertainty",
    "OrderIntent",
    "CLSEvent",
    "DiagnosisDiff",
    "OrderDiffItem",
    "CLSTriggerResult",
    "ClinicalTurnEngine",
]


# -------------------------------------------------------------------------
# 2. Clinical Turn Engine Core Class
# -------------------------------------------------------------------------

class ClinicalTurnEngine:
    """Động cơ xử lý chuyển trạng thái lâm sàng theo dòng sự kiện cận lâm sàng."""

    def __init__(
        self,
        safety_grid: Optional[DeterministicSafetyGrid] = None,
        kg_service_instance: Optional[ClinicalKnowledgeGraphService] = None,
        thin_ai_store: Optional[ThinAIStore] = None,
        handlers: Optional[List[ICLSHandler]] = None,
    ):
        from core.domain.ports import get_drug_safety_checker

        resolved_grid = safety_grid or get_drug_safety_checker()
        self.safety_grid = resolved_grid if isinstance(resolved_grid, DeterministicSafetyGrid) else DeterministicSafetyGrid()
        self.kg_service = kg_service_instance or kg_service
        self.thin_ai_store = thin_ai_store
        self.handlers: List[ICLSHandler] = handlers or [
            DiagnosticPivotHandler(),
            SafetyBrakeHandler(),
            AntimicrobialStewardshipHandler(),
            ContinuityAndMARHandler(),
        ]
        self.cls_triggers: List[Dict[str, Any]] = _load_cls_triggers()

    def process_cls_event(
        self,
        encounter: Encounter,
        event: CLSEvent,
        timeline: Optional[DerivedTimeline] = None,
    ) -> CLSTriggerResult:
        """Điểm vào xử lý duy nhất cho mọi sự kiện cận lâm sàng trả về."""
        now_iso = datetime.now(timezone.utc).isoformat()
        tl = timeline or DerivedTimeline.build(encounter)

        # 1. Kiểm tra cơ chế Rút lại / Đính chính (Retraction / Correction)
        if event.status == "retracted" or event.supersedes_fact_id:
            return self._handle_cls_retraction(encounter, event, tl, now_iso)

        # 2. Xử lý phân cấp thẩm quyền Tier C (Mô hình AI dự đoán)
        if event.tier == "TIER_C_AI_MODEL":
            enc_id = getattr(encounter, "encounter_id", None) or getattr(encounter, "id", "")
            try:
                from core.domain.ports import resolve_port
                tier_c_enabled = resolve_port("kill_switch").is_enabled("enable_tier_c_vision")
            except Exception as e:
                logger.error("KillSwitch check failed (fail-closed) for enable_tier_c_vision: %s", e)
                return CLSTriggerResult(
                    event_id=event.event_id,
                    encounter_id=enc_id,
                    processed_at=now_iso,
                    tier=event.tier,
                    status="IGNORED_BY_KILL_SWITCH",
                    safety_alerts=[{"level": "warning", "message": "Không thể xác minh Kill Switch; chặn xử lý Tier C theo nguyên tắc an toàn Fail-Closed."}],
                )
            if not tier_c_enabled:
                return CLSTriggerResult(
                    event_id=event.event_id,
                    encounter_id=enc_id,
                    processed_at=now_iso,
                    tier=event.tier,
                    status="IGNORED_BY_KILL_SWITCH",
                    safety_alerts=[{"level": "info", "message": "Sự kiện Tier C AI Model bị bỏ qua do Kill Switch an toàn đang tắt tính năng này."}],
                )
            return self._handle_tier_c_proposal(encounter, event, now_iso)

        # 3. Xử lý Tier A (Cận lâm sàng chính thức từ LIS/RIS/AST)
        return self._evaluate_tier_a_triggers(encounter, event, tl, now_iso)

    def apply_cls_triggers(
        self,
        encounter: Encounter,
        event: CLSEvent,
        timeline: Optional[DerivedTimeline] = None,
    ) -> CLSTriggerResult:
        """Alias cho process_cls_event tuân thủ hợp đồng giao diện."""
        return self.process_cls_event(encounter, event, timeline)

    def evaluate_cls_order_prerequisites(
        self,
        encounter: Encounter,
        service_requests: List[Dict[str, Any]],
        timeline: Optional[DerivedTimeline] = None,
    ) -> Dict[str, Any]:
        """
        Kiểm tra tiền điều kiện trước khi thực hiện các chỉ định Cận lâm sàng (Pre-Analytical Prerequisites):
        1. Cấy máu: Kiểm tra lấy máu trước liều kháng sinh đầu tiên (< 45 phút).
        2. Chụp CT cản quang: Kiểm tra eGFR < 45 mL/phút (bù dịch) và tạm ngưng Metformin 48h.
        3. Chọc dò / Sinh thiết xâm lấn: Kiểm tra INR <= 1.5, Tiểu cầu >= 50,000 và đuôi PK kháng đông.
        """
        from core.agents.turn.prerequisites import PrerequisiteOrderChecker
        return PrerequisiteOrderChecker.evaluate(encounter, service_requests, timeline)

    # ---------------------------------------------------------------------
    # Internal Handlers
    # ---------------------------------------------------------------------

    def _handle_cls_retraction(
        self,
        encounter: Encounter,
        event: CLSEvent,
        tl: DerivedTimeline,
        now_iso: str,
    ) -> CLSTriggerResult:
        """Xử lý sự kiện thu hồi hoặc đính chính kết quả xét nghiệm sai."""
        retracted_fact_id = event.supersedes_fact_id or event.event_id
        logger.warning(
            f"CLS Retraction received for Encounter {encounter.encounter_id}, Fact {retracted_fact_id}"
        )

        # Selective Stale Invalidation: Hủy các y lệnh nháp chưa ký và đánh dấu đề xuất trong ThinAIStore là STALE
        invalidated_draft_ids: List[str] = []
        for o in encounter.orders:
            if o.status == "draft":
                invalidated_draft_ids.append(o.id or o.item_name)

        if self.thin_ai_store:
            try:
                self.thin_ai_store.mark_proposals_stale(
                    encounter.encounter_id,
                    reason=f"Retraction of {retracted_fact_id}",
                )
            except Exception as e:
                logger.warning(f"Failed to mark proposals stale in ThinAIStore: {e}")

        # Kiểm tra xem y lệnh điều chỉnh đã được thực hiện trên MAR chưa
        urgent_toast: Optional[str] = None
        has_executed_meds = len(encounter.medication_administrations) > 0
        nursing_mar_diffs: List[NursingMARDiffInstruction] = []
        if has_executed_meds:
            urgent_toast = (
                f"CẢNH BÁO NGUY CẤP: Kết quả CLS '{event.name}' ({retracted_fact_id}) đã bị LIS thu hồi/đính chính. "
                f"Bệnh nhân đã có y lệnh thực hiện trên MAR. Bác sĩ & Điều dưỡng kiểm tra lại bệnh nhân khẩn cấp!"
            )
            nursing_mar_diffs.append(
                NursingMARDiffInstruction(
                    instruction_type="URGENT_RETRACTION_CHECK",
                    reason=f"Kết quả CLS '{event.name}' ({retracted_fact_id}) đã bị LIS thu hồi/đính chính.",
                    action_required="Kiểm tra ngay tình trạng lâm sàng bệnh nhân, đo lại sinh hiệu và đối chiếu y lệnh đã thực hiện trên MAR.",
                    priority="STAT",
                    source_id="src-nurse-cp03",
                )
            )

        return CLSTriggerResult(
            encounter_id=encounter.encounter_id,
            event_id=event.event_id,
            processed_at=now_iso,
            tier=event.tier,
            status="RETRACTION_PROCESSED",
            retracted_draft_order_ids=invalidated_draft_ids,
            urgent_toast_alert=urgent_toast,
            nursing_mar_diffs=nursing_mar_diffs,
            triggers_selective_409=True,
        )

    def _handle_tier_c_proposal(
        self,
        encounter: Encounter,
        event: CLSEvent,
        now_iso: str,
    ) -> CLSTriggerResult:
        """Tier C chỉ sinh gợi ý và yêu cầu bác sĩ ký duyệt trước khi vào TurnEngine."""
        prob = event.data_payload.get("probability", 0.0)
        finding = event.data_payload.get("predicted_finding", event.text_value or event.name)

        if self.thin_ai_store:
            try:
                is_active_inpatient = (
                    getattr(encounter, "encounter_type", "inpatient") == "inpatient"
                    or getattr(encounter, "status", "") == "ACTIVE_ON_WARD"
                    or bool(getattr(encounter, "bed_number", None))
                )
                self.thin_ai_store.save_proposal(
                    tenant_id=getattr(encounter, "tenant_id", "default_hospital"),
                    encounter_id=encounter.encounter_id,
                    gate_id="GATE_3",
                    proposal_type="AI_VISION_TRIAGE",
                    payload=event.model_dump(),
                    ttl_hours=24,
                    is_inpatient_active=is_active_inpatient,
                )
            except Exception as e:
                logger.warning(f"Failed to save AI proposal to ThinAIStore: {e}")

        return CLSTriggerResult(
            encounter_id=encounter.encounter_id,
            event_id=event.event_id,
            processed_at=now_iso,
            tier="TIER_C_AI_MODEL",
            status="PENDING_CLINICIAN_CONFIRM",
            urgent_toast_alert=(
                f"Phát hiện AI hỗ trợ ({event.name}): Nghi ngờ '{finding}' (độ tự tin {prob*100:.1f}%). "
                f"Vui lòng bác sĩ kiểm tra và bấm Xác nhận trước khi áp dụng phác đồ."
            ),
        )

    def build_paraclinical_bundle(
        self,
        encounter: Encounter,
        event: CLSEvent,
        tl: Optional[DerivedTimeline] = None,
    ) -> Dict[str, Any]:
        """Xây dựng Bó suy luận cận lâm sàng 6 lớp chuẩn mực (6-Layer Paraclinical Reasoning Bundle)."""
        code_lower = event.code.lower()
        val = event.value

        # Layer 1: Sanity Bounds & Physiological Plausibility
        l1_sanity = {"status": "PLAUSIBLE", "detail": "Giá trị nằm trong giới hạn sinh học tương thích sự sống"}
        if code_lower in ("k", "potassium", "kali") and val is not None:
            if val < 0.5 or val > 15.0:
                l1_sanity = {
                    "status": "IMPLAUSIBLE_SAMPLE_ERROR",
                    "detail": f"Nồng độ Kali {val} mmol/L không tương thích với sự sống, nghi ngờ vỡ hồng cầu hoặc lỗi mẫu thử",
                }
        elif ("creatinin" in code_lower or "2160-0" in code_lower) and val is not None:
            if val < 5.0 or val > 3000.0:
                l1_sanity = {
                    "status": "IMPLAUSIBLE_SAMPLE_ERROR",
                    "detail": f"Nồng độ Creatinine {val} µmol/L ngoài giới hạn phân tích thiết bị",
                }

        # Layer 2: Panic Values / Red Flags
        l2_red_flags = []
        if code_lower in ("k", "potassium", "kali") and val is not None:
            if val >= 6.0:
                l2_red_flags.append({
                    "code": "HYPERKALEMIA_PANIC",
                    "level": "CRITICAL",
                    "message": f"Kali máu nguy cấp = {val} mmol/L (>= 6.0), nguy cơ rung thất/ngừng tim",
                })
            elif val <= 2.5:
                l2_red_flags.append({
                    "code": "HYPOKALEMIA_PANIC",
                    "level": "CRITICAL",
                    "message": f"Hạ Kali máu nặng = {val} mmol/L (<= 2.5), nguy cơ xoắn đỉnh",
                })
        elif ("platelet" in code_lower or "777-3" in code_lower or code_lower == "plt") and val is not None:
            # Hỗ trợ cả hai đơn vị phổ biến: G/L (< 50) hoặc tế bào/µL (1000 <= val < 50000)
            unit_lower = str(getattr(event, "unit", "") or "").lower()
            is_ul_unit = "/ul" in unit_lower or "/µl" in unit_lower or "cells" in unit_lower or val >= 1000.0
            is_panic_plt = (val < 50000.0) if is_ul_unit else (val < 50.0)
            if is_panic_plt:
                l2_red_flags.append({
                    "code": "THROMBOCYTOPENIA_PANIC",
                    "level": "HIGH",
                    "message": f"Tiểu cầu giảm sâu ({val}), chống chỉ định thủ thuật xâm lấn",
                })

        # Layer 3: Longitudinal Delta (Delta Lab) & KDIGO AKI Surge
        l3_delta = {"delta_status": "STABLE", "details": None}
        if ("creatinin" in code_lower or "2160-0" in code_lower) and val is not None:
            from core.domain.paraclinical import LOINCCanonicalResolver
            prior_creat = (
                LOINCCanonicalResolver.get_value(getattr(encounter, "previous_labs", None), "creatinine")
                or LOINCCanonicalResolver.get_value(getattr(encounter, "lab_results", None), "creatinine")
                or LOINCCanonicalResolver.get_value(getattr(encounter, "labs", None), "creatinine")
            )
            if prior_creat is not None and prior_creat > 0:
                delta_abs = val - prior_creat
                delta_ratio = val / prior_creat
                if delta_abs >= 26.5 or delta_ratio >= 1.5:
                    stage = "STAGE_1"
                    if delta_ratio >= 3.0 or val >= 353.6:
                        stage = "STAGE_3"
                    elif delta_ratio >= 2.0:
                        stage = "STAGE_2"
                    l3_delta = {
                        "delta_status": "KDIGO_AKI_SURGE",
                        "kdigo_stage": stage,
                        "baseline_creatinine": prior_creat,
                        "current_creatinine": val,
                        "delta_abs_umol": round(delta_abs, 1),
                        "delta_ratio": round(delta_ratio, 2),
                        "message": (
                            f"Tổn thương thận cấp KDIGO {stage}: Creatinine tăng {delta_abs:.1f} µmol/L "
                            f"(tỷ lệ {delta_ratio:.2f}x so với nền {prior_creat} µmol/L)"
                        ),
                    }

        # Layer 4: Organ Function Scores
        l4_scores = {}
        if ("creatinin" in code_lower or "2160-0" in code_lower) and val is not None:
            is_male = str(getattr(encounter, "gender", "male")).lower() in ("male", "nam", "m")
            try:
                from core.clinical_domains.scoring import calculate_egfr_ckd_epi
                egfr_res = calculate_egfr_ckd_epi(
                    creatinine_umol_l=val,
                    age=getattr(encounter, "age", 50) or 50,
                    is_male=is_male,
                    is_pregnant=getattr(encounter, "is_pregnant", False),
                )
                l4_scores["egfr_ckd_epi"] = egfr_res
            except Exception as e:
                logger.debug("calculate_egfr_ckd_epi failed in turn engine bundle: %s", e)

        # Layer 5: Dynamic Pharmacotherapy Triggers (Hold SADMANS, Adjust Renally)
        l5_triggers = []
        is_aki = l3_delta.get("delta_status") == "KDIGO_AKI_SURGE"
        egfr_val = l4_scores.get("egfr_ckd_epi", {}).get("egfr")
        if is_aki or (egfr_val is not None and egfr_val < 30.0):
            for o in getattr(encounter, "orders", []):
                name = getattr(o, "item_name", "").lower()
                if any(sm in name for sm in ("metformin", "gliclazide", "glimepiride", "enalapril", "perindopril", "lisinopril", "losartan", "valsartan", "furosemide", "spironolactone", "meloxicam", "celecoxib", "ibuprofen", "dapagliflozin")):
                    l5_triggers.append({
                        "action": "HOLD_SADMANS",
                        "order_id": getattr(o, "id", ""),
                        "drug_name": getattr(o, "item_name", ""),
                        "rationale": "SADMANS sick-day rule: ngừng thuốc bảo vệ chức năng thận",
                    })
        if code_lower in ("k", "potassium", "kali") and val is not None and val >= 5.5:
            for o in getattr(encounter, "orders", []):
                name = getattr(o, "item_name", "").lower()
                if any(kd in name for kd in ("spironolactone", "enalapril", "perindopril", "losartan", "kcl")):
                    l5_triggers.append({
                        "action": "HOLD_K_RETAINING",
                        "order_id": getattr(o, "id", ""),
                        "drug_name": getattr(o, "item_name", ""),
                        "rationale": "Kali máu >= 5.5 mmol/L: ngừng thuốc giữ Kali",
                    })

        # Layer 6: Required Counter-Measure Orders
        l6_counter_measures = []
        if is_aki:
            l6_counter_measures.append({
                "type": "FLUID_RESUSCITATION",
                "recommendation": "Truyền Natri Clorid 0.9% 500ml trong 2-4 giờ (trừ khi có phù phổi/suy tim sung huyết)",
                "mandatory": True,
            })
            l6_counter_measures.append({
                "type": "NEPHROLOGY_CONSULT",
                "recommendation": "Hội chẩn Chuyên khoa Thận - Lọc máu trong vòng 12-24 giờ",
                "mandatory": True,
            })
        if code_lower in ("k", "potassium", "kali") and val is not None and val >= 6.0:
            l6_counter_measures.append({
                "type": "CARDIAC_MEMBRANE_STABILIZATION",
                "recommendation": "Calci gluconat 10% 10ml tiêm tĩnh mạch chậm trong 2-3 phút",
                "mandatory": True,
            })
            l6_counter_measures.append({
                "type": "INTRACELLULAR_K_SHIFT",
                "recommendation": "Insulin Regular 10 UI pha trong Glucose 20% 100ml truyền tĩnh mạch trong 30 phút",
                "mandatory": True,
            })
            l6_counter_measures.append({
                "type": "STAT_ECG",
                "recommendation": "Điện tâm đồ 12 chuyển đạo khẩn theo dõi sóng T nhọn, khoảng PR kéo dài",
                "mandatory": True,
            })

        # Panel Interpretations (4+ Plug-in IPanelInterpreter Flowcharts)
        labs_for_panels = dict(encounter.labs or {})
        labs_for_panels.update(encounter.lab_results or {})
        if event.code and val is not None:
            labs_for_panels[event.code] = val
        try:
            from core.agents.turn.interpreters import (
                default_multimodal_dispatcher,
                default_panel_registry,
            )
            from core.domain.paraclinical import ParaclinicalInputBundle

            active_meds = list(getattr(encounter, "active_medications", []) or [])
            panel_results = [
                p.model_dump()
                for p in default_panel_registry.evaluate_applicable(
                    labs=labs_for_panels,
                    patient_context={"active_medications": active_meds},
                )
            ]
            curr_dx = encounter.primary_diagnosis
            multimodal_packet = default_multimodal_dispatcher.evaluate(
                ParaclinicalInputBundle(
                    labs=labs_for_panels,
                    imaging_reports=list(getattr(encounter, "imaging_reports", []) or []),
                    functional_endoscopy_reports=list(getattr(encounter, "functional_endoscopy_reports", []) or []),
                    microbiology_ast=list(getattr(encounter, "microbiology_ast", []) or []),
                    pathology_reports=list(getattr(encounter, "pathology_reports", []) or []),
                    vitals=encounter.vital_signs.model_dump() if getattr(encounter, "vital_signs", None) else {},
                    active_medications=active_meds,
                    icd10=curr_dx.icd10 if curr_dx else "",
                    age=getattr(encounter, "age", None),
                )
            ).model_dump()
        except Exception as e:
            logger.debug("PanelInterpreter evaluation skipped: %s", e)
            panel_results = []
            multimodal_packet = {}

        return {
            "layer_1_sanity": l1_sanity,
            "layer_2_panic_red_flags": l2_red_flags,
            "layer_3_longitudinal_delta": l3_delta,
            "layer_4_organ_function_scores": l4_scores,
            "layer_5_pharmacotherapy_triggers": l5_triggers,
            "layer_6_counter_measures": l6_counter_measures,
            "panel_interpretations": panel_results,
            "multimodal_packet": multimodal_packet,
        }

    def _evaluate_tier_a_triggers(
        self,
        encounter: Encounter,
        event: CLSEvent,
        tl: DerivedTimeline,
        now_iso: str,
    ) -> CLSTriggerResult:
        """Điều phối chuỗi OOP ICLSHandler cho nguồn Tier A và phân bổ 5 đích lâm sàng."""
        curr_diag = encounter.primary_diagnosis
        curr_icd10 = curr_diag.icd10 if curr_diag else "J18.9"
        card = load_disease_card(curr_icd10)
        gates = card.get("cls_decision_gates", {}) if card else {}
        bundle = self.build_paraclinical_bundle(encounter, event, tl)

        state = TurnExecutionState(
            encounter=encounter,
            event=event,
            timeline=tl,
            curr_icd10=curr_icd10,
            card=card,
            gates=gates,
            bundle=bundle,
            thin_ai_store=self.thin_ai_store,
        )
        for handler in self.handlers:
            handler.handle(state)

        candidate_conditions = [
            {"icd10": curr_icd10, "condition_name_vi": getattr(curr_diag, "condition_name_vi", curr_icd10)}
        ]
        if state.diag_diff and state.diag_diff.new_icd10 != curr_icd10:
            candidate_conditions.append({
                "icd10": state.diag_diff.new_icd10,
                "condition_name_vi": state.diag_diff.new_title,
            })

        cls_labs = {}
        cls_imaging = []
        if event.modality in ("blood_lab", "urine_lab") and event.value is not None:
            cls_labs[event.code] = event.value
        elif event.modality in ("imaging", "functional"):
            cls_imaging.append(event.code)

        bayesian_state = bayesian_ddx_engine.compute_posteriors(
            candidate_conditions=candidate_conditions,
            positive_findings=[s.lower() for s in getattr(encounter, "symptoms", [])],
            lab_findings=cls_labs,
            imaging_findings=cls_imaging,
        )
        if state.diag_diff:
            b_cand = bayesian_state.get_candidate(state.diag_diff.new_icd10)
            if b_cand:
                state.diag_diff.bayesian_posterior = b_cand.posterior_probability
                state.diag_diff.post_test_odds = b_cand.post_test_odds

        labs_all = dict(encounter.labs or {})
        labs_all.update(encounter.lab_results or {})
        if event.modality in ("blood_lab", "urine_lab") and event.value is not None:
            labs_all[event.code] = event.value

        scoring_res = scoring_registry.evaluate_all(
            vitals=encounter.vitals,
            labs=labs_all,
            context={
                "age": getattr(encounter, "age", 50),
                "gender": getattr(encounter, "gender", "male"),
                "is_pregnant": getattr(encounter, "is_pregnant", False),
                "symptoms": getattr(encounter, "symptoms", []),
            },
            icd10=state.diag_diff.new_icd10 if state.diag_diff else curr_icd10,
        )
        triaged_alerts = alert_fatigue_policy.triage_alerts(state.safety_alerts)

        return CLSTriggerResult(
            encounter_id=encounter.encounter_id,
            event_id=event.event_id,
            processed_at=now_iso,
            tier="TIER_A_CERTIFIED",
            status="SUCCESS_COMMITTED",
            diagnosis_diff=state.diag_diff,
            order_diffs=state.order_diffs,
            safety_alerts=state.safety_alerts,
            nursing_mar_diffs=state.nursing_mar_diffs,
            pharmacy_tickets=state.pharmacy_tickets,
            continuity_gates=state.continuity_gates,
            triggers_selective_409=state.triggers_selective_409,
            paraclinical_bundle=bundle,
            scoring_results=[s.model_dump() for s in scoring_res],
            bayesian_belief_state=bayesian_state.model_dump(),
            alert_triaged_result=triaged_alerts.model_dump(),
        )
