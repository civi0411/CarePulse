"""
Clinical Alert Fatigue Mitigation Policy (Chống bão hòa Cảnh báo Lâm sàng).

Tuân thủ khuyến cáo của Hội Tin học Y tế Hoa Kỳ (AMIA) và Bộ Y tế:
1. Phân tầng 4 Cấp độ Hiển thị Cảnh báo:
   - LEVEL_1_HARD_STOP: Nguy hiểm tính mạng tức thì (DDI tối khẩn, dị ứng sốc phản vệ, vỡ tạng).
     -> Bắt buộc dừng phác đồ, không thể ghi đè (Un-overridable Hard Stop).
   - LEVEL_2_INTERRUPTIVE: Cảnh báo nghiêm trọng (Chỉnh liều eGFR suy thận, DDI Major, quá liều).
     -> Modal/Banner màu cam ngắt quãng, bắt buộc chọn lý do lâm sàng (Override Reason).
   - LEVEL_3_INLINE: Cảnh báo mức độ vừa (DDI Moderate, nhắc nhở theo dõi sinh hiệu/điện giải).
     -> Hiển thị nhẹ nhàng (Inline Badge/Toast) trong đơn thuốc, không chặn luồng thao tác.
   - LEVEL_4_SILENT_AUDIT: Cảnh báo nhẹ/lý thuyết (DDI Minor, lưu ý dược lực học).
     -> Ghi nhận ngầm vào Event Store/Audit Log, không làm phiền bác sĩ/điều dưỡng.
2. Alert Budget & Deduplication:
   - Ngưỡng ngân sách: Tối đa 3 cảnh báo ngắt quãng (Interruptive) trên một lượt thao tác y lệnh.
   - Gom nhóm (Deduplication / Grouping): Gộp các cảnh báo cùng hệ cơ quan (ví dụ: Đa độc tính thận).
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AlertSeverityLevel(str, Enum):
    LEVEL_1_HARD_STOP = "LEVEL_1_HARD_STOP"
    LEVEL_2_INTERRUPTIVE = "LEVEL_2_INTERRUPTIVE"
    LEVEL_3_INLINE = "LEVEL_3_INLINE"
    LEVEL_4_SILENT_AUDIT = "LEVEL_4_SILENT_AUDIT"


class ClinicalAlert(BaseModel):
    """Một cảnh báo an toàn lâm sàng đã được chuẩn hóa phân tầng."""
    alert_id: str
    level: AlertSeverityLevel
    category: str  # DDI, RENAL, ALLERGY, PREGNANCY, BHYT, LAB_PANIC
    title_vi: str
    message_vi: str
    affected_items: List[str] = Field(default_factory=list)
    clinical_justification_required: bool = False
    is_hard_stop: bool = False
    source_guideline: str = ""
    group_key: Optional[str] = None


class AlertTriagedResult(BaseModel):
    """Kết quả phân loại và kiểm soát ngân sách cảnh báo an toàn."""
    hard_stops: List[ClinicalAlert] = Field(default_factory=list)
    interruptive_alerts: List[ClinicalAlert] = Field(default_factory=list)
    inline_alerts: List[ClinicalAlert] = Field(default_factory=list)
    silent_audit_logs: List[ClinicalAlert] = Field(default_factory=list)
    suppressed_count: int = 0
    total_raw_alerts: int = 0
    has_hard_stop: bool = False


class AlertFatiguePolicy:
    """Chính sách giảm thiểu bão hòa cảnh báo và tối ưu hóa sự chú ý lâm sàng."""

    def __init__(self, max_interruptive_budget: int = 3):
        self.max_interruptive_budget = max_interruptive_budget

    def classify_severity(self, raw_alert: Dict[str, Any]) -> AlertSeverityLevel:
        """Phân cấp độ nghiêm trọng của cảnh báo thô."""
        sev = str(raw_alert.get("severity") or raw_alert.get("level") or "").upper()
        a_type = str(raw_alert.get("type") or "").upper()
        msg = str(raw_alert.get("message") or "").lower()

        # Level 1: Hard Stop
        if (
            sev in ("CRITICAL", "CONTRAINDICATED", "HARD_BLOCK", "FATAL")
            or raw_alert.get("is_hard_stop")
            or "chống chỉ định tuyệt đối" in msg
            or "tử vong" in msg
            or "liềm hơi" in msg
            or "tràn khí áp lực" in msg
        ):
            return AlertSeverityLevel.LEVEL_1_HARD_STOP

        # Level 2: Interruptive
        if (
            sev in ("MAJOR", "HIGH", "SEVERE", "EMERGENCY")
            or "chỉnh liều" in msg
            or "egfr" in msg
            or "quá liều" in msg
            or "kdiga" in msg
        ):
            return AlertSeverityLevel.LEVEL_2_INTERRUPTIVE

        # Level 3: Inline
        if sev in ("MODERATE", "WARNING", "MEDIUM") or "theo dõi" in msg:
            return AlertSeverityLevel.LEVEL_3_INLINE

        # Level 4: Silent Audit
        return AlertSeverityLevel.LEVEL_4_SILENT_AUDIT

    def triage_alerts(self, raw_alerts: List[Dict[str, Any]]) -> AlertTriagedResult:
        """
        Phân loại, gom nhóm và lọc ngân sách cho danh sách cảnh báo.
        Đảm bảo không bao giờ bỏ sót Hard Stop, đồng thời ngăn chặn Alert Fatigue.
        """
        hard_stops: List[ClinicalAlert] = []
        interruptive: List[ClinicalAlert] = []
        inline: List[ClinicalAlert] = []
        silent: List[ClinicalAlert] = []

        seen_groups: Dict[str, ClinicalAlert] = {}
        total = len(raw_alerts)

        for idx, raw in enumerate(raw_alerts):
            lvl = self.classify_severity(raw)
            a_id = raw.get("id") or f"alert-{idx+1}"
            cat = raw.get("category") or raw.get("type") or "SAFETY"
            title = raw.get("title") or raw.get("type") or "Cảnh báo an toàn"
            msg = raw.get("message") or raw.get("detail") or ""
            items = raw.get("affected_items") or ([raw.get("drug")] if raw.get("drug") else [])

            # Tạo group_key để gộp các cảnh báo cùng bản chất
            grp_key = f"{cat}_{lvl.value}"

            alert_obj = ClinicalAlert(
                alert_id=a_id,
                level=lvl,
                category=cat,
                title_vi=title,
                message_vi=msg,
                affected_items=items,
                clinical_justification_required=(lvl == AlertSeverityLevel.LEVEL_2_INTERRUPTIVE),
                is_hard_stop=(lvl == AlertSeverityLevel.LEVEL_1_HARD_STOP),
                source_guideline=raw.get("source_id", ""),
                group_key=grp_key,
            )

            if lvl == AlertSeverityLevel.LEVEL_1_HARD_STOP:
                hard_stops.append(alert_obj)
            elif lvl == AlertSeverityLevel.LEVEL_2_INTERRUPTIVE:
                # Nếu đã có cảnh báo cùng nhóm, gom danh sách thuốc ảnh hưởng
                if grp_key in seen_groups:
                    parent = seen_groups[grp_key]
                    for item in items:
                        if item not in parent.affected_items:
                            parent.affected_items.append(item)
                    parent.message_vi += f" | {msg}"
                else:
                    seen_groups[grp_key] = alert_obj
                    interruptive.append(alert_obj)
            elif lvl == AlertSeverityLevel.LEVEL_3_INLINE:
                inline.append(alert_obj)
            else:
                silent.append(alert_obj)

        # Áp dụng Alert Budget cho nhóm Interruptive
        suppressed_count = 0
        if len(interruptive) > self.max_interruptive_budget:
            # Chuyển bớt các cảnh báo vượt ngân sách sang tầng Inline để giảm phiền nhiễu
            overflow = interruptive[self.max_interruptive_budget:]
            interruptive = interruptive[:self.max_interruptive_budget]
            suppressed_count = len(overflow)
            for item in overflow:
                item.level = AlertSeverityLevel.LEVEL_3_INLINE
                item.clinical_justification_required = False
                inline.append(item)

        return AlertTriagedResult(
            hard_stops=hard_stops,
            interruptive_alerts=interruptive,
            inline_alerts=inline,
            silent_audit_logs=silent,
            suppressed_count=suppressed_count,
            total_raw_alerts=total,
            has_hard_stop=len(hard_stops) > 0,
        )


# Global singleton policy instance
alert_fatigue_policy = AlertFatiguePolicy()

