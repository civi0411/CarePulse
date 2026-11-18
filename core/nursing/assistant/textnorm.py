"""Chuẩn hóa văn bản tiếng Việt cho so khớp từ khóa."""
import html
import re
import unicodedata

_TAG = re.compile(r"<[^>]+>")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def fold(text: str) -> str:
    """Bỏ dấu, chữ thường, chỉ giữ a-z0-9, cách nhau một khoảng trắng.

    >>> fold("Vệ sinh TAY: 6 bước!")
    've sinh tay 6 buoc'
    """
    t = str(text).lower().replace("đ", "d")
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return _NON_ALNUM.sub(" ", t).strip()


def strip_html(text: str) -> str:
    return html.unescape(_TAG.sub("", text)).strip()
