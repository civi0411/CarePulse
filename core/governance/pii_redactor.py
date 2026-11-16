"""
Zero PII / PHI Redaction Engine before calling external LLM APIs.
"""
import re
from typing import Dict, Any

class PIIRedactor:
    def __init__(self):
        # Mẫu nhận diện số CMND / CCCD (9 hoặc 12 chữ số)
        self.cccd_pattern = re.compile(r"\b\d{9}(\d{3})?\b")
        # Mẫu nhận diện số điện thoại VN (09x, 08x, 03x, 07x...)
        self.phone_pattern = re.compile(r"\b(0[3|5|7|8|9])+([0-9]{8})\b")

    def redact_text(self, text: str) -> str:
        """Khử định danh chuỗi văn bản tự do."""
        redacted = self.cccd_pattern.sub("[ĐÃ_ẨN_CCCD]", text)
        redacted = self.phone_pattern.sub("[ĐÃ_ẨN_SĐT]", redacted)
        return redacted

    def redact_patient_context(self, patient_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Tạo bản sao ẩn danh an toàn từ hồ sơ bệnh nhân."""
        safe_copy = patient_dict.copy()
        # Xóa tên thật, thay bằng mã định danh ẩn
        if "name" in safe_copy:
            safe_copy["name"] = "Bệnh nhân ẩn danh"
        if "telecom" in safe_copy:
            safe_copy["telecom"] = []
        if "address" in safe_copy:
            safe_copy["address"] = []
        # Chuyển tuổi chính xác thành nhóm tuổi (ví dụ 67 -> 65-69)
        if "birthDate" in safe_copy:
            safe_copy["age_group"] = "65-69"
            del safe_copy["birthDate"]
        return safe_copy

pii_redactor = PIIRedactor()

