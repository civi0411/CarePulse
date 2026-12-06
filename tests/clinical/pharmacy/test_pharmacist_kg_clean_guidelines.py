"""Công cụ lọc OCR hướng dẫn Bộ Y tế (scripts/pharmacy_kg/clean_guidelines.py, draft_figure_text.py).

Chuyển từ tests/test_clean_guidelines.py (repo vinmec-health-insurance-alert)."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.pharmacy_kg.clean_guidelines import bare, clean_document, marker, similarity, style
from scripts.pharmacy_kg.draft_figure_text import describe


def block(page, number, kind, html):
    return {"id": f"/page/{page}/{kind}/{number}", "block_type": kind, "html": html}


# Ba trang: phần quyết định, bài 1 (có tài liệu tham khảo, có đoạn được sửa đổi), bài 2 (không nạp).
PAGES = [
    [
        block(0, 0, "SectionHeader", "<h1>QUYẾT ĐỊNH</h1>"),
        block(0, 1, "Text", "<p>Số: 12/QĐ-BYT ngày 4 tháng 7 năm 2023 Về việc ban hành Hướng dẫn X BỘ TRƯỞNG BỘ Y TẾ Điều 3. Quyết định này thay thế Quyết định số 99/QĐ-BYT ngày 1/1/2019</p>"),
        block(0, 2, "SectionHeader", "<h2>MỤC LỤC</h2>"),
    ],
    [
        block(1, 0, "PageHeader", "<p>5</p>"),
        block(1, 1, "SectionHeader", "<h1>Bài 1. VIÊM PHỔI Ở TRẺ EM</h1>"),
        block(1, 2, "SectionHeader", "<h3>1. ĐẠI CƯƠNG</h3>"),
        block(1, 3, "Text", "<p>Viêm phổi là bệnh thường gặp.</p>"),
        block(1, 4, "SectionHeader", "<h2>2. ĐIỀU TRỊ</h2>"),
        block(1, 5, "SectionHeader", "<h5>2.1. Kháng sinh</h5>"),
        block(1, 6, "ListGroup", "<ul><li>a) Dùng amoxicilin 50 mg/kg/ngày.</li><li>b) Không dùng thuốc Y.</li></ul>"),
        block(1, 7, "Text", "<p>https://vnras.com/</p>"),
        block(1, 8, "SectionHeader", "<h2>TÀI LIỆU THAM KHẢO</h2>"),
        block(1, 9, "Text", "<p>1. Tác giả A (2010). Sách B.</p>"),
    ],
    [
        block(2, 0, "PageHeader", "<p>6</p>"),
        block(2, 1, "SectionHeader", "<h1>Bài 2. SỐT XUẤT HUYẾT</h1>"),
        block(2, 2, "Text", "<p>Nội dung cũ không nạp.</p>"),
    ],
]
ENTRY = {
    "ma": "qd12_2023", "so_hieu": "12/QĐ-BYT", "ngay_ban_hanh": "04/07/2023", "ten": "Hướng dẫn X", "chuyen_khoa": "Nhi", "doi_tuong": "tre_em",
    "file_ocr": "x---",
    "sua_doi": [{"tim": "b) Không dùng thuốc Y", "thay": "b) Thuốc Y chỉ dùng khi dị ứng amoxicilin.", "nguon": "QĐ 13/QĐ-BYT"}],
    "bai": [
        {"ma": "b01", "tieu_de": "Bài 1. Viêm phổi ở trẻ em", "chuong": None, "trang": 5, "kieu_trang": "in", "icd10": ["J18"], "doi_tuong": None, "trang_thai": "nap"},
        {"ma": "b02", "tieu_de": "Bài 2. Sốt xuất huyết", "chuong": None, "trang": 6, "kieu_trang": "in", "icd10": ["A97"], "doi_tuong": None,
         "trang_thai": "khong_nap", "ghi_chu": "Đã có văn bản mới hơn.", "xem": "qd2760"},
    ],
}


class HelperTests(unittest.TestCase):
    def test_titles_are_compared_without_numbers_and_diacritics(self):
        self.assertEqual(bare("Bài 12. Hướng dẫn chẩn đoán và điều trị Ho kéo dài"), "ho keo dai")
        self.assertEqual(marker("CHƯƠNG IV: THẦN KINH"), ("chuong", 4))
        self.assertEqual(marker("15. HỘI CHỨNG"), ("so", 15))
        self.assertGreater(similarity("Bài 1. Viêm phổi ở trẻ em", "BÀI 1. VIÊM PHỔI Ở TRẺ EM"), 0.9)
        # Cùng loại số mà khác số là hai bài khác nhau dù tên giống.
        self.assertEqual(similarity("Chương 2. Dự phòng TTHKTM", "CHƯƠNG 4. DỰ PHÒNG TTHKTM"), 0.0)

    def test_heading_styles(self):
        self.assertEqual([style(title) for title in ("I. ĐẠI CƯƠNG", "1. Chẩn đoán", "1.2. Điều trị", "A. Người lớn", "a) Liều", "(1) Nhẹ", "Lưu ý", "PHỤ LỤC 2")],
                         ["R", "N1", "N2", "A", "a", "P", "U", "PL"])

    def test_figure_draft_keeps_vietnamese_labels_and_drops_english(self):
        markup = ('<img alt="Flowchart: x"/><div class="img-description"><p class="img-text">The flowchart shows the steps from the box.</p>'
                  '<pre class="mermaid">graph TD; A["<b>Sốc</b>"] --&gt;|Không cải thiện| B["Truyền dịch 20 ml/kg"]; B --&gt; H</pre></div>')
        self.assertEqual(describe(markup), "Sốc → [Không cải thiện] Truyền dịch 20 ml/kg")


class CleanDocumentTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        document = {"children": [{"page": index, "children": blocks} for index, blocks in enumerate(PAGES)]}
        Path(self.folder.name, "datalab-convert-x---test.json").write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
        self.result = clean_document(json.loads(json.dumps(ENTRY)), self.folder.name, {})

    def tearDown(self):
        self.folder.cleanup()

    def test_chapters_are_found_and_skipped_ones_left_out(self):
        rows = {row["ma"]: row for row in self.result["bai"]}
        self.assertEqual((rows["b01"]["trang_in"], rows["b01"]["trang_pdf"], rows["b01"]["khop"]), (5, 2, "theo_ten"))
        self.assertIsNone(rows["b02"]["muc"])
        self.assertEqual({section["bai"] for section in self.result["muc"]}, {"b01"})
        self.assertNotIn("Nội dung cũ không nạp.", [item["noi_dung"] for item in self.result["doan"]])

    def test_sections_nest_by_numbering_and_inherit_audience(self):
        sections = {section["tieu_de"]: section for section in self.result["muc"]}
        root = sections["Bài 1. Viêm phổi ở trẻ em"]
        self.assertEqual((root["cap"], root["doi_tuong"]), (1, "tre_em"))
        self.assertEqual(sections["1. ĐẠI CƯƠNG"]["cha"], root["id"])
        self.assertEqual(sections["2. ĐIỀU TRỊ"]["cha"], root["id"])
        self.assertEqual(sections["2.1. Kháng sinh"]["cha"], sections["2. ĐIỀU TRỊ"]["id"])
        self.assertEqual(sections["2.1. Kháng sinh"]["cap"], 3)

    def test_a_described_figure_replaces_a_run_of_ocr_fragments(self):
        figures = {"qd12_2023|/page/1/SectionHeader/4": {"tieu_de": "Hình 1. Lược đồ", "mo_ta": "Điều trị → kháng sinh", "nguon_mo_ta": "AI",
                                                         "thay_den": "/page/1/ListGroup/6"}}
        # Đoạn được sửa đổi nằm trong dãy khối bị thay: bỏ sửa đổi, nếu không công cụ dừng vì không tìm thấy đoạn cần sửa.
        entry = {key: value for key, value in json.loads(json.dumps(ENTRY)).items() if key != "sua_doi"}
        result = clean_document(entry, self.folder.name, figures)
        self.assertEqual([item["noi_dung"] for item in result["doan"]], ["Viêm phổi là bệnh thường gặp.", "Điều trị → kháng sinh"])
        self.assertEqual(result["thong_ke"]["da_bo"]["khối sơ đồ thay bằng mô tả"], 3)
        self.assertNotIn("2. ĐIỀU TRỊ", [section["tieu_de"] for section in result["muc"]])

    def test_references_and_web_lines_are_dropped_and_amendments_applied(self):
        texts = [item["noi_dung"] for item in self.result["doan"]]
        self.assertEqual(texts, ["Viêm phổi là bệnh thường gặp.", "a) Dùng amoxicilin 50 mg/kg/ngày.", "b) Thuốc Y chỉ dùng khi dị ứng amoxicilin."])
        amended = self.result["doan"][-1]
        self.assertEqual((amended["sua_doi"], amended["ban_goc"]), ("QĐ 13/QĐ-BYT", "b) Không dùng thuốc Y."))
        self.assertEqual(self.result["van_ban"]["thay_the"], "Quyết định 99/QĐ-BYT ngày 1/1/2019")
        self.assertGreaterEqual(self.result["thong_ke"]["da_bo"]["mục không phải chuyên môn"], 2)


if __name__ == "__main__":
    unittest.main()
