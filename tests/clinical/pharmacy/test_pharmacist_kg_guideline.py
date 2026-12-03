"""Hướng dẫn điều trị trong đồ thị tri thức (QĐ 2760 sốt xuất huyết Dengue): toàn văn, dữ kiện, hàm tra.

Chuyển từ ai_service/tests/test_guideline.py (repo vinmec-health-insurance-alert). Bỏ phần quy tắc theo người bệnh
(patient.py, bước 6 giám định, không chuyển sang CarePulse)."""
import copy
import json
import unittest

import networkx as nx

from core.clinical_domains.pharmacy.knowledge_graph import kg, knowledge, retrieval
from core.clinical_domains.pharmacy.knowledge_graph.base import RESOURCES_ROOT

TEXT = knowledge.load("HD_SXH_Dengue_QD2760.json")
FACTS = knowledge.load("Du_kien_SXH_Dengue.json")


class GuidelineGraphTests(unittest.TestCase):
    def test_full_text_is_loaded_as_sections_and_passages(self):
        built, stats = kg.graph(), kg.stats()
        self.assertEqual(stats["nodeTypes"]["Section"], TEXT["thong_ke"]["so_muc"])
        self.assertEqual(stats["nodeTypes"]["Passage"], TEXT["thong_ke"]["so_doan"])
        self.assertEqual(TEXT["thong_ke"]["so_hinh_da_mo_ta"], 15)
        # Mục C.2.5.2 nằm dưới C.2.5 dù OCR gán cấp tiêu đề khác C.2.5.1; tiêu đề "C." bị OCR đọc thành đoạn văn đã được khôi phục.
        sections = {item["tieu_de"]: item for item in TEXT["muc"]}
        by_id = {item["id"]: item for item in TEXT["muc"]}
        self.assertEqual(by_id[sections["C.2.5.2. Tổn thương thận cấp"]["cha"]]["tieu_de"], "C.2.5. Điều trị suy tạng nặng")
        self.assertEqual(by_id[sections["C.1. Điều trị sốt xuất huyết Dengue nặng trẻ em"]["cha"]]["tieu_de"], "C. Điều trị sốt xuất huyết Dengue nặng")
        self.assertEqual(sections["C.2.6. Điều trị SXHD ở phụ nữ có thai (PNCT)"]["doi_tuong"], "pnct")
        self.assertEqual(built.nodes["qd2760:m018.5"]["source"], "QĐ 2760/QĐ-BYT, trang 11 (PDF tr.12)")
        self.assertEqual(built.nodes["qd2760:m089.4"]["source"], "QĐ 2760/QĐ-BYT, Phụ lục 17 (PDF tr.57)")
        self.assertTrue(nx.has_path(built, "qd2760:m089.4", "doc:QD2760"))

    def test_facts_link_drugs_conditions_and_lab_tests(self):
        built = kg.graph()
        avoided = {start for start, _, data in built.in_edges("disease:sxh_dengue", data=True) if data["relation"] == "AVOID_IN"}
        self.assertTrue({"drug:ibuprofen", "drug:aspirin", "drug:acetylsalicylic acid"} <= avoided)
        self.assertEqual(kg.diseases_for(["A97.1"]), ["disease:sxh_dengue"])
        self.assertEqual(kg.diseases_for(["A97"]), ["disease:sxh_dengue"])
        self.assertEqual(kg.diseases_for(["J18"]), [])
        self.assertEqual(kg.disease_named("người bệnh SXHD ngày 4"), ["disease:sxh_dengue"])
        caution = [data for start, _, data in built.in_edges("disease:sxh_dengue", data=True) if data["relation"] == "CAUTION_IN"]
        self.assertEqual({data["audience"] for data in caution}, {"tre_em"})

    def test_quote_must_be_in_the_cited_passage(self):
        broken = copy.deepcopy(FACTS)
        broken["du_kien"][0]["trich"] = "Không dùng paracetamol."
        graph = nx.MultiDiGraph(aliases={}, combos={}, diseases={})
        with self.assertRaisesRegex(kg.KnowledgeGraphError, "câu trích không có trong đoạn m018.5"):
            kg.load_guideline(graph, TEXT, broken)
        broken = copy.deepcopy(FACTS)
        broken["du_kien"][0]["quan_he"] = "TREATS"
        with self.assertRaisesRegex(kg.KnowledgeGraphError, "chưa khai báo"):
            kg.load_guideline(nx.MultiDiGraph(aliases={}, combos={}, diseases={}), TEXT, broken)

    def test_rule_quotes_are_on_the_cited_pdf_page(self):
        rules = json.loads((RESOURCES_ROOT / "clinical_rules.json").read_text(encoding="utf-8"))["rules"]
        squash = lambda text: " ".join(text.split())
        cited = [rule for rule in rules if rule["source"]["document"] == "QD2760"]
        self.assertGreaterEqual(len(cited), 7)
        for rule in cited:
            page, quote = rule["source"]["page"], squash(rule["source"]["quote"])
            with self.subTest(rule=rule["id"]):
                self.assertTrue(any(quote in squash(item["noi_dung"]) and item["trang_pdf"] <= page <= item.get("trang_pdf_cuoi", item["trang_pdf"])
                                    for item in TEXT["doan"]))


class GuidelineLookupTests(unittest.TestCase):
    def test_condition_names_resolve_to_guideline_codes(self):
        entity = retrieval.resolve("sốt xuất huyết Dengue")
        self.assertEqual(entity["kind"], "condition")
        self.assertIn("A97.1", entity["codes"])

    def test_guideline_tool_lists_drugs_tests_and_signs_with_quotes(self):
        facts, names = retrieval.run("huong_dan_benh", "SXHD")
        texts = [item["text"] for item in facts]
        self.assertEqual(names, ["SXHD"])
        self.assertTrue(texts[0].startswith("Sốt xuất huyết Dengue (A97, A97.0, A97.1, A97.2, A97.9): QĐ 2760/QĐ-BYT ngày 04/07/2023"))
        self.assertTrue(any(text.startswith("Không dùng Aspirin, Acetylsalicylic acid, Analgin, Ibuprofen trong Sốt xuất huyết Dengue") for text in texts))
        self.assertTrue(any("[mục dành cho trẻ em < 16 tuổi]" in text and "Ringer lactat" in text for text in texts))
        self.assertTrue(all("Trích: “" in text for text in texts[1:]))
        self.assertIn("Chưa có hướng dẫn chẩn đoán, điều trị của Bộ Y tế cho bệnh Parkinson", retrieval.run("huong_dan_benh", "bệnh Parkinson")[0][0]["text"])
        # Bệnh không có dữ kiện trích nhưng có bài trong thư viện hướng dẫn: liệt kê bài, kèm lưu ý khi đã có văn bản mới hơn chưa nạp.
        pneumonia = [item["text"] for item in retrieval.run("huong_dan_benh", "viêm phổi")[0]]
        self.assertTrue(any("QĐ 4235/QĐ-BYT (2012), Viêm phổi mắc phải ở cộng đồng" in text and "Lưu ý: Có QĐ 4815/QĐ-BYT năm 2020" in text for text in pneumonia))

    def test_drug_tools_include_guideline_facts(self):
        facts, _ = retrieval.run("chong_chi_dinh", "ibuprofen")
        self.assertEqual(facts[-1]["source"], "QĐ 2760/QĐ-BYT, trang 11 (PDF tr.12)")
        self.assertTrue(any("Liều tối đa của Paracetamol trong Sốt xuất huyết Dengue: 60 mg/kg/24 giờ" in item["text"] for item in retrieval.run("chi_dinh", "paracetamol")[0]))
        self.assertTrue(retrieval.run("thuoc_cho_benh", "A97.1")[0][0]["text"].startswith("Không dùng Aspirin"))

    def test_text_search_finds_passages_and_figure_descriptions(self):
        facts, _ = retrieval.run("tra_huong_dan", "chỉ định truyền tiểu cầu")
        # Văn bản ghi chỉ định truyền tiểu cầu ở mục C.1.3 (PDF tr.24) và ở bảng Phụ lục 17 (PDF tr.57).
        self.assertIn(facts[0]["source"], ("QĐ 2760/QĐ-BYT, trang 23 (PDF tr.24)", "QĐ 2760/QĐ-BYT, Phụ lục 17 (PDF tr.57)"))
        self.assertTrue(facts[0]["text"].startswith("Mục “"))
        figures = retrieval.run("tra_huong_dan", "sơ đồ suy gan cấp N-acetylcystein MELD")[0]
        self.assertTrue(any(item["text"].startswith("Mô tả sơ đồ “Phụ lục 26") and "cần đối chiếu bản gốc" in item["text"] for item in figures))
        self.assertIn("Không tìm thấy", retrieval.run("tra_huong_dan", "zzzz")[0][0]["text"])


if __name__ == "__main__":
    unittest.main()
