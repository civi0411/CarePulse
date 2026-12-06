"""
Pre-Embedding Sanitizer & Contextual Header Formatter (CarePulse Master Standard).
Cleans OCR artifacts, normalizes Unicode NFC, removes PUA symbols, and rejects empty/stub chunks.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Optional


class PreEmbeddingSanitizer:
    """Bộ làm sạch văn bản tiền nhúng (Sanitizer Gate)."""

    # Danh sách sửa lỗi OCR y khoa tiếng Việt phổ biến
    OCR_REPLACEMENTS = [
        (re.compile(r"\bBỆNH TRỊ\b", re.IGNORECASE), "BỆNH TRĨ"),
        (re.compile(r"\bĐỘT QUY\b", re.IGNORECASE), "ĐỘT QUỴ"),
        (re.compile(r"\bXUẤT HUYẾT TIÊU HÓÂ\b", re.IGNORECASE), "XUẤT HUYẾT TIÊU HÓA"),
        (re.compile(r"\bKHOÂ\b", re.IGNORECASE), "KHOA"),
        (re.compile(r"\bVIÊM PHỔI CỘNG ĐỒNG\b", re.IGNORECASE), "VIÊM PHỔI MẮC PHẢI CỘNG ĐỒNG"),
    ]

    # Ký tự rác PUA (Private Use Area) từ file PDF / OCR
    PUA_REPLACEMENTS = [
        ("\uf0a7", "- "),
        ("\uf0b7", "- "),
        ("\uf0d8", "- "),
        ("\uf0fc", "- "),
        ("\uf0a3", "- "),
        ("\uf020", " "),
        ("\u200b", ""),   # Zero-width space
        ("\ufeff", ""),   # BOM
    ]

    # Các mẫu tiêu đề cụt vô nghĩa cần loại bỏ nếu đứng một mình
    STUB_PATTERNS = [
        re.compile(r"^\s*\d+\.\s*(NỘI DUNG|QUY TRÌNH|BỆNH PHẨM|MỤC ĐÍCH|PHẠM VI)\s*$", re.IGNORECASE),
        re.compile(r"^\s*Phác đồ điều trị ban đầu cho.*:\s*$", re.IGNORECASE),
        re.compile(r"^\s*Chẩn đoán:.*Tiêu chuẩn chẩn đoán bắt buộc:\s*$", re.IGNORECASE),
    ]

    @classmethod
    def sanitize_text(cls, text: str) -> str:
        """
        Chuẩn hóa văn bản:
        1. Unicode NFC normalization.
        2. Thay thế ký tự rác PUA thành bullet `- ` hoặc khoảng trắng.
        3. Khắc phục lỗi OCR y khoa.
        4. Dọn dẹp khoảng trắng dư thừa.
        """
        if not text:
            return ""

        # 1. Unicode NFC
        clean = unicodedata.normalize("NFC", text)

        # 2. Xóa/thay thế PUA (bao gồm dải Unicode Private Use Area U+E000..U+F8FF)
        for pua_char, replacement in cls.PUA_REPLACEMENTS:
            clean = clean.replace(pua_char, replacement)
        clean = re.sub(r"[\uE000-\uF8FF]", " ", clean)

        # 3. Sửa lỗi OCR
        for pattern, repl in cls.OCR_REPLACEMENTS:
            clean = pattern.sub(repl, clean)

        # 4. Chuẩn hóa khoảng trắng & dòng trống
        lines = [line.strip() for line in clean.splitlines()]
        clean = "\n".join(line for line in lines if line)
        clean = re.sub(r"[ \t]+", " ", clean)

        return clean.strip()

    @classmethod
    def is_valid_chunk(cls, text: str, min_len: int = 120) -> bool:
        """
        Kiểm tra tính hợp lệ của chunk trước khi đưa vào VectorDB:
        - Độ dài tối thiểu >= min_len (trừ khi chứa bảng hoặc y lệnh cụ thể).
        - Không phải là stub cụt hoặc chỉ lặp lại tiêu đề mục.
        """
        if not text:
            return False

        stripped = text.strip()
        if len(stripped) < min_len:
            # Ngoại lệ: nếu chứa bảng markdown (|---|) hoặc liều thuốc rõ ràng (mg, ml) thì vẫn giữ
            has_table = "|" in stripped and "-|-" in stripped
            has_med = bool(re.search(r"\b(\d+\s*(mg|g|ml|mcg|UI|l/p))\b", stripped, re.IGNORECASE))
            if not (has_table or has_med):
                return False

        # Kiểm tra stub cụt
        for stub_pat in cls.STUB_PATTERNS:
            if stub_pat.match(stripped):
                return False

        return True

    @classmethod
    def create_contextual_header(
        cls,
        source_title: str,
        year: int,
        section: str = "",
        target: str = "",
    ) -> str:
        """
        Tạo Contextual Header Prefix (theo Anthropic Pattern):
        [Nguồn: {source_title} ({year}) | Mục: {section} | Áp dụng: {target}]
        """
        parts = [f"Nguồn: {source_title} ({year})"]
        if section:
            parts.append(f"Mục: {section}")
        if target:
            parts.append(f"Áp dụng: {target}")

        return f"[{' | '.join(parts)}]\n"

