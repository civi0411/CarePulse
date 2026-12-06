"""Bộ kiểm thử dựng từ văn bản gốc QĐ 2760/QĐ-BYT (sốt xuất huyết Dengue), không cần LLM.

1. Đối chiếu bản gốc: câu chép tay từ ảnh trang PDF phải có trong toàn văn sạch ở đúng trang; không trang nào bị mất.
2. Tra cứu: câu hỏi kiểu dược sĩ phải tìm ra đoạn trả lời trong 5 kết quả đầu.
3. Bộ câu hỏi cho agent (qa_eval.json): nguồn mà câu Dengue yêu cầu dẫn phải có trong đồ thị.

Chuyển từ ai_service/tests/test_qd2760.py (repo vinmec-health-insurance-alert). Bỏ kịch bản quy tắc theo người bệnh
(patient.py) và phần chấm câu trả lời bằng LLM (eval_qa.py): hai phần này không chuyển sang CarePulse.
"""
import json
import re
import unicodedata
import unittest
from pathlib import Path

from core.clinical_domains.pharmacy.knowledge_graph import kg, knowledge

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "kg"
TEXT = knowledge.load("HD_SXH_Dengue_QD2760.json")
DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def comparable(text):
    """So nội dung, không so cách OCR đặt khoảng trắng, chỉ số trên/dưới hay chữ hoa."""
    text = unicodedata.normalize("NFC", text).translate(DIGITS).replace("–", "-").replace("×", "x").replace("μ", "µ")
    return re.sub(r"\s+", "", text).casefold()


def on_page(page):
    return [item for item in TEXT["doan"] if item["trang_pdf"] <= page <= item.get("trang_pdf_cuoi", item["trang_pdf"])]


class SourceFidelityTests(unittest.TestCase):
    def test_lines_transcribed_from_the_pdf_are_in_the_clean_text(self):
        for item in load("qd2760_doi_chieu_ban_goc.json")["cau"]:
            with self.subTest(trang_pdf=item["trang_pdf"], cau=item["cau"][:60]):
                wanted = comparable(item["cau"])
                self.assertTrue(any(wanted in comparable(passage["noi_dung"]) for passage in on_page(item["trang_pdf"])))

    def test_every_body_page_keeps_some_text(self):
        # Trang 1-7 là quyết định ban hành, ban biên soạn và mục lục; nội dung chuyên môn bắt đầu từ trang PDF 8.
        self.assertEqual([page for page in range(8, TEXT["thong_ke"]["so_trang_goc"] + 1) if not on_page(page)], [])
        self.assertEqual(TEXT["thong_ke"]["trang_pdf_chua_ocr"], "")

    def test_no_raw_ocr_markup_is_left(self):
        leftovers = [item["id"] for item in TEXT["doan"] if re.search(r"\\[a-z]+|\^|<[a-z/][^>]*>|\b[A-Z][a-z]?_\d", item["noi_dung"])]
        self.assertEqual(leftovers, [])



class LookupTests(unittest.TestCase):
    def test_pharmacist_questions_find_an_answering_passage_in_the_top_five(self):
        passages = {item["id"]: item for item in TEXT["doan"]}
        for case in load("qd2760_tra_cuu.json")["cau_hoi"]:
            with self.subTest(case=case["id"], hoi=case["hoi"]):
                self.assertTrue(set(case["dung"]) <= set(passages))
                self.assertEqual(sorted({passages[item]["trang_pdf"] for item in case["dung"]}), case["trang_pdf"])
                # Câu hỏi về QĐ 2760 nên tìm trong QĐ 2760: cả thư viện thì "hạ natri máu nặng", "mannitol tăng áp lực nội sọ" ra
                # đúng bài của hướng dẫn hồi sức tích cực (QĐ 1493), cũng là câu trả lời đúng nhưng không phải đoạn được ghi.
                found = [node.split(":", 1)[1] for node in kg.search_passages(case["hoi"], 5, documents=["qd2760"])]
                self.assertTrue(set(found) & set(case["dung"]), f"tìm được {found}")

    def test_agent_questions_ask_for_sources_that_exist(self):
        built = kg.graph()
        sources = {data["source"] for _, data in built.nodes(data=True) if data["node_type"] == "Passage"}
        dengue = [case for case in load("qa_eval.json")["questions"] if case["id"].startswith("dengue-")]
        self.assertGreaterEqual(len(dengue), 6)
        for case in dengue:
            for cited in case["cite"]:
                self.assertTrue(any(cited in source for source in sources), f"{case['id']}: không có nguồn “{cited}”")


if __name__ == "__main__":
    unittest.main()
