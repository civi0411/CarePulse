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

from core.contracts import GATE_MAPPING, GATE_ORDER, GateStatus
from core.infrastructure.fsm.gates import GATES

__all__ = ["GateStatus", "GATE_ORDER", "GATE_MAPPING", "GATES"]

