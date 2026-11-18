"""
Release State Machine: 5 Mức Kiểm soát Phê duyệt AI Output.
"""
from enum import Enum

class ReleaseState(str, Enum):
    RELEASE = "release"                      # Tự động cho phép hiển thị trực tiếp (Rủi ro cực thấp)
    RESTRICTED = "restricted"                # Cho phép nhưng chỉ ở dạng tham chiếu / gợi ý (Rủi ro trung bình)
    ACTIVE_MONITORING = "active_monitoring"  # Cho phép nhưng cần theo dõi sát (Ví dụ: chỉnh task điều dưỡng)
    ROLLBACK = "rollback"                    # Phát hiện xung đột, bắt buộc quay về trạng thái an toàn trước
    HOLD = "hold"                            # Chặn hoàn toàn (Rủi ro cao / Bắt gặp DDI Critical)

def determine_release_state(risk_tier: str, confidence: float, has_hard_block: bool) -> ReleaseState:
    """Xác định mức phát hành của output AI."""
    if has_hard_block:
        return ReleaseState.HOLD
    if risk_tier == "high" or confidence < 0.6:
        return ReleaseState.HOLD
    if risk_tier == "medium":
        return ReleaseState.RESTRICTED
    if confidence >= 0.9:
        return ReleaseState.RELEASE
    return ReleaseState.ACTIVE_MONITORING

