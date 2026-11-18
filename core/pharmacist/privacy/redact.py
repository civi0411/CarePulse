"""Che định danh trước khi nội dung tới LLM hoặc bất cứ nơi nào có thể lưu lại.

THUỘC: module dược sĩ (core/pharmacist). MỌI vai gọi trước khi dùng văn bản do người dùng nhập hoặc tải lên.
Xem docs/PRIVACY.md: định danh gồm cả mã người bệnh, mã visit, tuổi, ngày cụ thể.

HỢP ĐỒNG:
    redact(text) -> RedactionResult
- `text`      : văn bản đã che (thay bằng nhãn như [MÃ_VISIT], [TÊN], [NGÀY]).
- `generalized`: giá trị lâm sàng cần giữ được chuyển thành khoảng/làm tròn
                 (vd tuổi 67 -> "65-69 tuổi", cân nặng 62 kg -> "60-65 kg").
- `found_kinds`: chỉ liệt kê LOẠI định danh đã gặp, KHÔNG chứa giá trị gốc.
Không ghi giá trị gốc ra log, không trả giá trị gốc cho nơi gọi nếu không cần.

Giới hạn: nhận diện bằng mẫu cố định. Tên người chỉ bắt được khi đứng sau "BN", "bệnh nhân", "ông", "bà"...;
giao diện vẫn phải nhắc người dùng không nhập định danh.
"""
from __future__ import annotations

import re

from pydantic import BaseModel


class RedactionResult(BaseModel):
    text: str
    generalized: dict[str, str] = {}
    found_kinds: list[str] = []


def _range(width: int, unit: str, top_inclusive: bool):
    def repl(m: re.Match) -> str:
        lo = int(m.group(1)) // width * width
        return f"{lo}-{lo + width - 1 if top_inclusive else lo + width} {unit}"
    return repl


# (loại, mẫu, thay thế). Thứ tự quan trọng: mẫu cụ thể trước mẫu chung (dãy số).
_RULES: list[tuple[str, re.Pattern, object]] = [
    ("mã_visit", re.compile(r"\bV\d{4}-\d{4}\b"), "[MÃ_VISIT]"),
    ("mã_người_bệnh", re.compile(r"\b(PID|mã người bệnh|mã bn|mã hồ sơ|số nhập viện)\s*[:#]?\s*[A-Z0-9-]{4,}",
                                 re.I), "[MÃ_NGƯỜI_BỆNH]"),
    ("thẻ_bhyt", re.compile(r"\b[A-Z]{2}\d{13}\b"), "[THẺ_BHYT]"),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
    ("ngày", re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"), "[NGÀY]"),
    ("ngày", re.compile(r"\bngày\s+\d{1,2}\s+tháng\s+\d{1,2}(\s+năm\s+\d{4})?", re.I), "[NGÀY]"),
    ("dãy_số", re.compile(r"\b\d{8,}\b"), "[DÃY_SỐ]"),        # điện thoại, CCCD, số hồ sơ
    ("giường", re.compile(r"\b(giường|phòng)\s*(số\s*)?\d+\w*", re.I), "[GIƯỜNG]"),
    ("tên", re.compile(r"\b(BN|[Bb]ệnh nhân|[Nn]gười bệnh|[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị)\s+((?:\w+[ \t]*){1,4})"),
     lambda m: _name(m)),
]


def _name(m: re.Match) -> str:
    """Thay các từ viết hoa liền sau danh xưng (tên riêng) bằng [TÊN]; cần ít nhất 2 từ viết hoa."""
    words = m.group(2).split()
    k = 0
    while k < len(words) and words[k][:1].isupper() and not words[k][:1].isdigit():
        k += 1
    if k < 2:
        return m.group(0)
    rest = " ".join(words[k:])
    return f"{m.group(1)} [TÊN]" + (f" {rest} " if rest else " ")
_GENERALIZE: list[tuple[str, re.Pattern, object]] = [
    ("tuổi", re.compile(r"\b(\d{1,3})\s*tuổi\b", re.I), _range(5, "tuổi", True)),
    ("cân_nặng", re.compile(r"\b(\d{2,3})(?:[.,]\d+)?\s*kg\b", re.I), _range(5, "kg", False)),
]


def redact(text: str) -> RedactionResult:
    kinds: list[str] = []
    generalized: dict[str, str] = {}
    for kind, pattern, repl in _RULES:
        text, n = pattern.subn(repl, text)
        if n and kind not in kinds:
            kinds.append(kind)
    for kind, pattern, repl in _GENERALIZE:
        found = pattern.search(text)
        if found:
            generalized[kind] = repl(found)
            text = pattern.sub(repl, text)
            kinds.append(kind)
    return RedactionResult(text=re.sub(r"[ \t]{2,}", " ", text), generalized=generalized, found_kinds=kinds)
