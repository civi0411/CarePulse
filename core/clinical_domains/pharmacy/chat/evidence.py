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
    if carry:   # mảnh cuối quá ngắn (vd "( 5.7 )"): ghép vào câu trước, không để thành câu căn cứ riêng
        if out:
            out[-1] = f"{out[-1]} {carry}"
        else:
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


_CITES = re.compile(r"(?:[ \t]*\[\d+\])+")   # một nhóm số nguồn liền nhau: "[1][9]"


def claims(line: str) -> list[tuple[str, list[int]]]:
    """Tách một dòng trả lời thành các ý: mỗi ý là đoạn chữ đứng trước một nhóm số nguồn.
    "A [7], B [7]; C [8]" -> [("A", [7]), ("B", [7]), ("C", [8])]. Chữ sau nhóm số nguồn cuối không có nguồn, bỏ qua."""
    out: list[tuple[str, list[int]]] = []
    pos = 0
    for m in _CITES.finditer(line):
        text = line[pos:m.start()].replace("**", "").strip(" \t-*•,;:.")
        out.append((text, [int(n) for n in re.findall(r"\d+", m.group(0))]))
        pos = m.end()
    return out


def cite(answer: str, hits: list[dict], facts: list[dict] | None = None,
         scorer: Scorer | None = None) -> list[dict]:
    """Câu căn cứ cho từng lần trích nguồn [n] trong câu trả lời, đúng thứ tự xuất hiện (giao diện ghép theo thứ tự).

    Mỗi ý chấm riêng với từng nguồn nó trích, không chấm cả dòng: dòng "theo dõi A [7], B [7], C [7]" cho ba câu
    căn cứ khác nhau. Ý được ghép chủ ngữ của dòng (phần trước dấu ":" đầu dòng, thường là tên thuốc) để có ngữ cảnh.
    Nguồn là dòng tra bảng thì câu căn cứ là chính dòng đó (luật cố định, không chấm điểm).
    Không tìm được câu nào (đoạn rỗng, ý quá ngắn) thì sentence=None, weak=True: giao diện báo cần đối chiếu.
    """
    score = scorer.score if scorer is not None else _overlap_scorer
    facts = facts or []
    cache: dict[int, list[str]] = {}
    out: list[dict] = []
    for line in answer.splitlines():
        parts = claims(line)
        head = parts[0][0] if parts else ""
        subject = head.split(":", 1)[0].strip() if ":" in head[:60] else ""
        for text, refs in parts:
            query = text if not subject or text.startswith(subject) else f"{subject}: {text}"
            for n in refs:
                item = {"n": n, "claim": text, "kind": None, "sentence": None, "score": None, "weak": True, "url": None}
                if 1 <= n <= len(hits):
                    sents = cache.setdefault(n, sentences(hits[n - 1]["text"]))
                    if sents and len(text.split()) >= 2:
                        scores = score(query, sents)
                        best = max(range(len(sents)), key=lambda i: scores[i])
                        url = hits[n - 1].get("url")
                        item.update(kind="passage", sentence=sents[best], score=round(float(scores[best]), 3),
                                    weak=scores[best] < WEAK, url=text_fragment_url(url, sents[best]) if url else None)
                elif 1 <= n - len(hits) <= len(facts):
                    f = facts[n - len(hits) - 1]
                    item.update(kind="table", sentence=f["text"], weak=False, url=f.get("url"))
                out.append(item)
    return out


def find(answer: str, hits: list[dict], scorer: Scorer | None = None) -> dict[int, list[dict]]:
    """{số nguồn: [{"sentence", "score", "weak"}]}, gộp từ cite(). Chỉ xét đoạn tri thức (không xét dòng tra bảng)."""
    return _by_source(cite(answer, hits, None, scorer))


def _by_source(citations: list[dict]) -> dict[int, list[dict]]:
    found: dict[int, list[dict]] = {}
    for c in citations:
        if c["kind"] != "passage":
            continue
        if c["sentence"] not in [e["sentence"] for e in found.get(c["n"], [])]:
            found.setdefault(c["n"], []).append({"sentence": c["sentence"], "score": c["score"], "weak": c["weak"]})
    return found


def attach(sources: list[dict], hits: list[dict], answer: str, scorer: Scorer | None = None,
           citations: list[dict] | None = None) -> list[dict]:
    """Gắn câu căn cứ và link tô sáng vào danh sách nguồn (mọi câu căn cứ của mỗi nguồn, không trùng)."""
    ev = _by_source(citations if citations is not None else cite(answer, hits, None, scorer))
    for s in sources:
        items = ev.get(s["n"], [])
        for item in items:
            item["url"] = text_fragment_url(s["url"], item["sentence"])
        if items:
            s["evidence"] = items
            s["evidence_url"] = items[0]["url"]   # bấm tên nguồn: mở trang gốc tô sáng câu căn cứ đầu tiên
    return sources
