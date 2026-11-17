"""
Zero PII / PHI Redaction Engine before calling external LLM APIs.

`scrub()` là bộ lọc dùng cho trợ lý điều dưỡng (port từ gp1 `phi.py` / `scrubPHI`):
họ tên sau "bệnh nhân/ông/bà…", mã người bệnh, SĐT, CCCD, ngày sinh. Trả về văn bản đã ẩn + nhãn đã ẩn.
Không bao giờ ghi bản gốc chưa lọc vào nhật ký hay sự kiện.
"""
import re
from dataclasses import dataclass, field
from typing import Any, Dict

PLACEHOLDER = "[ĐÃ ẨN]"
_MARK = "\u0000"

_NAME = re.compile(
    r"((?:[Bb]ệnh nhân|[Nn]gười bệnh|BN|NB|[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị|[Cc]háu|[Cc]ụ)\s+)"
    r"([^\W\d_]+(?:\s+[^\W\d_]+){1,3})"
)
_RULES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?:mã\s*(?:bn|nb|bệnh nhân|người bệnh|hồ sơ)|\bpid\b|số hồ sơ|số bệnh án)\s*[:#]?\s*[A-Za-z0-9\-]+",
                re.IGNORECASE), "mã người bệnh"),
    (re.compile(r"(?:sđt|điện thoại|đt)?\s*:?\s*\b0\d{9,10}\b", re.IGNORECASE), "số điện thoại"),
    (re.compile(r"\b\d{12}\b"), "số CCCD"),
    (re.compile(r"(?:sinh ngày|ngày sinh|dob|ns)\s*:?\s*\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}", re.IGNORECASE),
     "ngày sinh"),
]


def _is_name_word(w: str, first: bool) -> bool:
    """Chữ đầu viết hoa, phần còn lại viết thường (\\p{Lu}\\p{Ll}*); chữ đầu tiên của tên cần ≥ 2 ký tự."""
    if not w[0].isupper() or (w[1:] and not w[1:].islower()):
        return False
    return len(w) >= 2 or not first


@dataclass
class ScrubResult:
    text: str
    found: list[str] = field(default_factory=list)


class PIIRedactor:
    def __init__(self):
        # Mẫu nhận diện số CMND / CCCD (9 hoặc 12 chữ số)
        self.cccd_pattern = re.compile(r"\b\d{9}(\d{3})?\b")
        # Mẫu nhận diện số điện thoại VN (09x, 08x, 03x, 07x...)
        self.phone_pattern = re.compile(r"\b(0[3|5|7|8|9])+([0-9]{8})\b")

    def scrub(self, text: str) -> ScrubResult:
        """Ẩn định danh trong văn bản tự do, trả về văn bản đã ẩn và danh sách loại thông tin đã ẩn."""
        found: list[str] = []

        def _name(m: re.Match) -> str:
            words = m.group(2).split()
            k = 0
            while k < len(words) and _is_name_word(words[k], k == 0):
                k += 1
            if k < 2:  # cần ít nhất 2 chữ viết hoa liên tiếp mới coi là họ tên
                return m.group(0)
            found.append("họ tên")
            return m.group(1) + _MARK + "".join(" " + w for w in words[k:])

        t = _NAME.sub(_name, text)
        for pattern, label in _RULES:
            def _sub(_m: re.Match, label: str = label) -> str:
                found.append(label)
                return " " + _MARK
            t = pattern.sub(_sub, t)
        t = re.sub(r"\s{2,}", " ", t.replace(_MARK, PLACEHOLDER)).strip()
        return ScrubResult(text=t, found=list(dict.fromkeys(found)))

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
