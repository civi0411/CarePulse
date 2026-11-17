"""
Reset Policy for Collaborative Clinical Gate (GATE_4).
Bất kỳ sự chỉnh sửa y lệnh nào từ Bác sĩ đều lập tức thu hồi xác nhận của Dược sĩ và Điều dưỡng.
"""
from typing import Dict, Any, List
import logging

logger = logging.getLogger("ResetPolicy")

def apply_edit_reset_policy(care_plan: Dict[str, Any], editor_role: str) -> Dict[str, Any]:
    """Khi Bác sĩ sửa đổi CarePlan / MedicationRequest đã được duyệt một phần,
    toàn bộ các chữ ký duyệt trước đó phải được reset về trạng thái PENDING.
    """
    approvals = care_plan.get("approvals", {})
    if editor_role in ["attending_physician", "doctor"]:
        logger.warning("Doctor edited the care plan. Resetting Pharmacist and Nurse approvals to PENDING.")
        care_plan["approvals"] = {
            "doctor": True,
            "pharmacist": False,
            "nurse": False
        }
        care_plan["status"] = "draft"
        care_plan["requires_reapproval"] = True
    return care_plan

