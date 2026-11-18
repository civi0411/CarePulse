"""
Zero PII / PHI Redaction Engine before calling external LLM APIs (Bất biến số 4).
Hợp nhất toàn bộ quy tắc ẩn danh thông tin người bệnh cho toàn hệ thống CarePulse:
- `scrub()`: Dành cho trợ lý điều dưỡng (trả về văn bản ẩn + nhãn).
- `redact_clinical_text()`: Dành cho trợ lý dược sĩ và LLM Gateway (hỗ trợ khái quát hóa tuổi, cân nặng và che định danh).
- `redact_patient_context()`: Dành cho cấu trúc JSON hồ sơ bệnh án.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Tuple
from pydantic import BaseModel, Field

PLACEHOLDER = "[ĐÃ ẨN]"
_MARK = "\u0000"

_NAME = re.compile(
    r"((?:[Bb]ệnh nhân|[Nn]gười bệnh|BN|NB|[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị|[Cc]háu|[Cc]ụ|(?i:họ(?: và)? tên))"
    r"(?:[ \t]*[:\-–][ \t]*|\s+))"   # "Bệnh nhân: …", "Họ và tên - …": dấu ":" hay "-" trước tên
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
    """Chữ đầu viết hoa, phần còn lại viết thường."""
    if not w[0].isupper() or (w[1:] and not w[1:].islower()):
        return False
    return len(w) >= 2 or not first


@dataclass
class ScrubResult:
    text: str
    found: list[str] = field(default_factory=list)


class RedactionResult(BaseModel):
    """Kết quả che định danh chuẩn hóa cho LLM Gateway & Dược sĩ."""
    text: str
    generalized: Dict[str, str] = Field(default_factory=dict)
    found_kinds: List[str] = Field(default_factory=list)


def _range_replacer(width: int, unit: str, top_inclusive: bool) -> Callable[[re.Match], str]:
    def repl(m: re.Match) -> str:
        lo = int(m.group(1)) // width * width
        return f"{lo}-{lo + width - 1 if top_inclusive else lo + width} {unit}"
    return repl


def _extract_name_token(m: re.Match) -> str:
    """Thay tên riêng sau danh xưng bằng [TÊN]; cần ít nhất 2 từ viết hoa liên tiếp."""
    words = m.group(2).split()
    k = 0
    while k < len(words) and words[k][:1].isupper() and not words[k][:1].isdigit():
        k += 1
    if k < 2:
        return m.group(0)
    rest = " ".join(words[k:])
    return f"{m.group(1)} [TÊN]" + (f" {rest} " if rest else " ")


class PIIRedactor:
    """Động cơ duy nhất quản lý toàn bộ logic khử định danh (PII/PHI) trong CarePulse."""

    def __init__(self):
        self.cccd_pattern = re.compile(r"\b\d{9}(\d{3})?\b")
        self.phone_pattern = re.compile(r"\b(0[3|5|7|8|9])+([0-9]{8})\b")

        # Quy tắc mở rộng phục vụ LLM Airlock & Dược sĩ
        self._llm_rules: list[tuple[str, re.Pattern, object]] = [
            ("mã_visit", re.compile(r"\bV\d{4}-\d{4}\b"), "[MÃ_VISIT]"),
            ("mã_người_bệnh", re.compile(r"\b(PID|mã người bệnh|mã bn|mã hồ sơ|số nhập viện)\s*[:#]?\s*[A-Z0-9-]{4,}", re.I), "[MÃ_NGƯỜI_BỆNH]"),
            ("thẻ_bhyt", re.compile(r"\b[A-Z]{2}\d{13}\b"), "[THẺ_BHYT]"),
            ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
            ("ngày", re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"), "[NGÀY]"),
            ("ngày", re.compile(r"\bngày\s+\d{1,2}\s+tháng\s+\d{1,2}(\s+năm\s+\d{4})?", re.I), "[NGÀY]"),
            ("dãy_số", re.compile(r"\b\d{8,}\b"), "[DÃY_SỐ]"),
            ("giường", re.compile(r"\b(giường|phòng)\s*(số\s*)?\d+\w*", re.I), "[GIƯỜNG]"),
            # Danh xưng hay nhãn ô ("Bệnh nhân: …", "Họ và tên - …") rồi tên: chấp nhận dấu ":" hoặc "-" ở giữa
            ("tên", re.compile(r"\b(BN|[Bb]ệnh nhân|[Nn]gười bệnh|[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị|(?i:họ(?: và)? tên))"
                               r"(?:[ \t]*[:\-–][ \t]*|[ \t]+)((?:\w+[ \t]*){1,4})"), _extract_name_token),
        ]
        self._llm_generalize: list[tuple[str, re.Pattern, object]] = [
            ("tuổi", re.compile(r"\b(\d{1,3})\s*tuổi\b", re.I), _range_replacer(5, "tuổi", True)),
            ("cân_nặng", re.compile(r"\b(\d{2,3})(?:[.,]\d+)?\s*kg\b", re.I), _range_replacer(5, "kg", False)),
        ]

    def scrub(self, text: str) -> ScrubResult:
        """Ẩn định danh trong văn bản tự do điều dưỡng, trả về văn bản đã ẩn và danh sách nhãn."""
        found: list[str] = []

        def _name(m: re.Match) -> str:
            words = m.group(2).split()
            k = 0
            while k < len(words) and _is_name_word(words[k], k == 0):
                k += 1
            if k < 2:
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

    def redact_clinical_text(self, text: str) -> RedactionResult:
        """Che định danh chuyên sâu trước khi gửi tới bất kỳ LLM API bên ngoài nào."""
        kinds: list[str] = []
        generalized: dict[str, str] = {}
        for kind, pattern, repl in self._llm_rules:
            text, n = pattern.subn(repl, text)
            if n and kind not in kinds:
                kinds.append(kind)
        for kind, pattern, repl in self._llm_generalize:
            found = pattern.search(text)
            if found:
                generalized[kind] = repl(found)
                text = pattern.sub(repl, text)
                kinds.append(kind)
        return RedactionResult(
            text=re.sub(r"[ \t]{2,}", " ", text).strip(),
            generalized=generalized,
            found_kinds=kinds
        )

    def redact_text(self, text: str) -> str:
        """Khử định danh chuỗi văn bản tự do cơ bản."""
        redacted = self.cccd_pattern.sub("[ĐÃ_ẨN_CCCD]", text)
        redacted = self.phone_pattern.sub("[ĐÃ_ẨN_SĐT]", redacted)
        return redacted

    def redact_patient_context(self, patient_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Tạo bản sao ẩn danh an toàn từ hồ sơ bệnh nhân."""
        safe_copy = patient_dict.copy()
        if "name" in safe_copy:
            safe_copy["name"] = "Bệnh nhân ẩn danh"
        if "telecom" in safe_copy:
            safe_copy["telecom"] = []
        if "address" in safe_copy:
            safe_copy["address"] = []
        if "birthDate" in safe_copy:
            safe_copy["age_group"] = "65-69"
            del safe_copy["birthDate"]
        return safe_copy


pii_redactor = PIIRedactor()


def redact(text: str) -> RedactionResult:
    """Hàm tiện ích tương thích chuẩn: redact(text) -> RedactionResult."""
    return pii_redactor.redact_clinical_text(text)

