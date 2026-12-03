"""Thư viện hướng dẫn của Bộ Y tế: danh mục bài, quy tắc chống nạp trùng, toàn văn đã lọc, đồ thị và tìm đoạn.

Chuyển từ ai_service/tests/test_library.py (repo vinmec-health-insurance-alert)."""
import json
import re
import unittest
from pathlib import Path

from core.clinical_domains.pharmacy.knowledge_graph import kg, library, retrieval
from core.clinical_domains.pharmacy.knowledge_graph.base import icd10

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "kg"


def text_of(code):
    return json.loads(library.text_path(code).read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    def test_every_chapter_has_a_status_valid_codes_and_a_reason_when_skipped(self):
        for node, item in library.chapters().items():
            with self.subTest(node=node):
                self.assertIn(item["trang_thai"], library.STATUS)
                for code in item["icd10"]:
                    self.assertTrue(code in icd10() or any(key.startswith(code + ".") for key in icd10()), code)
                if item["trang_thai"] != "nap":
                    self.assertTrue(item.get("ghi_chu"))

    def test_skipped_chapters_point_to_a_loaded_replacement(self):
        chapters = library.chapters()
        for node, item in chapters.items():
            if item["trang_thai"] == "khong_nap":
                with self.subTest(node=node):
                    target = item["xem"]
                    self.assertTrue(target == "qd2760" or chapters[target]["trang_thai"] != "khong_nap", target)

    def test_formal_repeals_and_newer_guidelines_are_not_loaded(self):
        chapters = library.chapters()
        # Điều 3 QĐ 1851/2020 bãi bỏ 2 bài hen của QĐ 3942/2014; Điều 3 QĐ 2388/2024 bãi bỏ 4 bài của QĐ 3931/2015.
        for node in ("qd3942_2014:b02", "qd3942_2014:b03", "qd3931_2015:b05", "qd3931_2015:b06", "qd3931_2015:b07", "qd3931_2015:b21"):
            self.assertEqual(chapters[node]["trang_thai"], "khong_nap")
            self.assertTrue(chapters[node]["ghi_chu"].startswith("Bị bãi bỏ tại Điều 3"))
        # Đã có văn bản mới hơn trong thư viện: Dengue (QĐ 2760/2023), đa u tủy (QĐ 1832/2022), COPD (QĐ 2131/2026).
        self.assertEqual(chapters["qd3312_2015:b83"]["xem"], "qd2760")
        self.assertEqual(chapters["qd1514_2020:b51"]["xem"], "qd1832_2022:b37")
        self.assertEqual(chapters["qd4235_2012:b09"]["xem"], "qd2131_2026:b02")


class TextTests(unittest.TestCase):
    def test_text_files_follow_the_catalog(self):
        for code, entry in library.documents().items():
            with self.subTest(code=code):
                data = text_of(code)
                self.assertEqual([row["ma"] for row in data["bai"]], [item["ma"] for item in entry["bai"]])
                loaded = {row["ma"] for row in data["bai"] if row["trang_thai"] != "khong_nap"}
                self.assertTrue(all(row["muc"] for row in data["bai"] if row["ma"] in loaded))
                self.assertEqual({section["bai"] for section in data["muc"]}, loaded)
                self.assertEqual(data["thong_ke"]["so_doan"], len(data["doan"]))
                self.assertFalse(data["thong_ke"]["bai_khong_tim_thay"])

    def test_non_clinical_lines_are_dropped(self):
        for code in library.documents():
            for item in text_of(code)["doan"]:
                self.assertNotIn("vnras.com", item["noi_dung"], item["id"])
                self.assertFalse(re.fullmatch(r"\d{1,4}", item["noi_dung"]), item["id"])

    def test_amendment_replaces_the_amended_passage(self):
        amended = [item for item in text_of("qd5481_2020")["doan"] if item.get("sua_doi")]
        self.assertEqual(len(amended), 1)
        self.assertTrue(amended[0]["noi_dung"].startswith("b) Chế độ insulin nền – nhanh, trộn hỗn hợp (tiêm dưới da) là các lựa chọn"))
        self.assertIn("insulin trộn không được khuyến cáo", amended[0]["ban_goc"])
        self.assertIn("1353/QĐ-BYT", amended[0]["sua_doi"])

    def test_figure_passages_say_who_described_them(self):
        figures = [item for code in library.documents() for item in text_of(code)["doan"] if item["loai"] == "hinh"]
        self.assertGreater(len(figures), 200)
        self.assertTrue(all(item["nguon_mo_ta"] and item["khoi_ocr"] for item in figures))


class GraphTests(unittest.TestCase):
    def test_chapters_and_replacements_are_in_the_graph(self):
        built = kg.graph()
        self.assertEqual(sum(data["node_type"] == "GuidelineChapter" for _, data in built.nodes(data=True)), len(library.chapters()))
        for start, end, data in built.edges(data=True):
            if data["relation"] == "REPLACED_BY":
                self.assertIn(end, built)
                self.assertEqual(built.nodes[start]["status"], "khong_nap")

    def test_chapters_for_prefers_the_exact_code_then_newer_documents(self):
        self.assertEqual(kg.chapters_for(["E11"])[0], "qd5481_2020:b01")
        self.assertEqual(kg.chapters_for(["E11.2"])[0], "qd2388_2024:b02")
        # Lơ xê mi kinh dòng bạch cầu hạt: chỉ bài của QĐ 1832/2022; bài cũ của QĐ 1514/2020 không nạp.
        self.assertEqual(kg.chapters_for(["C92.1"]), ["qd1832_2022:b23"])
        self.assertEqual(kg.chapters_for(["G20"]), [])


class SearchTests(unittest.TestCase):
    def test_pharmacist_questions_find_an_answering_chapter_in_the_top_five(self):
        for case in json.loads((FIXTURES / "huong_dan_tra_cuu.json").read_text(encoding="utf-8"))["cau_hoi"]:
            with self.subTest(case=case["id"], hoi=case["hoi"]):
                self.assertTrue(all(library.chapters()[node]["trang_thai"] != "khong_nap" for node in case["bai"]))
                found = [row["chapter"] for row in library.passages(kg.search_passages(case["hoi"], 5))]
                self.assertTrue(set(found) & set(case["bai"]), f"tìm được {found}")

    def test_skipped_chapters_are_not_searchable(self):
        found = library.passages(kg.search_passages("sốt xuất huyết Dengue truyền dịch chống sốc", 5))
        self.assertTrue(found)
        self.assertFalse([row for row in found if row["doc"] == "qd3312_2015"])
        self.assertFalse([row for row in library.passages(kg.search_passages("lơ xê mi kinh dòng bạch cầu hạt", 10)) if row["doc"] == "qd1514_2020"])

    def test_scope_limits_results_to_documents_or_chapters(self):
        self.assertTrue(all(item.startswith("qd2760:") for item in kg.search_passages("chỉ định truyền tiểu cầu", 5, documents=["qd2760"])))
        rows = library.passages(kg.search_passages("chỉ định truyền tiểu cầu", 5, chapters=["qd1832_2022:b39"]))
        self.assertTrue(rows and all(row["chapter"] == "qd1832_2022:b39" for row in rows))

    def test_text_tool_uses_the_icd_code_and_shows_notes_and_amendments(self):
        facts, _ = retrieval.run("tra_huong_dan", "metformin mức lọc cầu thận E11")
        self.assertTrue(facts[0]["source"].startswith("QĐ 5481/QĐ-BYT (2020)"))
        amended = retrieval.run("tra_huong_dan", "insulin trộn hỗn hợp bệnh nặng không nguy kịch")[0][0]
        self.assertIn("đoạn đã sửa đổi theo Quyết định 1353/QĐ-BYT", amended["text"])
        pneumonia = retrieval.run("tra_huong_dan", "kháng sinh viêm phổi mắc phải ở cộng đồng người lớn")[0]
        self.assertTrue(any("Lưu ý của bài: Có QĐ 4815/QĐ-BYT năm 2020" in item["text"] for item in pneumonia if item["source"].startswith("QĐ 4235")))

    def test_machine_read_figures_are_labelled(self):
        row = next(row for row in library.passages(kg.search_passages("lưu đồ chẩn đoán bệnh phổi tắc nghẽn mạn tính FEV1/FVC", 10)) if row["kind"] == "hinh")
        self.assertIn("chữ trong sơ đồ do máy đọc, chưa đối chiếu ảnh gốc", retrieval.passage_fact(row)["text"])


if __name__ == "__main__":
    unittest.main()
