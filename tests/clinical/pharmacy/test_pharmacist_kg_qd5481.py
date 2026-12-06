"""Bộ kiểm thử dựng từ văn bản gốc QĐ 5481/QĐ-BYT (đái tháo đường típ 2, sửa đổi bởi QĐ 1353/QĐ-BYT), không cần LLM.

1. Câu trích của quy tắc bước 6 có nguyên văn trong toàn văn đã lọc, ở đúng trang in ghi trong quy tắc.
2. Dữ kiện trong đồ thị: bệnh, thuốc dùng, chống chỉ định, liều tối đa, xét nghiệm, đều kèm câu trích và trang.

Chuyển từ ai_service/tests/test_qd5481.py (repo vinmec-health-insurance-alert). Bỏ kịch bản quy tắc theo người bệnh
(patient.py, không chuyển sang CarePulse); quy tắc vẫn có trong data/pharmacist/kg/clinical_rules.json.
"""
import json
import unittest

from core.clinical_domains.pharmacy.knowledge_graph import kg, library, retrieval
from core.clinical_domains.pharmacy.knowledge_graph.base import RESOURCES_ROOT

TEXT = json.loads(library.text_path("qd5481_2020").read_text(encoding="utf-8"))
RULES = json.loads((RESOURCES_ROOT / "clinical_rules.json").read_text(encoding="utf-8"))
squash = lambda text: " ".join(text.split())


class SourceTests(unittest.TestCase):
    def test_rule_quotes_are_verbatim_on_the_cited_page(self):
        for rule in RULES["rules"]:
            if rule["source"]["document"] != "QD5481":
                continue
            with self.subTest(rule=rule["id"]):
                quote, page = squash(rule["source"]["quote"]), rule["source"]["page"]
                self.assertTrue(any(quote in squash(item["noi_dung"]) and item["trang_in"] == page for item in TEXT["doan"]))

    def test_drug_selection_flowchart_replaces_the_ocr_fragments(self):
        # OCR cắt Hình 2 (PDF tr.23) thành khoảng 90 tiêu đề vụn; toàn văn giữ một mô tả đọc từ ảnh trang PDF thay cho chúng.
        self.assertFalse([item for item in TEXT["muc"] if item["tieu_de"].startswith("CÂN PHẢI HẠN CHẾ TĂNG CÂN")])
        figure = [item for item in TEXT["doan"] if item.get("tieu_de", "").startswith("Hình 2: Lược đồ lựa chọn thuốc")]
        self.assertEqual(len(figure), 1)
        self.assertEqual((figure[0]["trang_pdf"], figure[0]["nguon_mo_ta"]), (23, "Mô tả do AI đọc từ ảnh trang PDF, cần đối chiếu bản gốc"))
        found = retrieval.run("tra_huong_dan", "chi phí là vấn đề chính SU TZD E11")[0]
        self.assertTrue(any("Hình 2: Lược đồ lựa chọn thuốc" in item["text"] and "do AI đọc ảnh" in item["text"] for item in found))

    def test_amended_passage_carries_the_amendment(self):
        # QĐ 1353/2021 sửa điểm b mục 3 trang 37: insulin trộn, hỗn hợp cũng là lựa chọn ở bệnh nặng không nguy kịch.
        amended = [item for item in TEXT["doan"] if item.get("sua_doi")]
        self.assertEqual([item["trang_in"] for item in amended], [37])


class GraphTests(unittest.TestCase):
    def test_disease_has_icd_codes_and_cited_facts(self):
        self.assertEqual(kg.disease_named("đái tháo đường type 2"), ["disease:dtd_tip2"])
        self.assertIn("disease:dtd_tip2", kg.diseases_for(["E11.9"]))
        relations = {data["relation"] for _, _, data in kg.guideline_facts(["disease:dtd_tip2"])}
        self.assertEqual(relations, {"RECOMMENDED_FOR", "CAUTION_IN", "DOSE_LIMIT", "DIAGNOSED_BY", "LAB_THRESHOLD", "MONITORED_BY"})
        for _, _, data in kg.guideline_facts(["disease:dtd_tip2"]):
            self.assertTrue(data["source"].startswith("QĐ 5481/QĐ-BYT (2020), "))
            self.assertTrue(data["passage"].startswith("qd5481_2020:m"))

    def test_lookups_quote_the_guideline(self):
        texts = [item["text"] for item in retrieval.run("huong_dan_benh", "E11")[0]]
        self.assertTrue(texts[0].startswith("Đái tháo đường típ 2 (E11"))
        self.assertTrue(any(text.startswith("Metformin trong Đái tháo đường típ 2: lựa chọn đầu tiên") for text in texts))
        self.assertTrue(any("HbA1c" in text and "< 7% (53 mmol/mol)" in text for text in texts))
        contraindications = [item["text"] for item in retrieval.run("chong_chi_dinh", "pioglitazon")[0]]
        self.assertTrue(any("suy tim độ III-IV (NYHA)" in text and "Trích: “" in text for text in contraindications))
        doses = [item["text"] for item in retrieval.run("chi_dinh", "gliclazid")[0]]
        self.assertTrue(any("Liều tối đa của Gliclazid trong Đái tháo đường típ 2: 320 mg/ngày" in text for text in doses))


if __name__ == "__main__":
    unittest.main()
