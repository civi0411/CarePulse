"""
Human Gates Domain Models (Pure Domain Layer).
Định nghĩa trạng thái và điều kiện chuyển tiếp của 4 Cổng an toàn lâm sàng (Human Gates):
- GATE_3: Chốt Chẩn đoán ICD-10 (Bác sĩ)
- GATE_4: Thẩm định Y lệnh thuốc 3 bên (Bác sĩ, Dược sĩ, Điều dưỡng)
- GATE_6: Lập và tích chọn Kế hoạch Chăm sóc (Điều dưỡng)
- GATE_5: Phê duyệt và Ký số Xuất viện (Bác sĩ)
Tuân thủ Bất biến số 2: Zero Auto-Approve.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
import yaml
from pydantic import BaseModel

from core.contracts import GATE_MAPPING, GATE_ORDER, GateStatus


class GateConfig(BaseModel):
    name: str
    approvers: List[str]
    timeout_hours: Optional[int] = None
    auto_approve: bool = False
    on_timeout: str = "escalate"
    required_actions: List[str] = ["accept", "edit", "reject"]
    audit_fields: List[str] = []
    approval_mode: str = "single"  # "single" or "all_required"
    reset_on_edit: bool = False


def _load_gate_configs() -> Dict[str, GateConfig]:
    """Tải cấu hình Human Gates từ config/gates.yaml."""
    config_file = Path(__file__).resolve().parents[2] / "config" / "gates.yaml"
    if config_file.exists():
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                return {gid: GateConfig(**cfg) for gid, cfg in data.get("gates", {}).items()}
        except Exception:
            pass
    return {}


GATES: Dict[str, GateConfig] = _load_gate_configs() or {
    "GATE_3": GateConfig(
        name="diagnosis_accept",
        approvers=["attending_physician"],
        timeout_hours=24,
        auto_approve=False,
        on_timeout="escalate",
        required_actions=["accept", "edit", "reject"],
        audit_fields=["approved_condition_id", "override_reason"],
        approval_mode="single"
    ),
    "GATE_4": GateConfig(
        name="treatment_approval",
        approvers=["attending_physician", "charge_nurse"],
        timeout_hours=4,
        auto_approve=False,
        on_timeout="escalate_to_head",
        required_actions=["accept", "edit", "reject"],
        reset_on_edit=True,
        audit_fields=["approved_care_plan_id", "each_approver", "edit_history"],
        approval_mode="all_required"
    ),
    "GATE_6": GateConfig(
        name="morning_round",
        approvers=["charge_nurse"],
        timeout_hours=2,
        auto_approve=False,
        on_timeout="continue_routine",
        required_actions=["accept", "adjust"],
        audit_fields=["nurse_notes", "adjustments_accepted"],
        approval_mode="single"
    ),
    "GATE_5": GateConfig(
        name="discharge_sign",
        approvers=["attending_physician"],
        timeout_hours=None,
        auto_approve=False,
        required_actions=["sign"],
        audit_fields=["signed_composition_id", "digital_signature"],
        approval_mode="single"
    )
}

__all__ = ["GateStatus", "GateConfig", "GATE_ORDER", "GATE_MAPPING", "GATES"]
