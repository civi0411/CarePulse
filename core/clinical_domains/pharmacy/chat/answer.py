"""Soạn câu trả lời có trích nguồn và kiểm tra trích dẫn. THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Quy tắc:
  - LLM chỉ được dùng các đoạn đã đánh số [1], [2]... (đoạn tri thức và dòng tra bảng).
  - Mỗi ý phải kèm số nguồn. Số nguồn không khớp đoạn nào thì coi là lỗi.
  - Không có đoạn nào thì trả "không tìm thấy nguồn", không gọi LLM.
  - Không lưu hội thoại. Che định danh trước khi gửi câu hỏi ra ngoài.
  - Tương tác thuốc và liều theo Clcr lấy từ bảng tra (luật cố định), LLM chỉ diễn đạt lại, không tự suy ra.
"""
from __future__ import annotations

import re

from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.governance.prompt_guard import PromptInjectionDetectedError, prompt_guard
from core.infrastructure.llm.client import generate_text
from core.infrastructure.llm.gateway import llm_gateway

from ..rag import config

redact = pii_redactor.redact_clinical_text   # che định danh trước khi gửi LLM (Bất biến 4)

NOT_FOUND = ("Không tìm thấy nguồn phù hợp trong kho tri thức hiện có. "
             "Vui lòng đối chiếu tài liệu chuyên môn.")

# Chữ ngoài Latin mà model đôi khi chèn giữa câu (Kirin, Do Thái, Ả Rập, Devanagari, Thái, Hàn, Nhật, Hán).
# Không chặn chữ Hy Lạp: thuật ngữ dược có α, β, µ.
_FOREIGN = re.compile(r"[Ѐ-ӿ֐-ۿݐ-ݿऀ-ॿ฀-๿ᄀ-ᇿ"
                      r"぀-ヿ㄰-㆏㐀-䶿一-鿿가-힯豈-﫿]")

SYSTEM = """Bạn hỗ trợ dược sĩ lâm sàng soát y lệnh và tra cứu thông tin thuốc.
Chỉ trả lời dựa trên các nguồn được đánh số bên dưới. Không dùng kiến thức ngoài.
Sau mỗi ý, ghi số nguồn trong ngoặc vuông, ví dụ [1] hoặc [2][3].
Nếu nguồn không đủ để trả lời một ý, ghi rõ "không tìm thấy nguồn" cho ý đó.
Không tự tính hay tự suy ra liều. Chỉ nêu liều, ngưỡng chức năng thận, tần suất đúng như nguồn ghi.
Không tự tính hay quy đổi bất kỳ con số nào: tốc độ truyền, thời gian truyền, số giọt, tổng liều trong ngày, đổi đơn vị.
Ý nào cần phép tính thì ghi "cần tính lại theo y lệnh và dụng cụ đang dùng", không đưa con số tự tính.
Mỗi số nguồn đặt ngay sau ý mà nguồn đó chứa đúng thông tin; không gắn một số nguồn cho ý nguồn đó không nói.
Ô bảng ghi "ô trống" là thiếu dữ liệu: nói rõ thiếu dữ liệu, cần dược sĩ đối chiếu trang gốc; không suy ra từ cột khác.
Nguồn nhãn thuốc FDA là nhãn Mỹ, có thể khác thực hành tại Việt Nam; nói rõ khi dùng nguồn này để nêu liều.
Các dòng "QĐ 5948" là tra danh mục tương tác thuốc chống chỉ định của Bộ Y tế: luôn nêu cặp đó đầu tiên,
nói rõ thuộc danh mục chống chỉ định, kèm hậu quả và cách xử trí đúng như dòng đó (giữ cả điều kiện áp dụng nếu có).
Các dòng "DDInter" là kết quả tra bảng tương tác: chỉ có mức độ, không có cơ chế; nêu đúng mức độ ghi trong dòng đó.
Các dòng "Bảng liều theo Clcr" là tra bảng Phụ lục 1 QĐ 2147: nêu đúng ô ứng với mức Clcr, không nội suy giữa các ô.
Bảng tính theo Clcr (ml/phút). Nếu y lệnh chỉ ghi eGFR, nói rõ cần tính Clcr trước khi chọn cột.
Các dòng "Danh mục thuốc BHYT" là tra bảng Phụ lục I TT 20/2022: nêu đúng có hay không trong danh mục và đường dùng.
Nguồn không có nội dung điều kiện thanh toán: chỉ nói "có điều kiện thanh toán" và dẫn trang bản gốc, không tự nêu điều kiện.
Khi người dùng dán y lệnh, đi lần lượt từng dòng thuốc: điểm cần theo dõi hoặc cần đối chiếu, kèm nguồn.
Trả lời bằng tiếng Việt, ngắn gọn, giữ nguyên tên thuốc và đơn vị. Chỉ dùng chữ Latin (tiếng Việt, tiếng Anh).
Định dạng: gạch đầu dòng ngắn, mỗi ý một dòng kèm số nguồn ở cuối dòng. Không dùng bảng, không dùng tiêu đề markdown.
Chép đúng con số như trong nguồn (liều, khoảng cách liều, ngưỡng Clcr); không đổi đơn vị, không quy đổi hàm lượng.
Tóm tắt bằng lời của bạn, không chép nguyên văn dài.
Đây là thông tin tham khảo cho dược sĩ, không thay quyết định chuyên môn."""

def format_sources(hits: list[dict], facts: list[dict] | None = None) -> str:
    """Đoạn tri thức đánh số trước, dữ kiện tra bảng (DDInter, liều theo Clcr) đánh số tiếp theo."""
    blocks = []
    for i, h in enumerate(hits, 1):
        page = f", trang {h['page']}" if h.get("page") else ""
        blocks.append(f"[{i}] {h['doc_title']} — {h['section_title']}{page}\n{h['text']}")
    for j, f in enumerate(facts or [], len(hits) + 1):
        blocks.append(f"[{j}] {f['title']} — {f['section']}\n{f['text']}")
    return "\n\n".join(blocks)


def verify_citations(answer: str, n_sources: int) -> tuple[list[int], list[int]]:
    """Trả về (số nguồn hợp lệ đã dùng, số nguồn không tồn tại)."""
    cited = sorted({int(x) for x in re.findall(r"\[(\d+)\]", answer)})
    valid = [c for c in cited if 1 <= c <= n_sources]
    invalid = [c for c in cited if c not in valid]
    return valid, invalid


def source_list(hits: list[dict], used: list[int], facts: list[dict] | None = None) -> list[dict]:
    """Danh sách nguồn hiện cho người dùng: tên tài liệu, mục, trang, ngày, link."""
    rows = list(hits) + [
        {"source_id": f.get("source_id", ""), "doc_title": f["title"], "section_title": f["section"],
         "published_date": f.get("published_date"), "retrieved_at": f.get("retrieved_at"), "url": f["url"],
         "license": f.get("license"), "page": f.get("page")}
        for f in facts or []
    ]
    return [
        {"n": i, "source_id": rows[i - 1].get("source_id", ""),
         "title": rows[i - 1]["doc_title"], "section": rows[i - 1]["section_title"],
         "page": rows[i - 1].get("page"), "published_date": rows[i - 1].get("published_date"),
         "retrieved_at": rows[i - 1].get("retrieved_at"), "url": rows[i - 1]["url"],
         "license": rows[i - 1].get("license")}
        for i in used
    ]


# Kiểm số liệu: mỗi cặp (số, đơn vị) trong câu trả lời phải có trong nguồn được trích ở cùng dòng/câu,
# hoặc trong y lệnh và câu hỏi. Luật cố định, không dùng LLM. Không bắt được việc lấy nhầm một con số
# có thật trong nguồn (vd. nhầm cột của bảng), chỉ bắt số không có trong nguồn.
_NUM_UNIT = re.compile(
    r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(mg/kg|mcg|µg|micrograms?|milligrams?|mg|grams?|g|ml/phút|ml/ph|ml/min|"
    r"ml/minute|ml|giọt/phút|giọt|phút|minutes?|mins?|giờ|hours?|hrs?|h|"
    r"ngày|days?|tuần|weeks?|%|ui|iu|đơn vị|units?)(?![a-zà-ỹ])", re.I)
_UNIT = {"mcg": "mcg", "µg": "mcg", "microgram": "mcg", "micrograms": "mcg", "mg": "mg", "milligram": "mg",
         "milligrams": "mg", "g": "g", "gram": "g", "grams": "g", "mg/kg": "mg/kg", "ml": "ml",
         "ml/phút": "ml/min", "ml/ph": "ml/min", "ml/min": "ml/min", "ml/minute": "ml/min",
         "giọt/phút": "gtt/min", "giọt": "gtt", "phút": "min", "minute": "min", "minutes": "min",
         "min": "min", "mins": "min",
         "giờ": "h", "hour": "h", "hours": "h", "hr": "h", "hrs": "h", "h": "h",
         "ngày": "d", "day": "d", "days": "d", "tuần": "w", "week": "w", "weeks": "w",
         "%": "%", "ui": "iu", "iu": "iu", "đơn vị": "iu", "unit": "iu", "units": "iu"}
_TO_MG = {"g": 1000.0, "mg": 1.0, "mcg": 0.001}   # đổi khối lượng về mg để so (1 g = 1000 mg)


def _quantities(text: str) -> set[tuple[float, str]]:
    out = set()
    for value, unit in _NUM_UNIT.findall(text):
        unit = _UNIT.get(unit.lower(), unit.lower())
        v = float(value.replace(",", "."))
        if unit in _TO_MG:
            v, unit = round(v * _TO_MG[unit], 6), "mg"
        out.add((v, unit))
    return out


def unverified_numbers(answer: str, hits: list[dict], facts: list[dict], context: str = "") -> list[dict]:
    """Các số liệu trong câu trả lời không tìm thấy trong nguồn được trích (theo từng dòng/câu)."""
    texts = [h["text"] for h in hits] + [f["text"] for f in facts]
    allowed_context = _quantities(context)
    out = []
    for line in answer.splitlines():
        line_refs = {int(n) for n in re.findall(r"\[(\d+)\]", line)}
        for seg in re.split(r"(?<=[.;])\s+", line):
            found = _quantities(seg)
            if not found:
                continue
            refs = {int(n) for n in re.findall(r"\[(\d+)\]", seg)} or line_refs
            pool = [texts[n - 1] for n in refs if 1 <= n <= len(texts)] or texts
            allowed = allowed_context | set().union(*(_quantities(t) for t in pool))
            missing = sorted(q for q in found if q not in allowed)
            if missing:
                out.append({"segment": seg.strip(), "values": [f"{v:g} {u}" for v, u in missing]})
    return out


def verify_with(hits: list[dict]) -> list[dict]:
    """Nguồn chỉ dẫn để dược sĩ tự đối chiếu (không nạp nội dung). Gắn theo bệnh của các đoạn tìm được."""
    diseases = {h.get("disease") for h in hits if h.get("disease")}
    return [v for v in config.VERIFY_WITH if v["disease"] in diseases]


def generate(question: str, hits: list[dict], order_text: str = "",
             facts: list[dict] | None = None) -> dict:
    """Gọi LLM qua shared/llm. facts: dữ kiện tra bảng, xem assistant.py. Văn bản người dùng được che định danh."""
    facts = facts or []
    if not hits and not facts:
        return {"answer": NOT_FOUND, "sources": [], "ok": True, "unverified": []}

    user_ctx = f"Y lệnh:\n{order_text.strip()}\n\nCâu hỏi: {question}" if order_text.strip() else f"Câu hỏi: {question}"
    if not prompt_guard.inspect(user_ctx).is_safe:
        return {"answer": NOT_FOUND, "sources": [], "ok": False, "unverified": [], "reason": "prompt_injection"}

    user = f"Nguồn:\n{format_sources(hits, facts)}\n\n"
    if order_text.strip():
        user += f"Y lệnh (đã che định danh):\n{llm_gateway._airlock_scrub(order_text)}\n\n"
    user += f"Câu hỏi: {llm_gateway._airlock_scrub(question)}"

    result = generate_text(SYSTEM, user)
    if result.stop != "refusal" and _FOREIGN.search(result.text):
        result = generate_text(SYSTEM, user)   # chữ lạ thường xuất hiện ngẫu nhiên: gọi lại một lần
    if result.stop == "refusal":
        return {"answer": NOT_FOUND, "sources": [], "ok": False, "unverified": [], "reason": "refusal"}
    answer = result.text
    if _FOREIGN.search(answer):   # vẫn lỗi: bỏ cả câu trả lời, không xoá chữ lạ (xoá thì có thể đổi nghĩa câu)
        return {"answer": NOT_FOUND, "sources": [], "ok": False, "unverified": [], "reason": "foreign_script"}
    valid, invalid = verify_citations(answer, len(hits) + len(facts))
    # Không có trích dẫn hợp lệ, hoặc trích nguồn không tồn tại: không tin câu trả lời
    ok = bool(valid) and not invalid and result.stop != "max_tokens"
    unverified = unverified_numbers(answer, hits, facts, f"{order_text}\n{question}") if ok else []
    reason = None if ok else ("truncated" if result.stop == "max_tokens" else "citations")
    return {"answer": answer if ok else NOT_FOUND, "sources": source_list(hits, valid, facts) if ok else [],
            "ok": ok, "unverified": unverified, "reason": reason}
