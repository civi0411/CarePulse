"""Bảng thuốc dùng chung: tên hoạt chất, tên tiếng Việt, biệt dược, tên trong từng nguồn.

Phạm vi lô hiện tại: kháng sinh và thuốc kháng virus trong hướng dẫn viêm phổi mắc phải
cộng đồng (QĐ 2147/QĐ-BYT 2026, IDSA/ATS 2019), cộng thêm thuốc hay gặp ở khoa Nội.
Bảng tạm, chưa qua dược sĩ rà. Về sau thay bằng bảng dựng từ dữ liệu số đăng ký.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Drug:
    key: str                   # hoạt chất tiếng Anh, là giá trị trường "drug" trong payload
    vi: str                    # tên hiển thị tiếng Việt
    fda: str                   # cụm tìm trong openfda.generic_name
    parts: tuple[str, ...]     # thành phần, theo tên DDInter (thuốc phối hợp có nhiều phần)
    aliases: tuple[str, ...] = ()   # cách viết tiếng Việt, biệt dược hay gặp
    routes: tuple[str, ...] = ()    # đường dùng ưu tiên khi chọn nhãn openFDA
    titles: tuple[str, ...] = ()    # tên chương LiverTox/LactMed nếu khác tên hoạt chất
    atc: str = ""              # mã phân loại ATC chuẩn quốc tế


def load_drugs_from_catalogue(catalogue_path: Path | None = None) -> list[Drug]:
    """Tải danh mục thuốc chuẩn hóa động từ drug_catalogue.yaml + qd5948_drug_map.json (SSOT)."""
    import yaml

    root = Path(__file__).resolve().parents[4]
    cat_file = catalogue_path or (root / "knowledge" / "shared_standards" / "drug_catalogue.yaml")
    by_key: dict[str, Drug] = {}
    if cat_file.exists():
        try:
            data = yaml.safe_load(cat_file.read_text(encoding="utf-8")) or {}
            for item in data.get("drugs", []):
                k = str(item.get("key") or "").strip().lower()
                if not k:
                    continue
                vi = item.get("vietnamese_name") or item.get("generic_name", k)
                fda = item.get("fda_name") or k
                parts = tuple(item.get("ddinter_parts") or [item.get("generic_name", k)])
                aliases_list = list(item.get("aliases", [])) + list(item.get("brand_names", []))
                by_key[k] = Drug(
                    key=k,
                    vi=vi,
                    fda=fda,
                    parts=parts,
                    aliases=tuple(dict.fromkeys(aliases_list)),
                    routes=tuple(item.get("routes", ())),
                    titles=tuple(item.get("titles", ())),
                    atc=str(item.get("atc_code") or ""),
                )
        except Exception as e:
            logger.debug("Failed loading drugs from catalogue: %s", e)

    qd_file = root / "data" / "compiled_kb" / "qd5948_drug_map.json"
    if qd_file.exists():
        try:
            existing_aliases: dict[str, str] = {}
            for dk, dobj in by_key.items():
                existing_aliases[_fold(dk.replace("-", " "))] = dk
                existing_aliases[_fold(dobj.vi)] = dk
                for al in dobj.aliases:
                    existing_aliases[_fold(al)] = dk
            cdata = json.loads(qd_file.read_text(encoding="utf-8")) or {}
            for d in cdata.get("drugs", []):
                k = str(d.get("key") or "").strip().lower()
                if not k or k in by_key:
                    continue
                gen = d.get("generic_name") or k
                vi = d.get("vietnamese_name") or gen
                # Tránh tạo drug trùng lặp nếu tên/alias đã thuộc hoạt chất chuẩn trong drug_catalogue.yaml
                matched_dk = (
                    existing_aliases.get(_fold(k.replace("-", " ")))
                    or existing_aliases.get(_fold(gen))
                    or existing_aliases.get(_fold(vi))
                )
                if matched_dk:
                    continue
                aliases = tuple(dict.fromkeys(str(a) for a in ([d.get("raw_qd5948"), *(d.get("aliases") or [])]) if a))
                by_key[k] = Drug(
                    key=k,
                    vi=vi,
                    fda=gen.lower(),
                    parts=(gen,),
                    aliases=aliases,
                    atc=str(d.get("atc_code") or ""),
                )
        except Exception as e:
            logger.debug("Failed loading qd5948 drugs: %s", e)

    return list(by_key.values())


DRUGS: list[Drug] = load_drugs_from_catalogue()

BY_KEY = {d.key: d for d in DRUGS}

# Thành phần lẻ (chỉ xuất hiện trong thuốc phối hợp). Phát hiện được để ghép thành thuốc phối hợp.
_PART_ALIASES = {
    "acid clavulanic": "clavulanic acid", "clavulanic": "clavulanic acid", "clavulanate": "clavulanic acid",
    "ampicilin": "ampicillin", "ampicillin": "ampicillin", "sulbactam": "sulbactam",
    "piperacilin": "piperacillin", "piperacillin": "piperacillin", "tazobactam": "tazobactam",
    "imipenem": "imipenem", "cilastatin": "cilastatin",
    "sulfamethoxazol": "sulfamethoxazole", "sulfamethoxazole": "sulfamethoxazole", "trimethoprim": "trimethoprim",
}


def _fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, để so tên thuốc."""
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def _build_patterns() -> list[tuple[re.Pattern, str]]:
    names: dict[str, str] = {}
    for d in DRUGS:
        if len(d.parts) == 1:
            names[d.key.replace("-", " ")] = d.key
            names[d.parts[0].lower()] = d.key
        else:
            names[d.key.replace("-", "/")] = d.key
            names[d.key] = d.key
        for a in d.aliases:
            names[a] = d.key
    for alias, part in _PART_ALIASES.items():
        names.setdefault(alias, "part:" + part.lower())
    # Tên dài trước để "acid acetylsalicylic" thắng "aspirin" ngắn hơn ở cùng vị trí
    ordered = sorted(names, key=len, reverse=True)
    return [(re.compile(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])"), names[n]) for n in ordered]


_PATTERNS = _build_patterns()


def detect(text: str) -> list[str]:
    """Trả về khoá hoạt chất theo thứ tự xuất hiện trong văn bản.

    Thành phần viết rời ("amoxicilin + acid clavulanic") được ghép thành thuốc phối hợp,
    khi đó thuốc đơn trùng thành phần (amoxicillin) không tính riêng nữa.
    """
    folded = _fold(text)
    taken = [False] * len(folded)
    found: list[tuple[int, str]] = []
    for pattern, key in _PATTERNS:
        for m in pattern.finditer(folded):
            if any(taken[m.start():m.end()]):
                continue
            taken[m.start():m.end()] = [True] * (m.end() - m.start())
            found.append((m.start(), key))
    found.sort()

    pos: dict[str, int] = {}          # khoá -> vị trí xuất hiện đầu tiên
    present: dict[str, int] = {}      # tên thành phần (chữ thường) -> vị trí
    for p, k in found:
        part_names = [k[5:]] if k.startswith("part:") else [x.lower() for x in BY_KEY[k].parts]
        for name in part_names:
            present.setdefault(name, p)
        if not k.startswith("part:"):
            pos.setdefault(k, p)

    absorbed: set[str] = set()
    for d in DRUGS:
        names = [x.lower() for x in d.parts]
        if len(names) > 1 and d.key not in pos and all(n in present for n in names):
            pos[d.key] = min(present[n] for n in names)
            absorbed.update(names)
    return [k for k, _ in sorted(pos.items(), key=lambda kv: kv[1])
            if not (len(BY_KEY[k].parts) == 1 and BY_KEY[k].parts[0].lower() in absorbed)]


def ddinter_names(keys: list[str]) -> dict[str, list[str]]:
    """Khoá hoạt chất -> tên thành phần theo DDInter."""
    return {k: list(BY_KEY[k].parts) for k in keys if k in BY_KEY}
