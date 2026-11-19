"""Đọc biến môi trường và file .env ở gốc repo CarePulse, chịu được các lỗi định dạng hay gặp.

THUỘC: module dược sĩ (core/clinical_domains/pharmacy). Dùng cho cấu hình RAG và LLM (Settings của config.py dùng pydantic-settings).
- Bỏ một cặp dấu nháy quanh giá trị: KEY='abc' hay KEY="abc" đều thành abc (Docker truyền nguyên dấu nháy).
- Bỏ BOM ở đầu file (lưu bằng Notepad) và tiền tố "export ".
- Biến rỗng không che biến cùng tên có giá trị.
Không bao giờ in hay ghi log giá trị đọc được (có thể là khoá API).
"""
from __future__ import annotations

import os
from pathlib import Path

# Thư mục gốc CarePulse: dò ngược tới nơi có pyproject.toml, để chuyển thư mục module không làm lệch đường dẫn.
ROOT = next((p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()), Path.cwd())


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1].strip()
    return value


def clean_name(name: str) -> str:
    name = name.lstrip("﻿").strip()
    return name[7:].strip() if name.startswith("export ") else name


def get(name: str, default: str = "") -> str:
    for k, v in os.environ.items():
        if clean_name(k) == name and unquote(v):
            return unquote(v)
    return default


def load_dotenv(path: Path = ROOT / ".env", override: bool = False) -> None:
    """Nạp file .env vào os.environ. Biến đã có giá trị thì giữ nguyên trừ khi override=True."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            if unquote(v) and (override or not get(clean_name(k))):
                os.environ[clean_name(k)] = unquote(v)


load_dotenv()
