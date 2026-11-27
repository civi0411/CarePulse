"""Continuity, Discharge Gate & Audit Handler (ICLSHandler)."""
from __future__ import annotations

import logging
from core.agents.turn.handlers.base import ICLSHandler
from core.agents.turn.models import TurnExecutionState
from core.domain.evidence import ContinuityAndDischargeGateItem
from core.domain.paraclinical import LOINCCanonicalResolver

logger = logging.getLogger("ClinicalTurnEngine.ContinuityHandler")


class ContinuityAndMARHandler(ICLSHandler):
    """Cơ chế 4: Theo dõi Lactate, Khóa cổng xuất viện GATE_5 khi còn CLS chờ & ghi ThinAIStore."""

    @property
    def handler_name(self) -> str:
        return "continuity_and_mar"

    def handle(self, state: TurnExecutionState) -> None:
        event = state.event
        if LOINCCanonicalResolver.matches(event.code, "lactate") and event.value is not None and event.value > 3.0:
            state.safety_alerts.append({
                "type": "ELEVATED_LACTATE_SEPSIS_WARNING",
                "value": event.value,
                "message": f"Lactate máu = {event.value:.1f} mmol/L (> 3.0). Dấu hiệu thiếu tưới máu mô tiến triển!",
            })

        pending_ids = getattr(state.timeline, "pending_workup_ids", [])
        if pending_ids:
            state.continuity_gates.append(
                ContinuityAndDischargeGateItem(
                    gate_type="PENDING_CRITICAL_WORKUP",
                    description=f"Còn {len(pending_ids)} chỉ định cận lâm sàng chưa có kết quả - Khóa GATE_5 (Xuất viện)",
                    status="BLOCKED",
                    pending_workup_ids=pending_ids,
                    handover_notes="Chờ kết quả xét nghiệm vi sinh/mô bệnh học trước khi hoàn tất hồ sơ xuất viện.",
                )
            )

        if state.thin_ai_store:
            try:
                audit_decision = "BLOCKED_BY_SAFETY" if state.safety_alerts else ("MODIFIED" if (state.diag_diff or state.order_diffs) else "APPROVED")
                state.thin_ai_store.record_audit_event(
                    tenant_id=getattr(state.encounter, "tenant_id", "default_hospital"),
                    encounter_id=state.encounter.encounter_id,
                    gate_id="GATE_4" if state.order_diffs else "GATE_3",
                    proposal_payload={
                        "event_id": event.event_id,
                        "code": event.code,
                        "diagnosis_diff": state.diag_diff.model_dump() if state.diag_diff else None,
                        "order_diffs_count": len(state.order_diffs),
                        "safety_alerts_count": len(state.safety_alerts),
                        "nursing_mar_diffs_count": len(state.nursing_mar_diffs),
                        "pharmacy_tickets_count": len(state.pharmacy_tickets),
                        "triggers_selective_409": state.triggers_selective_409,
                    },
                    kg_version="v4.1",
                    rule_version="cls_triggers_v4.1",
                    actor_role="CLINICAL_CO_PILOT",
                    decision=audit_decision,
                )
            except (OSError, RuntimeError, ValueError) as e:
                logger.warning("Failed to record audit event to ThinAIStore: %s", e)

