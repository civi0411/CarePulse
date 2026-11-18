"""Bảng tra tương tác thuốc chống chỉ định: QĐ 5948/QĐ-BYT ngày 30/12/2021, Bảng 3.1. THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Chạy:  python -m core.clinical_domains.pharmacy.rag.contraindicated
Đọc bản Word trong data/bronze/docs/, ghi data/lookup/qd5948_ccd.json.

Luật cố định, không dùng LLM: hai hoạt chất của một cặp cùng có trong y lệnh hoặc câu hỏi thì báo, kèm cơ chế,
hậu quả, xử trí đúng như danh mục. Bảng 3.2 (68 cặp theo nhóm dược lý) không dựng riêng: đã kiểm, các cặp của
từng nhóm đều được liệt kê theo hoạt chất trong Bảng 3.1.
Danh mục chỉ gồm cặp chống chỉ định: không thấy cặp KHÔNG có nghĩa là không có tương tác (xem thêm DDInter).
Tên có điều kiện trong ngoặc ("(sử dụng đường uống)") giữ nguyên để dược sĩ đọc; không tự xét đường dùng.
Bản Word là bản gõ lại, có từ bị cắt đôi ("Medroxypro gesteron"): chỉ ghép lại khi phần ghép là tên thuốc
có nguyên vẹn ở chỗ khác trong văn bản hoặc trong danh mục BHYT. Cần đối chiếu bản gốc có chữ ký.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

from . import bhyt, config
from .drugs import BY_KEY

DOC = config.QD5948
SRC = config.BRONZE / "docs" / DOC["file"]
OUT = config.LOOKUP / "qd5948_ccd.json"
EXPECTED = 633
MAX_PAIRS = 12
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_PAIR_HEADER = ["STT", "Hoạt chất 1", "Hoạt chất 2", "Cơ chế", "Hậu quả", "Xử trí"]
_ALIAS_HEADER = "Tên hoạt chất sử dụng trong danh mục"
_TYPOS = {"rito avir": "ritonavir"}   # lỗi gõ trong bản Word, không ghép tự động được
# Mảnh tên thuốc: chữ Latin không dấu (tên hoạt chất viết theo kiểu Việt hoá không có dấu thanh),
# nên không bao giờ ghép chữ tiếng Việt có dấu ("suy thận"). Mảnh đầu không kết thúc bằng dấu câu.
_HEAD = re.compile(r"\(?[A-Za-z][A-Za-z/-]*")
_TAIL = re.compile(r"[A-Za-z][A-Za-z/-]*[.,;:)]*")


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _clean(s: str) -> str:
    return re.sub(r"[ \t ]+", " ", unicodedata.normalize("NFC", s)).strip()


def _cell(tc: ET.Element) -> str:
    """Chữ trong một ô, mỗi đoạn một dòng (giữ các ý đánh số của cột Xử trí)."""
    lines = [_clean("".join(t.text or "" for t in p.iter(_W + "t"))) for p in tc.findall(_W + "p")]
    return "\n".join(x for x in lines if x)


def read_tables(path: Path) -> list[list[list[str]]]:
    body = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml")).find(_W + "body")
    return [[[_cell(tc) for tc in tr.findall(_W + "tc")] for tr in tbl.findall(_W + "tr")]
            for tbl in body.iter(_W + "tbl")]


def _table(tables: list[list[list[str]]], first_cell: str) -> list[list[str]]:
    for t in tables:
        if t and t[0] and t[0][0].replace("\n", " ") == first_cell:
            return t
    raise ValueError(f"không thấy bảng có ô đầu '{first_cell}'")


def _key(word: str) -> str:
    return re.sub(r"^\W+|\W+$", "", _fold(word))


def vocabulary(texts: list[str]) -> Counter[str]:
    """Số lần xuất hiện của từng từ (từ 5 chữ trở lên, bỏ dấu), kể cả từng vế của tên phối hợp "a/b"."""
    out: Counter[str] = Counter()
    for text in texts:
        for w in text.split():
            k = _key(w)
            for part in {k, *k.split("/")}:
                if len(part) >= 5:
                    out[part] += 1
    return out


def _known(joined: str, vocab: set[str]) -> bool:
    """Từ ghép có trong vocab, hoặc là tên phối hợp "a/b" mà mỗi vế đều có trong vocab."""
    k = _key(joined)
    return k in vocab or ("/" in k and all(p in vocab for p in k.split("/")))


def repair(text: str, vocab: set[str], strong: set[str]) -> str:
    """Ghép hai từ liền nhau khi phần ghép là một từ trong vocab, trừ khi cả hai mảnh đều là từ thật (strong).
    Bỏ khoảng trắng thừa sau "/" và "-" ("Piperaquin/ dihydroartemisinin")."""
    text = re.sub(r"(?<=\w)([/-]) +(?=\w)", r"\1", text)
    for wrong, right in _TYPOS.items():
        text = text.replace(wrong, right)
    lines = []
    for line in text.split("\n"):
        words, out, i = line.split(" "), [], 0
        while i < len(words):
            if i + 1 < len(words) and _HEAD.fullmatch(words[i]) and _TAIL.fullmatch(words[i + 1]) \
                    and _known(words[i] + words[i + 1], vocab) \
                    and not (_key(words[i]) in strong and _key(words[i + 1]) in strong):
                out.append(words[i] + words[i + 1])
                i += 2
            else:
                out.append(words[i])
                i += 1
        lines.append(" ".join(out))
    return "\n".join(lines)


def base_name(name: str) -> str:
    """Tên để so: bỏ phần trong ngoặc và "+/- x" (có hoặc không kèm x), chữ thường không dấu,
    "a + b" và "a / b" thành "a/b"."""
    s = _fold(re.sub(r"\(.*?\)|\+\s*/\s*-\s*\S+", " ", name))
    return re.sub(r"\s+", " ", re.sub(r"\s*[/+]\s*", "/", s)).strip()


def _pattern(base: str) -> re.Pattern:
    body = r"\s*[/+]\s*".join(re.escape(p).replace(r"\ ", r"\s+") for p in base.split("/"))
    return re.compile(rf"(?<![a-z0-9]){body}(?![a-z0-9])")


def build(path: Path = SRC, extra_names: list[str] | None = None) -> dict:
    """extra_names: tên thuốc nguyên vẹn từ nguồn khác (danh mục BHYT) để ghép từ bị cắt đôi."""
    tables = read_tables(path)
    pair_rows = _table(tables, "STT")
    if pair_rows[0][:6] != _PAIR_HEADER:
        raise ValueError(f"tiêu đề Bảng 3.1 khác dự kiến: {pair_rows[0][:6]}")
    alias_rows = _table(tables, _ALIAS_HEADER)[1:]
    # vocab: từ nguyên vẹn trong văn bản và danh mục BHYT. strong: từ thật theo nguồn độc lập (danh mục BHYT);
    # không lấy theo tần suất trong văn bản vì cùng một mảnh cắt ("Sacubitril/val sartan") lặp lại ở nhiều dòng.
    insured = set(vocabulary(extra_names or []))
    vocab, strong = set(vocabulary([c for t in tables for r in t for c in r])) | insured, insured

    pairs, seen = [], set()
    for r in pair_rows[1:]:
        if len(r) < 6 or not r[0].isdigit() or int(r[0]) in seen:
            continue
        seen.add(int(r[0]))
        a, b, mech, cons, mgmt = (repair(x, vocab, strong) for x in r[1:6])
        pairs.append({"stt": int(r[0]), "a": a.replace("\n", " "), "b": b.replace("\n", " "),
                      "mechanism": mech, "consequence": cons, "management": mgmt})

    names = sorted({base_name(p[s]) for p in pairs for s in ("a", "b")})
    aliases = {base_name(repair(r[0], vocab, strong)): [base_name(repair(r[1], vocab, strong))]
               for r in alias_rows if len(r) >= 2}
    meta = path.with_name(path.name + ".meta.json")
    return {
        "source_id": DOC["source_id"], "doc_title": DOC["doc_title"], "url": DOC["url"],
        "published_date": DOC["published_date"], "license": DOC["license"], "note": DOC["note"],
        "provenance": json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {},
        "count": len(pairs), "missing_stt": [n for n in range(1, EXPECTED + 1) if n not in seen],
        "names": names, "aliases": aliases, "pairs": sorted(pairs, key=lambda p: p["stt"]),
    }


def load(path: Path = OUT) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _drug_names(key: str) -> list[str]:
    """Các cách viết của một hoạt chất trong drugs.py (tên Việt, tên Anh, thành phần, tên khác), dạng base_name."""
    d = BY_KEY[key]
    raw = [d.vi, d.key.replace("-", "/") if len(d.parts) > 1 else d.key, "/".join(d.parts), *d.aliases]
    return [base_name(x) for x in raw]


def names_in(drug_keys: list[str], text: str, table: dict) -> set[str]:
    """Tên hoạt chất của danh mục có trong y lệnh hoặc câu hỏi: theo khoá drugs.py (bắt được cả biệt dược)
    và theo tên viết thẳng trong văn bản (kể cả tên khác trong bảng tên khác của quyết định)."""
    known = set(table["names"])
    canon_of = {alt: canon for canon, alts in table["aliases"].items() for alt in alts}
    found: set[str] = set()
    for k in drug_keys:
        if k in BY_KEY:
            found.update(n for n in (canon_of.get(x, x) for x in _drug_names(k)) if n in known)
    folded = _fold(text)
    found.update(n for n in known if _pattern(n).search(folded))
    found.update(c for a, c in canon_of.items() if c in known and _pattern(a).search(folded))
    return found


def lookup(drug_keys: list[str], text: str = "", table: dict | None = None) -> dict | None:
    """Các cặp trong danh mục mà cả hai hoạt chất đều có mặt. None khi không có cặp nào."""
    table = table if table is not None else load()
    if not table:
        return None
    present = names_in(drug_keys, text, table)
    hits = [p for p in table["pairs"] if base_name(p["a"]) in present and base_name(p["b"]) in present]
    if not hits:
        return None
    return {
        "source_id": table["source_id"], "doc_title": table["doc_title"], "url": table["url"],
        "license": table["license"], "published_date": table["published_date"], "note": table["note"],
        "pairs": hits[:MAX_PAIRS],
    }


def write_meta(path: Path, origin: str) -> None:
    """Ghi nguồn gốc tệp Word (băm, ngày nhận) cạnh tệp trong Bronze."""
    meta = {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "received_at": date.today().isoformat(), "origin": origin}
    path.with_name(path.name + ".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                        encoding="utf-8")


def main() -> None:
    if not SRC.exists():
        print(f"[bỏ qua] chưa có {SRC.name} trong {SRC.parent} (bản Word của QĐ 5948)")
        return
    insured = bhyt.load()
    table = build(SRC, [r["name"] for r in insured["rows"]] if insured else [])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {OUT}: {table['count']}/{EXPECTED} cặp, thiếu số thứ tự: {table['missing_stt'] or 'không'}; "
          f"{len(table['names'])} tên hoạt chất")


if __name__ == "__main__":
    main()
