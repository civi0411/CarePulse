"""
CarePulse Core Contracts & Clinical Gate Definitions.
"""
from typing import Dict, List

# BẢNG ÁNH XẠ CHÍNH THỨC CÁC CỔNG AN TOÀN LÂM SÀNG (HUMAN GATES)
# GHI CHÚ VỀ SỰ VẮNG MẶT CỦA GATE_1 VÀ GATE_2:
# - GATE_1 không tồn tại trong MVP vì giai đoạn Intake là bước nhập liệu hành chính & sinh hiệu ban đầu,
#   không có can thiệp điều trị hay chỉ định rủi ro cần gate chặn.
# - GATE_2 không tồn tại trong MVP vì việc phát hành kết quả xét nghiệm (Lab release) thuộc thẩm quyền
#   của hệ thống LIS/Khoa Xét nghiệm bên ngoài, nằm ngoài phạm vi phần mềm bệnh phòng.
GATE_MAPPING: Dict[str, str] = {
    "GATE_3": "diagnosis_accept",      # Bác sĩ xác nhận chẩn đoán chính & DDx
    "GATE_4": "treatment_approval",    # Duyệt đồng thuận 3 bên: Bác sĩ + Dược sĩ + Điều dưỡng
    "GATE_6": "morning_round",         # Đi buồng sáng: Điều dưỡng xác nhận & cập nhật task
    "GATE_5": "discharge_sign",        # Bác sĩ ký số xuất viện & hoàn tất hồ sơ bệnh án
}

# Thứ tự thực thi theo dòng thời gian lâm sàng:
GATE_ORDER: List[str] = ["GATE_3", "GATE_4", "GATE_6", "GATE_5"]

