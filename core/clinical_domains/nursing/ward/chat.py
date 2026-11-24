"""Bơm ngữ cảnh ca bệnh vào chatbox: khi người dùng gắn một ca, bộ định tuyến (core.clinical_domains.nursing.routing)
chọn chức năng đọc theo ca (y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc, tóm tắt); câu khác vẫn đi tra cứu.

Chatbox không giữ hồ sơ: chỉ nhận mã ca, tra trạng thái ở WardService, trả thẻ kết quả. Nhật ký chat không ghi mã ca.
"""
from . import knowledge as kb
from .note import care_note, note_text
from .orders import active, summary
from .service import WardService

import re

# Thứ tự quan trọng: "soát y lệnh" là soát an toàn, không phải mở phiếu y lệnh.
_ROUTES = [
    ("safety", r"soát (an toàn|thuốc|y lệnh)|an toàn thuốc|tương tác|chỉnh liều|dị ứng|kiểm (tra|định) (thuốc|y lệnh|đơn)|cảnh báo"),
    ("paraclinical", r"x-?quang|cxr|siêu âm|doppler|ct scanner|mri|hình ảnh|điện (tâm đồ|tim)|ecg|nước tiểu|urinalysis|upcr|cấy (máu|đờm|nước tiểu)|kháng sinh đồ|\bast\b|vi sinh|khí máu|\babg\b|chỉ định (cận lâm sàng|cls)"),
    ("diagnosis", r"chẩn đoán|phân tầng|disposition|triage|cận lâm sàng|chỉ định ban đầu|chỉ định tiên quyết|phác đồ|bị (bệnh )?gì|bệnh lý gì|hướng (xử trí|điều trị)|tiên lượng|curb-?65|smart-?cop|qsofa|tiêu chí nhập viện|nhập viện hay về|nguy cơ"),
    ("note", r"phiếu chăm sóc|ghi phiếu|nhận bệnh|ghi diễn biến|diễn biến|bàn giao|09/bv"),
    ("plan", r"kế hoạch (chăm sóc|điều dưỡng)|lập kế hoạch|chẩn đoán điều dưỡng|nanda|\bnic\b|\bnoc\b"),
    ("orders", r"y lệnh|kê đơn|kê thuốc|đơn thuốc|xuất (phiếu|fhir)|in phiếu"),
    ("summary", r"tóm tắt|tổng quan|tình trạng|hồ sơ|sinh hiệu|xét nghiệm|ca này|người bệnh này"),
]
_ROUTES_RX = [(v, re.compile(rx, re.IGNORECASE)) for v, rx in _ROUTES]
VIEW_MODULE = {
    "orders": (3, "Y lệnh theo ca"),
    "safety": (3, "Soát an toàn thuốc"),
    "plan": (2, "Kế hoạch điều dưỡng theo ca"),
    "note": (2, "Phiếu chăm sóc"),
    "summary": (1, "Tóm tắt ca"),
    "diagnosis": (1, "Chẩn đoán & Phân tầng điều trị"),
    "paraclinical": (1, "Kết quả Cận lâm sàng & Chỉ định"),
}
TOOL_NAME = {
    "orders": "draft_orders_from_pathway",
    "safety": "check_drug_safety_rules",
    "plan": "suggest_nursing_plan",
    "note": "draft_care_note_09bv01",
    "summary": "read_case_record",
    "diagnosis": "evaluate_clinical_diagnosis_and_triage",
    "paraclinical": "read_paraclinical_reports_and_requests",
}


class CaseTools:
    """Công cụ đọc theo ngữ cảnh một ca cho agent chatbox (không ghi gì vào phiếu)."""

    @staticmethod
    def route(text: str) -> str | None:
        return next((v for v, rx in _ROUTES_RX if rx.search(text)), None)

    def __init__(self, ward: WardService, case_id: str):
        self.ward = ward
        self.cid = ward._resolve_cid(case_id)
        self.ward.case(self.cid)  # ca không tồn tại → OrderError 404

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
        elif view == "diagnosis":
            from core.domain.ports import FilterContext, get_diagnostic_pipeline
            pipeline = get_diagnostic_pipeline()
            loinc_map = {
                "33914-3": "egfr", "2160-0": "creatinine", "3094-0": "urea", "6690-2": "wbc",
                "1988-5": "crp", "6301-6": "inr", "2823-3": "potassium", "2951-2": "sodium",
                "10839-9": "troponin", "33762-6": "nt_probnp", "2744-1": "ph", "2019-8": "paco2"
            }
            labs_flat = {}
            for l_code, l_val in c.get("labs", {}).items():
                if isinstance(l_val, (int, float)):
                    if l_code in loinc_map:
                        labs_flat[loinc_map[l_code]] = float(l_val)
                    labs_flat[l_code] = float(l_val)

            v_dict = dict(c.get("vitals", {}))
            primary_icd = primary.get("icd10", "J18.9")

            filter_ctx = FilterContext(
                patient_id=c.get("patientId", self.cid),
                age=c.get("age", 65),
                sex="M" if c.get("sex") in ("nam", "male", "M") else ("F" if c.get("sex") in ("nu", "female", "F") else "ALL"),
                is_pregnant=bool(c.get("is_pregnant", False)),
                symptoms=c.get("symptoms", [primary.get("title", "")]),
                vitals=v_dict,
                lab_results=labs_flat,
                active_meds=c.get("homeMeds", []),
                allergies=c.get("allergies", []),
            )
            diag_res = pipeline.execute_diagnostic_pipeline(filter_ctx)
            disposition = diag_res.get("disposition", {})
            prereq_orders = diag_res.get("prerequisite_orders", {})
            ddx_list = diag_res.get("differential_diagnoses", [])

            out["headline"] = (
                f"Phân tầng: {disposition.get('recommendation', 'INPATIENT_WARD')} "
                f"({disposition.get('severity_tier', 'MODERATE')}) · "
                f"Chẩn đoán chính: {diag_res.get('primary_diagnosis', {}).get('name_vi', primary['title'])} · "
                f"{len(prereq_orders.get('workup_orders', []))} chỉ định tiên quyết · "
                f"{len(prereq_orders.get('treatment_orders', []))} phác đồ ban đầu."
            )
            out.update(
                diagnostic_result=diag_res,
                disposition=disposition,
                prerequisite_orders=prereq_orders,
                differential_diagnoses=ddx_list[:5],
                primary_diagnosis=diag_res.get("primary_diagnosis", {}),
            )
        elif view == "paraclinical":
            from core.infrastructure.repositories.sqlite_encounter_repo import sqlite_encounter_repository
            enc_id = c.get("encounterId") or (self.cid if self.cid.startswith("enc-") else f"enc-{c.get('patientId', '')}-01")
            enc = sqlite_encounter_repository.get_by_id(enc_id)
            if not enc:
                enc = sqlite_encounter_repository.get_by_id(self.cid)

            sr_list = [sr.model_dump() if hasattr(sr, "model_dump") else sr for sr in (getattr(enc, "service_requests", []) if enc else [])]
            dr_list = [dr.model_dump() if hasattr(dr, "model_dump") else dr for dr in (getattr(enc, "diagnostic_reports", []) if enc else [])]
            ast_list = [ast.model_dump() if hasattr(ast, "model_dump") else ast for ast in (getattr(enc, "microbiology_ast", []) if enc else [])]
            urine_labs = enc.get_urinalysis_labs() if enc else {}
            blood_labs = enc.get_blood_labs() if enc else {}

            # Trọng tâm MVP Cận lâm sàng: Máu (1), Nước tiểu & Thận (2), Vi sinh & Kháng sinh đồ (3)
            headline_parts = []
            if blood_labs:
                headline_parts.append(f"Máu: {len(blood_labs)} chỉ số")
            if urine_labs:
                headline_parts.append(f"Nước tiểu: {len(urine_labs)} chỉ số")
            if ast_list:
                headline_parts.append(f"Vi sinh & AST: {len(ast_list)} kháng sinh đồ")
            if sr_list:
                headline_parts.append(f"{len(sr_list)} chỉ định")

            out["headline"] = ("Khoa Xét nghiệm (LIS Core): " + " · ".join(headline_parts)) if headline_parts else "Chưa có báo cáo xét nghiệm cho ca này."
            out.update(
                blood_labs=blood_labs,
                urinalysis_labs=urine_labs,
                microbiology_ast=ast_list,
                service_requests=sr_list,
                diagnostic_reports=dr_list,  # Sẵn sàng cấu trúc cho mở rộng CĐHA & TDCN
            )
        return out
