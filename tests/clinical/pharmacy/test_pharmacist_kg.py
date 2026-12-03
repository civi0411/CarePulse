"""Đồ thị tri thức dược sĩ: số nút, cạnh khớp số liệu ghi trong văn bản; nguồn của cạnh; chuyên luận Dược thư.

Chuyển từ ai_service/tests/test_kg.py (repo vinmec-health-insurance-alert). Bỏ phần khởi động FastAPI của ai_service và
test của export_dtqg.py (không chuyển sang CarePulse)."""
import unittest
from unittest.mock import patch

from core.clinical_domains.pharmacy.knowledge_graph import kg


def edges(source, relation):
    return [data for _, _, data in kg.graph().out_edges(source, data=True) if data["relation"] == relation]


class KnowledgeGraphTests(unittest.TestCase):
    def test_graph_matches_the_counts_written_in_each_document(self):
        stats = kg.stats()
        self.assertEqual(stats["nodeTypes"]["Product"], 396)
        self.assertEqual(stats["nodeTypes"]["LongTermCondition"], 252)
        self.assertEqual({name: stats["relations"][name] for name in ("BHYT_COVERED", "CONTRAINDICATED_WITH", "CONTAINS")},
                         {"BHYT_COVERED": 1133, "CONTRAINDICATED_WITH": 633 + 67 + 11, "CONTAINS": 396})

    def test_spellings_from_different_documents_meet_in_one_node(self):
        # TT20 ghi "N-acetylcystein" cho dạng uống và "Acetylcystein" cho dạng tiêm: cùng một nút hoạt chất.
        routes = [data["route"] for data in edges("drug:acetylcystein", "BHYT_COVERED")]
        self.assertEqual(sorted(routes), ["Tiêm", "Uống"])
        self.assertEqual(kg.nodes_for(kg.knowledge.identity(["Acetylcysteine"])), {"drug:acetylcystein"})

    def test_fact_edges_carry_their_source(self):
        ibuprofen = kg.nodes_for(kg.knowledge.identity(["Ibuprofen"]))
        ketorolac = kg.nodes_for(kg.knowledge.identity(["Ketorolac"]))
        sources = [data["source"] for a in ibuprofen for b in ketorolac for data in (kg.graph().get_edge_data(a, b) or {}).values()]
        self.assertIn("QĐ 5948/QĐ-BYT, Bảng 3.1, STT 425, trang 106", sources)
        self.assertEqual(edges("pl7:1.1", "LONG_TERM_ELIGIBLE")[0]["source"], "TT 26/2025/TT-BYT, Phụ lục VII, mục 1.1, trang 18")
        self.assertEqual([target for _, target, data in kg.graph().out_edges("pl7:1.1", data=True) if data["relation"] == "COVERS_ICD"], ["icd:B18.1"])

    def test_combination_products_point_to_each_component(self):
        panangin = next(node for node, data in kg.graph().nodes(data=True) if data.get("name", "").startswith("Panangin"))
        combo = next(target for _, target in kg.graph().out_edges(panangin))
        self.assertEqual(kg.graph().nodes[combo]["node_type"], "Combination")
        self.assertEqual(len(kg.graph().graph["combos"][combo]), 2)
        self.assertTrue(edges(combo, "BHYT_COVERED"))

    def test_missing_data_stops_the_build_instead_of_returning_a_partial_graph(self):
        counts = kg.expected_counts()
        kg.graph.cache_clear()
        try:
            with patch("core.clinical_domains.pharmacy.knowledge_graph.kg.expected_counts", return_value={**counts, "BHYT_COVERED": 1200}):
                with self.assertRaisesRegex(kg.KnowledgeGraphError, "BHYT_COVERED: có 1133, văn bản ghi 1200"):
                    kg.graph()
        finally:
            kg.graph.cache_clear()


class MonographTests(unittest.TestCase):
    def test_only_rows_backed_by_a_monograph_are_loaded(self):
        stats = kg.stats()
        self.assertEqual((stats["relations"]["HAS_MONOGRAPH"], stats["nodeTypes"]["Monograph"]), (294, 181))
        rows = kg.knowledge.load("Danh_muc_thuoc_va_HDSD.json")["danh_muc"]
        unchecked = next(row for row in rows if row["chuyen_luan_DTQG"] is None)
        self.assertFalse([target for _, target in kg.graph().out_edges(f"product:{unchecked['ma_oh']}") if target.startswith("dtqg:")])

    def test_a_monograph_applies_only_to_the_whole_medicine(self):
        titles = lambda *names: [data["title"] for _, data in kg.monographs(kg.nodes_for(kg.knowledge.identity(list(names))))]
        self.assertEqual(titles("Amlodipin"), ["AMLODIPIN"])
        self.assertEqual(titles("Amoxicilin", "Acid clavulanic"), ["AMOXICILIN VÀ KALI CLAVULANAT"])
        # Thuốc nhiều vitamin không có nút phối hợp tương ứng: không mượn chuyên luận vitamin B12.
        self.assertEqual(titles("Vitamin B1", "Vitamin B6", "Vitamin B12", "Vitamin C"), [])


if __name__ == "__main__":
    unittest.main()
