"""Câu căn cứ: với mỗi ý trong câu trả lời, tìm câu trong đoạn nguồn được trích khớp nhất. THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Không dùng LLM: chấm từng cặp (ý, câu nguồn) bằng reranker (cross-encoder đa ngôn ngữ, chạy cục bộ).
Câu căn cứ hiện dưới nguồn để dược sĩ đối chiếu; link kèm text fragment (#:~:text=...) để trình duyệt
cuộn tới và tô sáng đúng câu đó trên trang gốc (HTML; nhãn DailyMed dùng trang toàn văn không thu gọn).
Với PDF thì giữ link mở đúng trang (#page=N).
Không đảm bảo câu tìm được thật sự chứng minh ý đó: điểm thấp thì ghi rõ "khớp yếu".
"""
from __future__ import annotations

import re
from typing import Protocol
from urllib.parse import quote

_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_HEADING = re.compile(r"^\d{1,2}(\.\d{1,2})*\s+(?:[A-Z][\w-]*\s+){0,6}")   # "5.1 Hypersensitivity Reactions "
WEAK = 0.3   # dưới mức này coi là khớp yếu


class Scorer(Protocol):
    def score(self, query: str, passages: list[str]) -> list[float]: ...


def sentences(text: str) -> list[str]:
    """Câu trong đoạn nguồn. Câu quá ngắn (dưới 6 từ) gộp vào câu sau."""
    out: list[str] = []
    carry = ""
    for part in _SPLIT.split(text):
        part = f"{carry} {part}".strip() if carry else part.strip()
        if not part:
            continue
        if len(part.split()) < 6:
            carry = part
            continue
        out.append(part)
        carry = ""
    if carry:
        out.append(carry)
    return out


def _overlap_scorer(query: str, passages: list[str]) -> list[float]:
    """Dự phòng khi không có reranker (kiểm thử): tỉ lệ từ và số trùng nhau."""
    q = set(re.findall(r"\w+", query.lower()))
    return [len(q & set(re.findall(r"\w+", p.lower()))) / (len(q) or 1) for p in passages]


_DAILYMED = re.compile(r"^https://dailymed\.nlm\.nih\.gov/dailymed/drugInfo\.cfm\?setid=([\w-]+)")


def full_text_url(url: str) -> str:
    """Trang nhãn DailyMed thường thu gọn mọi mục (khối ẩn), trình duyệt không tô sáng được chữ bị ẩn.
    Trang fdaDrugXsl.cfm hiện toàn văn nhãn, không thu gọn."""
    m = _DAILYMED.match(url)
    return f"https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid={m.group(1)}&type=display" if m else url


def text_fragment_url(url: str, sentence: str) -> str:
    """Link mở trang gốc, cuộn tới và tô sáng câu (text fragment #:~:text=...).

    PDF giữ nguyên link trang (trình xem PDF không hỗ trợ). Dòng bảng ("cột: giá trị; ...") không tạo
    text fragment vì chữ trên trang gốc nằm rải trong các ô; chỉ mở trang toàn văn.
    """
    if url.split("#")[0].lower().endswith(".pdf") or "#page=" in url:
        return url
    base = full_text_url(url.split("#")[0])
    if sentence.count(": ") >= 2:
        return base
    # Đoạn đầu và đoạn cuối lấy trong phần chữ thường, tránh cụm trong ngoặc ("[see ... (5.1) ]"): trang gốc
    # viết dấu ngoặc và khoảng trắng khác bản openFDA. Trình duyệt vẫn tô cả khoảng giữa hai đoạn.
    outside = re.sub(r"\[[^\]]*\]?|\([^)]*\)?", "|", _HEADING.sub("", sentence))   # bỏ hẳn nội dung trong ngoặc
    segments = [s.split() for s in outside.split("|") if len(s.split()) >= 3]
    if not segments:
        return base

    def enc(words: list[str]) -> str:   # theo đặc tả text fragment: phải mã hoá cả "-", "," và "&"
        return quote(" ".join(words), safe="").replace("-", "%2D")

    first, last = segments[0], segments[-1]
    if len(segments) == 1 and len(first) <= 10:
        frag = enc(first)
    else:
        frag = f"{enc(first[:5])},{enc(last[-5:])}"
    return f"{base}#:~:text={frag}"


def find(answer: str, hits: list[dict], scorer: Scorer | None = None) -> dict[int, list[dict]]:
    """{số nguồn: [{"sentence", "score", "weak"}]}. Chỉ xét nguồn là đoạn tri thức (không xét dòng tra bảng)."""
    score = scorer.score if scorer is not None else _overlap_scorer
    found: dict[int, list[dict]] = {}
    for line in answer.splitlines():
        refs = sorted({int(n) for n in re.findall(r"\[(\d+)\]", line) if 1 <= int(n) <= len(hits)})
        claim = re.sub(r"\[\d+\]|\*\*", "", line).strip(" -*•\t")
        if not refs or len(claim.split()) < 3:
            continue
        for n in refs:
            sents = sentences(hits[n - 1]["text"])
            if not sents:
                continue
            scores = score(claim, sents)
            best = max(range(len(sents)), key=lambda i: scores[i])
            item = {"sentence": sents[best], "score": round(float(scores[best]), 3), "weak": scores[best] < WEAK}
            if item["sentence"] not in [e["sentence"] for e in found.get(n, [])]:
                found.setdefault(n, []).append(item)
    return found


def attach(sources: list[dict], hits: list[dict], answer: str, scorer: Scorer | None = None) -> list[dict]:
    """Gắn câu căn cứ và link tô sáng vào danh sách nguồn của câu trả lời."""
    ev = find(answer, hits, scorer)
    for s in sources:
        items = ev.get(s["n"], [])
        for item in items:
            item["url"] = text_fragment_url(s["url"], item["sentence"])
        if items:
            s["evidence"] = items
            s["evidence_url"] = items[0]["url"]   # bấm tên nguồn: mở trang gốc tô sáng câu căn cứ đầu tiên
    return sources
