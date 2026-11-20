"""Kiểm thử bảng tra tương tác chống chỉ định QĐ 5948. Tệp Word nhỏ tự dựng, không cần dữ liệu thật."""
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from core.clinical_domains.pharmacy.chat import assistant
from core.clinical_domains.pharmacy.rag import contraindicated as ci
from core.clinical_domains.pharmacy.rag import engine
from core.clinical_domains.pharmacy.rag.embedder import FakeEmbedder

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _docx(path: Path, tables: list[list[list[str]]]) -> Path:
    """Tệp .docx tối thiểu: mỗi ô một hoặc nhiều đoạn (tách bằng \\n)."""
    def cell(text: str) -> str:
        paras = "".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{escape(x)}</w:t></w:r></w:p>"
                        for x in text.split("\n"))
        return f"<w:tc>{paras}</w:tc>"
    body = "".join("<w:tbl>" + "".join("<w:tr>" + "".join(cell(c) for c in row) + "</w:tr>" for row in t)
                   + "</w:tbl>" for t in tables)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{W_NS}"><w:body>{body}</w:body></w:document>')
    return path


HEADER = ["STT", "Hoạt chất 1", "Hoạt chất 2", "Cơ chế", "Hậu quả", "Xử trí"]
ROWS = [
    ["1", "Acid tranexamic", "Medroxypro gesteron", "Tăng nguy cơ huyết khối", "Huyết khối",
     "1. Chống chỉ định khi điều trị rong kinh.\n2. Thận trọng với chỉ định khác."],
    ["2", "Calci gluconat", "Ceftriaxon", "Tạo tủa calci-ceftriaxon", "Tủa ở phổi, thận", "Chống chỉ định ở trẻ sơ sinh"],
    ["3", "Amiodaron", "Saquinavir +/- ritonavir", "Kéo dài QT", "Xoắn đỉnh", "Chống chỉ định phối hợp"],
    ["4", "Ciclosporin", "Simvastatin", "Ức chế CYP3A4", "Tiêu cơ vân", "Chống chỉ định phối hợp"],
]
OTHER = [["Thuốc tránh thai: medroxyprogesteron, levonorgestrel"]]   # chỗ khác có tên nguyên vẹn
ALIASES = [["Tên hoạt chất sử dụng trong danh mục", "Tên khác của hoạt chất"], ["Ciclosporin", "Cyclosporin"]]


def _table(tmp_path) -> dict:
    return ci.build(_docx(tmp_path / "qd.docx", [ALIASES, [HEADER, *ROWS], OTHER]),
                    extra_names=["Acid tranexamic", "Ceftriaxon"])


def test_repair_joins_split_drug_names_only():
    vocab, strong = {"medroxyprogesteron", "sacubitril", "valsartan", "suythan"}, {"sacubitril", "valsartan"}
    assert ci.repair("Medroxypro gesteron", vocab, strong) == "Medroxyprogesteron"
    assert ci.repair("Sacubitril/val sartan (sacubitril)", vocab, strong) == "Sacubitril/valsartan (sacubitril)"
    assert ci.repair("Piperaquin/ dihydroartemisinin", vocab, strong) == "Piperaquin/dihydroartemisinin"
    assert ci.repair("tăng nguy cơ suy thận", vocab, strong) == "tăng nguy cơ suy thận"   # chữ có dấu: không ghép


def test_base_name_drops_conditions_and_optional_parts():
    assert ci.base_name("Kali clorid (dạng uống giải phóng kéo dài)") == "kali clorid"
    assert ci.base_name("Saquinavir +/- ritonavir") == "saquinavir"
    assert ci.base_name("Lopinavir + ritonavir") == ci.base_name("Lopinavir/ritonavir") == "lopinavir/ritonavir"


def test_build_reads_pairs_keeps_numbered_management(tmp_path):
    t = _table(tmp_path)
    assert t["count"] == 4 and t["missing_stt"][:2] == [5, 6]
    assert t["pairs"][0]["b"] == "Medroxyprogesteron"
    assert t["pairs"][0]["management"].split("\n")[1].startswith("2.")
    assert t["aliases"] == {"ciclosporin": ["cyclosporin"]}


def test_lookup_matches_by_text_brand_and_alias(tmp_path):
    t = _table(tmp_path)
    # tên viết thẳng, có dấu và không dấu
    assert [p["stt"] for p in ci.lookup([], "Ceftriaxon 2g TM; calci gluconat 10% 10ml", t)["pairs"]] == [2]
    # nhận qua khoá drugs.py (khoá có được cả từ biệt dược, vd. Cordarone), "+/-" vẫn khớp saquinavir
    assert [p["stt"] for p in ci.lookup(["amiodarone"], "Saquinavir 500 mg", t)["pairs"]] == [3]
    # tên khác trong bảng tên khác của quyết định
    assert [p["stt"] for p in ci.lookup([], "cyclosporin + simvastatin", t)["pairs"]] == [4]
    assert ci.lookup(["ceftriaxone"], "Ceftriaxon 1g", t) is None   # một thuốc thì không có cặp


def test_assistant_reports_contraindication(tmp_path, monkeypatch):
    import json

    from qdrant_client import QdrantClient

    from core.clinical_domains.pharmacy.rag import store
    from core.clinical_domains.pharmacy.rag.ingest import chunking
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")   # không có khoá: chỉ trả tra bảng và đoạn nguồn
    for name in ("LLM_MODEL", "LLM_API_KEY", "ANTHROPIC_API_KEY", "NVIDIA_API_KEY", "NIM_API_KEY", "NVIDIA_NIM_API_KEY",
                 "NGC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    client, emb = QdrantClient(":memory:"), FakeEmbedder()
    label = json.loads((Path(__file__).parent / "fixtures" / "openfda_testdrug.json").read_text(encoding="utf-8"))
    store.upsert_chunks(client, emb, list(chunking.chunks_from_label(label)), name="t")
    engine.set_engine(engine.Engine(emb, None, client, "t", None, contra_table=_table(tmp_path)))
    try:
        out = assistant.ask("Có dùng chung được không?", "Ceftriaxon 2g TM\nCalci gluconat 10% 10ml TM")
    finally:
        engine.set_engine(None)
    assert out["contraindications"]["pairs"][0]["stt"] == 2
    assert out["contraindications"]["source_id"] == "S-BYT-5948-2021"
