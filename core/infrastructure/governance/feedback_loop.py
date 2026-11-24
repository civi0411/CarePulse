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

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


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

    def __init__(self):
        self._records: List[ClinicalFeedbackRecord] = []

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
    ) -> ClinicalFeedbackRecord:
        """Ghi nhận một phản hồi từ nhân viên y tế tại Human Gate."""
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

