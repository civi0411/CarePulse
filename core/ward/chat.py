"""Bơm ngữ cảnh ca bệnh vào chatbox: khi người dùng gắn một ca, câu hỏi về y lệnh / soát thuốc / kế hoạch /
phiếu chăm sóc / tình trạng ca được định tuyến tới chức năng tương ứng của core/ward; câu khác vẫn đi tra cứu.

Chatbox không giữ hồ sơ: chỉ nhận mã ca, tra trạng thái ở WardService, trả thẻ kết quả. Nhật ký chat không ghi mã ca.
"""
import re

from . import knowledge as kb
from .note import care_note, note_text
from .orders import active, summary
from .service import WardService

# Thứ tự quan trọng: "soát y lệnh" là soát an toàn, không phải mở phiếu y lệnh.
_ROUTES = [
    ("safety", r"soát (an toàn|thuốc|y lệnh)|an toàn thuốc|tương tác|chỉnh liều|dị ứng|kiểm (tra|định) (thuốc|y lệnh|đơn)|cảnh báo"),
    ("note", r"phiếu chăm sóc|ghi phiếu|nhận bệnh|ghi diễn biến|diễn biến|bàn giao|09/bv"),
    ("plan", r"kế hoạch (chăm sóc|điều dưỡng)|lập kế hoạch|chẩn đoán điều dưỡng|nanda|\bnic\b|\bnoc\b"),
    ("orders", r"y lệnh|kê đơn|kê thuốc|đơn thuốc|xuất (phiếu|fhir)|in phiếu"),
    ("summary", r"tóm tắt|tổng quan|tình trạng|hồ sơ|sinh hiệu|xét nghiệm|ca này|người bệnh này|curb"),
]
_ROUTES_RX = [(v, re.compile(rx, re.IGNORECASE)) for v, rx in _ROUTES]
VIEW_MODULE = {"orders": (3, "Y lệnh theo ca"), "safety": (3, "Soát an toàn thuốc"), "plan": (2, "Kế hoạch điều dưỡng theo ca"),
               "note": (2, "Phiếu chăm sóc"), "summary": (1, "Tóm tắt ca")}
TOOL_NAME = {"orders": "draft_orders_from_pathway", "safety": "check_drug_safety_rules", "plan": "suggest_nursing_plan",
             "note": "draft_care_note_09bv01", "summary": "read_case_record"}


class CaseTools:
    """Công cụ đọc theo ngữ cảnh một ca cho agent chatbox (không ghi gì vào phiếu)."""

    def __init__(self, ward: WardService, case_id: str):
        ward.case(case_id)  # ca không tồn tại → OrderError 404
        self.ward, self.cid = ward, case_id

    @staticmethod
    def route(text: str) -> str | None:
        return next((v for v, rx in _ROUTES_RX if rx.search(text)), None)

    def _head(self) -> dict:
        h = self.ward._head(self.ward.case(self.cid))
        return {k: h[k] for k in ("id", "label", "room", "bed", "sex", "age", "treatmentDay", "allergies", "diagnoses")}

    def answer(self, view: str) -> dict:
        c, s = self.ward.case(self.cid), self.ward.sheets[self.cid]
        sm = summary(s)
        module, name = VIEW_MODULE[view]
        out = {"kind": "case", "view": view, "caseId": self.cid, "case": self._head(), "module": module, "moduleName": name}
        primary = next((d for d in out["case"]["diagnoses"] if d.get("primary")), out["case"]["diagnoses"][0])
        if view == "summary":
            rec = self.ward.record(self.cid)
            bad_v = [v["label"] for v in rec["vitals"] if v["flag"] != "normal"]
            bad_l = [lab["name"].split(" (")[0] for lab in rec["labs"] if lab["flag"] != "normal"]
            out["headline"] = (f"{primary['icd10']} {primary['title'].split(' (')[0]}. Sinh hiệu ngoài ngưỡng: {', '.join(bad_v) or 'không'}. "
                               f"Xét nghiệm bất thường: {', '.join(bad_l) or 'không'}.")
        elif view == "orders":
            out["headline"] = ("Kho tri thức chưa có phác đồ cho chẩn đoán này: AI không soạn nháp, bác sĩ tự kê." if s["mode"] == "manual" and not sm["lines"]
                               else f"Phiếu y lệnh {sm['lines']} dòng · {sm['fullyConfirmed']}/{sm['lines']} dòng đủ ba xác nhận · "
                                    f"{sm['blocked']} bị chặn · {sm['warnings']} cảnh báo.")
        elif view == "safety":
            items = []
            ids: set[str] = set()
            for ln in active(s):
                for f in ln["safety"]["findings"]:
                    items.append({"lineId": ln["id"], "order": ln["drug"] or ln["text"], **f})
                    ids.update(f["sources"])
            items.sort(key=lambda f: ["block", "warning", "info"].index(f["level"]))
            out.update(findings=items, homeMedsOutside=s["homeMedsOutside"], sources={i: kb.source_brief(i) for i in sorted(ids)},
                       egfr=c["labs"].get("33914-3"), allergies=c["allergies"])
            out["headline"] = (f"Soát bằng luật cố định trên {sm['lines']} dòng: {sum(f['level'] == 'block' for f in items)} chặn, "
                               f"{sum(f['level'] == 'warning' for f in items)} cảnh báo, {sum(f['level'] == 'info' for f in items)} lưu ý.")
        elif view == "plan":
            out["headline"] = ("Kế hoạch điều dưỡng mở khi y lệnh chính thức." if s["status"] != "official"
                               else "Y lệnh đã chính thức: điều dưỡng chọn đầu mục NANDA-I · NOC · NIC gợi ý bên dưới.")
        elif view == "note":
            note = care_note(c, s, self.ward.plans[self.cid])
            note["patient"]["diagnosis"] = primary["title"]
            out.update(note=note, text=note_text(note))
            out["headline"] = "Nháp một dòng phiếu chăm sóc theo mẫu 09/BV-01 từ hồ sơ, y lệnh chính thức và kế hoạch đã lưu."
        return out
