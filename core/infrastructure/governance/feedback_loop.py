"""
Clinical Feedback Loop & Human Gate Analytics.

Thu thập, lưu trữ và phân tích dữ liệu phản hồi từ các Cổng Kiểm soát Con người (Human Gates):
- Theo dõi các hành động của Bác sĩ / Dược sĩ / Điều dưỡng đối với đề xuất của AI:
  + ACCEPTED: Chấp thuận nguyên bản không chỉnh sửa.
  + MODIFIED: Bác sĩ điều chỉnh liều, thay đổi loại thuốc hoặc bổ sung chẩn đoán.
  + REJECTED: Từ chối hoàn toàn đề xuất AI.
- Tính toán chỉ số chấp nhận lâm sàng (AI Acceptance Rate) và phân tích nguyên nhân chỉnh sửa (Override Reasons).
- Đóng vòng phản hồi (Closed Loop) phục vụ cải tiến bộ tri thức y khoa và an toàn hệ thống.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("ClinicalFeedbackStore")
_DEFAULT_THIN_AI_DB = Path(__file__).resolve().parents[3] / "data" / "ai_state" / "thin_ai_state.db"


class ClinicianAction(str, Enum):
    ACCEPTED = "ACCEPTED"
    MODIFIED = "MODIFIED"
    REJECTED = "REJECTED"


class ClinicalFeedbackRecord(BaseModel):
    """Bản ghi phản hồi chuyên môn lâm sàng tại Human Gates."""
    feedback_id: str
    encounter_id: str
    gate_id: str  # GATE_3, GATE_4, GATE_6, GATE_5
    actor_id: str
    actor_role: str  # doctor, pharmacist, nurse
    action: ClinicianAction
    ai_proposed_data: Dict[str, Any] = Field(default_factory=dict)
    clinician_approved_data: Dict[str, Any] = Field(default_factory=dict)
    override_reason: Optional[str] = None
    clinical_notes: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ClinicalFeedbackStore:
    """Kho lưu trữ và phân tích phản hồi lâm sàng tập trung."""

    def __init__(self, db_path: Optional[str | Path] = None):
        self._records: List[ClinicalFeedbackRecord] = []
        self._db_path = db_path
        self._store: Any = None

    def _get_store(self) -> Any:
        """Lazy-load ThinAIStore, persisting to thin_ai_state.db when available."""
        if self._store is None:
            try:
                from core.infrastructure.repositories.thin_ai_store import ThinAIStore

                use_disk = self._db_path is not None or (
                    _DEFAULT_THIN_AI_DB.parent.exists() and not os.getenv("PYTEST_CURRENT_TEST")
                )
                target_db = self._db_path or (_DEFAULT_THIN_AI_DB if use_disk else ":memory:")
                self._store = ThinAIStore(db_path=target_db)
            except Exception as exc:  # pragma: no cover
                logger.warning("ThinAIStore unavailable — feedback not persisted: %s", exc)
        return self._store

    def record_feedback(
        self,
        encounter_id: str,
        gate_id: str,
        actor_id: str,
        actor_role: str,
        action: ClinicianAction,
        ai_proposed_data: Optional[Dict[str, Any]] = None,
        clinician_approved_data: Optional[Dict[str, Any]] = None,
        override_reason: Optional[str] = None,
        clinical_notes: Optional[str] = None,
        feedback_id: Optional[str] = None,
        tenant_id: str = "default_demo_hospital",
    ) -> ClinicalFeedbackRecord:
        """Ghi nhận một phản hồi từ nhân viên y tế tại Human Gate và persist vào SQLite."""
        now_iso = datetime.now(timezone.utc).isoformat()
        f_id = feedback_id or f"fb-{abs(hash(encounter_id + gate_id + now_iso)) % 100000}"

        record = ClinicalFeedbackRecord(
            feedback_id=f_id,
            encounter_id=encounter_id,
            gate_id=gate_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            ai_proposed_data=ai_proposed_data or {},
            clinician_approved_data=clinician_approved_data or {},
            override_reason=override_reason,
            clinical_notes=clinical_notes,
            created_at=now_iso,
        )
        self._records.append(record)

        # Persist aggregated per-gate acceptance rate to thin_ai_state.db
        try:
            store = self._get_store()
            if store is not None:
                rate = self.get_acceptance_rate(gate_id=gate_id)
                notes = json.dumps({"override_reason": override_reason, "feedback_id": f_id}, ensure_ascii=False)
                store.record_metric(
                    tenant_id=tenant_id,
                    metric_name=f"acceptance_rate_{gate_id}",
                    metric_value=rate,
                    sample_size=len([r for r in self._records if r.gate_id == gate_id]),
                    notes=notes,
                )
        except Exception as exc:  # pragma: no cover
            logger.warning("Failed to persist feedback metric: %s", exc)

        return record

    def get_records_for_encounter(self, encounter_id: str) -> List[ClinicalFeedbackRecord]:
        """Lấy toàn bộ lịch sử phản hồi theo ca bệnh."""
        return [r for r in self._records if r.encounter_id == encounter_id]

    def get_acceptance_rate(self, gate_id: Optional[str] = None) -> float:
        """
        Tính tỷ lệ chấp thuận của AI (Tỷ lệ ACCEPTED).
        Công thức: Số ca ACCEPTED / Tổng số ca đã phản hồi (không tính trống).
        """
        filtered = self._records
        if gate_id:
            filtered = [r for r in filtered if r.gate_id == gate_id]

        if not filtered:
            return 1.0  # Mặc định khi chưa có dữ liệu

        accepted_count = sum(1 for r in filtered if r.action == ClinicianAction.ACCEPTED)
        return round(accepted_count / len(filtered), 4)

    def get_analytics_summary(self) -> Dict[str, Any]:
        """Tổng hợp chỉ số thống kê phản hồi lâm sàng."""
        total = len(self._records)
        if total == 0:
            return {
                "total_feedbacks": 0,
                "acceptance_rate": 1.0,
                "actions_breakdown": {"ACCEPTED": 0, "MODIFIED": 0, "REJECTED": 0},
                "common_override_reasons": [],
            }

        counts = {
            ClinicianAction.ACCEPTED.value: 0,
            ClinicianAction.MODIFIED.value: 0,
            ClinicianAction.REJECTED.value: 0,
        }
        reasons: Dict[str, int] = {}

        for r in self._records:
            counts[r.action.value] = counts.get(r.action.value, 0) + 1
            if r.override_reason:
                reasons[r.override_reason] = reasons.get(r.override_reason, 0) + 1

        sorted_reasons = sorted(reasons.items(), key=lambda x: x[1], reverse=True)

        return {
            "total_feedbacks": total,
            "acceptance_rate": round(counts[ClinicianAction.ACCEPTED.value] / total, 4),
            "actions_breakdown": counts,
            "common_override_reasons": [{"reason": r, "count": c} for r, c in sorted_reasons[:5]],
        }


# Global singleton instance
clinical_feedback_store = ClinicalFeedbackStore()

