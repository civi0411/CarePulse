"""Công cụ lọc OCR hướng dẫn Bộ Y tế (scripts/pharmacy_kg/clean_ocr.py).

Chuyển từ tests/test_clean_ocr.py (repo vinmec-health-insurance-alert)."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.pharmacy_kg.clean_ocr import clean


def block(block_id, kind, html):
    return {"id": block_id, "block_type": kind, "html": html}


PAGES = [
    [
        block("/page/0/SectionHeader/0", "SectionHeader", "<h1>QUYẾT ĐỊNH</h1>"),
        block("/page/0/Text/1", "Text", "<p>Số: 123/QĐ-BYT Hà Nội, ngày 4 tháng 7 năm 2023 Về việc ban hành Hướng dẫn điều trị bệnh X BỘ TRƯỞNG BỘ Y TẾ</p>"),
        block("/page/0/Picture/2", "Picture", "<img alt='con dấu'>"),
        block("/page/0/SectionHeader/3", "SectionHeader", "<h2>I. ĐẠI CƯƠNG</h2>"),
        block("/page/0/Text/4", "Text", "<p>Bệnh được chia làm 3 mức độ (theo Tổ chức Y tế</p>"),
    ],
    [
        block("/page/1/PageHeader/0", "PageHeader", "<p>2</p>"),
        block("/page/1/Text/1", "Text", "<p>thế giới năm 2009).</p>"),
        block("/page/1/SectionHeader/2", "SectionHeader", "<h3>A. Điều trị bệnh X</h3>"),
        block("/page/1/ListGroup/3", "ListGroup", "<ul><li>Không dùng thuốc Y.</li><li>Liều <math>\\geq 10</math> mg/kg.</li></ul>"),
        block("/page/1/Text/4", "Text", "<p>B. Điều trị bệnh X nặng: người bệnh phải được nhập viện.</p>"),
        block("/page/1/SectionHeader/5", "SectionHeader", "<h4>B.1. Đối với trẻ em (&lt; 16 tuổi)</h4>"),
        block("/page/1/SectionHeader/6", "SectionHeader", "<h6>B.1.1. Sốc</h6>"),
        block("/page/1/Text/7", "Text", "<p>Truyền dịch.</p>"),
        block("/page/1/SectionHeader/8", "SectionHeader", "<h5>B.1.2. Xuất huyết</h5>"),
        block("/page/1/Figure/9", "Figure", "<img alt='sơ đồ'>"),
    ],
    [
        block("/page/2/SectionHeader/0", "SectionHeader", "<h2>PHỤ LỤC 2 PHÂN ĐỘ (Ban hành kèm theo Quyết định số 123/QĐ-BYT)</h2>"),
        block("/page/2/Text/1", "Text", "<p>(Ban hành kèm theo Quyết định số 123/QĐ-BYT ngày 04 tháng 7 năm 2023)</p>"),
        block("/page/2/Table/2", "Table", "<table><tr><th>Phân độ</th><th>Nặng</th></tr><tr><td>Gan</td><td>AST <math>\\geq 1000</math></td></tr></table>"),
    ],
]
FIGURES = {"/page/1/Figure/9": {"tieu_de": "Sơ đồ xử trí xuất huyết", "mo_ta": "Truyền hồng cầu lắng 5 ml/kg.", "luu_y": "Số in mờ."}}


class CleanOcrTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "ocr.json"
        self.source.write_text(json.dumps({"children": [{"children": blocks} for blocks in PAGES]}, ensure_ascii=False), encoding="utf-8")
        self.result = clean([(self.source, 1)], total_pages=4, figures=FIGURES)
        self.sections = {item["tieu_de"]: item for item in self.result["muc"]}
        self.paragraphs = {item["id"]: item for item in self.result["doan"]}

    def test_document_information_and_dropped_parts(self):
        self.assertEqual(self.result["van_ban"]["so_hieu"], "123/QĐ-BYT")
        self.assertEqual(self.result["van_ban"]["ngay_ban_hanh"], "04/07/2023")
        self.assertEqual(self.result["thong_ke"]["trang_pdf_chua_ocr"], "4")
        self.assertEqual(self.result["thong_ke"]["da_bo"]["hình ngoài nội dung"], 1)
        self.assertEqual(self.result["thong_ke"]["da_bo"]["ghi chú ban hành kèm theo"], 1)

    def test_sections_form_a_tree_with_audience(self):
        by_id = {item["id"]: item for item in self.result["muc"]}
        parent = lambda title: by_id[self.sections[title]["cha"]]["tieu_de"] if self.sections[title]["cha"] else None
        # "B." bị OCR đọc thành đoạn văn được khôi phục thành mục cùng cấp với "A.".
        self.assertEqual(parent("B. Điều trị bệnh X nặng"), "I. ĐẠI CƯƠNG")
        self.assertEqual(parent("B.1. Đối với trẻ em (< 16 tuổi)"), "B. Điều trị bệnh X nặng")
        # B.1.2 cùng cấp với B.1.1 dù OCR gán h5 và h6.
        self.assertEqual(parent("B.1.2. Xuất huyết"), "B.1. Đối với trẻ em (< 16 tuổi)")
        self.assertEqual(self.sections["B.1.2. Xuất huyết"]["doi_tuong"], "tre_em")
        self.assertIsNone(self.sections["A. Điều trị bệnh X"]["doi_tuong"])
        self.assertIn("PHỤ LỤC 2 PHÂN ĐỘ", self.sections)
        self.assertIsNone(self.sections["PHỤ LỤC 2 PHÂN ĐỘ"]["cha"])

    def test_paragraphs_are_cited_and_joined_across_pages(self):
        first = self.paragraphs[f"{self.sections['I. ĐẠI CƯƠNG']['id']}.1"]
        self.assertEqual(first["noi_dung"], "Bệnh được chia làm 3 mức độ (theo Tổ chức Y tế thế giới năm 2009).")
        self.assertEqual((first["trang_pdf"], first["trang_pdf_cuoi"]), (1, 2))
        items = [item for item in self.result["doan"] if item["muc"] == self.sections["A. Điều trị bệnh X"]["id"]]
        self.assertEqual([(item["loai"], item["noi_dung"], item["trang_in"]) for item in items],
                         [("danh_sach", "Không dùng thuốc Y.", 2), ("danh_sach", "Liều ≥ 10 mg/kg.", 2)])
        rest = [item["noi_dung"] for item in self.result["doan"] if item["muc"] == self.sections["B. Điều trị bệnh X nặng"]["id"]]
        self.assertEqual(rest, ["người bệnh phải được nhập viện."])
        table = [item["noi_dung"] for item in self.result["doan"] if item["loai"] == "bang"]
        self.assertEqual(table, ["Phân độ | Nặng", "Gan | AST ≥ 1000"])

    def test_figures_become_text_descriptions(self):
        figure = next(item for item in self.result["doan"] if item["loai"] == "hinh")
        self.assertEqual(figure["muc"], self.sections["B.1.2. Xuất huyết"]["id"])
        self.assertEqual((figure["tieu_de"], figure["noi_dung"], figure["luu_y"], figure["khoi_ocr"]),
                         ("Sơ đồ xử trí xuất huyết", "Truyền hồng cầu lắng 5 ml/kg.", "Số in mờ.", "/page/1/Figure/9"))
        self.assertEqual(self.result["thong_ke"]["so_hinh_da_mo_ta"], 1)


if __name__ == "__main__":
    unittest.main()
