"""Kiểm thử kho tri thức và chatbox bằng dữ liệu giả, embedding giả. Không cần mạng, không cần model.

Chuyển từ rag_test/tests/test_pipeline.py.

Văn bản trong fixtures là chữ giữ chỗ, không phải nội dung nhãn thuốc thật.
"""
import json
from pathlib import Path

import pytest
from qdrant_client import QdrantClient

from core.clinical_domains.pharmacy.chat import answer
from core.clinical_domains.pharmacy.common import env
from core.infrastructure.governance.pii_redactor import pii_redactor
redact = pii_redactor.redact_clinical_text
from core.clinical_domains.pharmacy.rag import config, drugs, fda_tables, interactions, renal, store
from core.clinical_domains.pharmacy.rag.store import FakeEmbedder
from scripts.pharmacy_ingest.ingest_embedder import BgeM3Embedder
from scripts.pharmacy_ingest import chunk_docs, chunking
from scripts.pharmacy_ingest.fetch_openfda import pick_label
from core.clinical_domains.pharmacy.rag.retrieve import aspects, detect_drugs, retrieve

FIXTURE = Path(__file__).parent / "fixtures" / "openfda_testdrug.json"
NAME = "test_collection"


def make_chunks():
    return list(chunking.chunks_from_label(json.loads(FIXTURE.read_text(encoding="utf-8"))))


def make_store():
    client, emb = QdrantClient(":memory:"), FakeEmbedder()
    chunks = make_chunks()
    store.upsert_chunks(client, emb, chunks, name=NAME)
    return client, emb, chunks


def test_chunks_split_by_subsection_and_carry_source_metadata():
    chunks = make_chunks()
    titles = [c["section_title"] for c in chunks]
    assert any("2.1 Adult Dosage" in t for t in titles)
    assert any("2.2 Renal Impairment" in t for t in titles)
    for c in chunks:
        assert c["url"].startswith("https://") and c["source_id"] == "S-FDA-CEFTRIAXONE"
        assert c["published_date"] == "2025-01-02" and c["retrieved_at"]
        assert "http" not in c["embed_text"]          # link không nằm trong văn bản embed
        assert c["embed_text"].startswith("ceftriaxone |")


def test_subsection_title_stops_before_first_sentence():
    f = chunking.subsection_title
    assert f("8.6 Renal Impairment Ceftriaxone is excreted") == "8.6 Renal Impairment"
    assert f("2.1 Dosage in Adults The usual dose") == "2.1 Dosage in Adults"
    assert f("No heading here") == ""


def test_chunk_ids_are_stable_and_unique():
    a, b = make_chunks(), make_chunks()
    assert [c["chunk_id"] for c in a] == [c["chunk_id"] for c in b]
    assert len({c["chunk_id"] for c in a}) == len(a)


def test_long_text_is_split_with_overlap():
    text = " ".join(f"Sentence number {i} has several words in it." for i in range(120))
    parts = chunking.split_by_size(text, 100, 20)
    assert len(parts) > 5 and all(len(p.split()) <= 110 for p in parts)
    last_sentence = parts[0].rstrip(".").split(". ")[-1]
    assert last_sentence in parts[1]          # phần chồng lấn


def test_upsert_is_idempotent():
    client, emb, chunks = make_store()
    store.upsert_chunks(client, emb, chunks, name=NAME)
    assert client.count(NAME).count == len(chunks)


def test_hybrid_search_returns_payload_with_link():
    client, emb, _ = make_store()
    hits = retrieve(client, emb, "ceftriaxone calcium containing solutions", name=NAME)
    assert hits and hits[0]["section_type"] == "interaction"
    assert hits[0]["url"] and hits[0]["doc_title"]


def test_drug_filter_excludes_other_drugs():
    client, emb, _ = make_store()
    assert retrieve(client, emb, "warfarin calcium", name=NAME) == []


def test_delete_source_removes_all_chunks():
    client, _, _ = make_store()
    store.delete_source(client, "S-FDA-CEFTRIAXONE", name=NAME)
    assert client.count(NAME).count == 0


def test_detect_drugs_maps_vietnamese_names():
    assert detect_drugs("Paracetamol và Rocephin dùng chung?") == ["acetaminophen", "ceftriaxone"]


def test_verify_citations_flags_unknown_source():
    assert answer.verify_citations("Ý một [1]. Ý hai [2][5].", 3) == ([1, 2], [5])


def test_no_hits_means_not_found_without_calling_llm():
    assert answer.generate("câu hỏi", [])["answer"] == answer.NOT_FOUND


def test_redact_removes_identifiers():
    out = redact("BN 67 tuổi, visit V2611-0042, PID 10023187 dùng warfarin").text
    assert "67" not in out and "V2611-0042" not in out and "10023187" not in out
    assert "warfarin" in out


def test_pick_label_prefers_single_ingredient_with_dosing():
    combo = {"set_id": "a", "openfda": {"substance_name": ["X", "Y"]}, "dosage_and_administration": ["t"]}
    single = {"set_id": "b", "openfda": {"substance_name": ["X"]}, "dosage_and_administration": ["t"]}
    nodose = {"set_id": "c", "openfda": {"substance_name": ["X"]}}
    assert pick_label([combo, nodose, single])["set_id"] == "b"


# ---------- Bảng thuốc, nguồn mới, bảng tra tương tác ----------


def test_detect_vietnamese_spellings_and_brands():
    assert drugs.detect("Ceftriaxon 1g TMC, Efferalgan 500mg") == ["ceftriaxone", "acetaminophen"]
    assert drugs.detect("kali clorid 600mg; Salbutamol khí dung") == ["potassium-chloride", "albuterol"]


def test_detect_combines_parts_into_combination_drug():
    assert drugs.detect("Amoxicilin + acid clavulanic 1g x 2") == ["amoxicillin-clavulanate"]
    assert drugs.detect("piperacilin/tazobactam 4,5g") == ["piperacillin-tazobactam"]
    assert drugs.detect("Tazocin 4,5g và warfarin") == ["piperacillin-tazobactam", "warfarin"]
    assert drugs.detect("ampicilin 1g") == []   # thành phần lẻ không có trong kho


def test_sentences_split_on_vietnamese_capitals_but_not_species_names():
    text = "Dùng ceftriaxon mỗi 24 giờ. Điều chỉnh khi suy thận. S. pneumoniae thường gặp."
    parts = chunking.sentences(text, 100)
    assert parts[1].startswith("Điều chỉnh")
    assert any("S. pneumoniae" in p for p in parts)


def test_overlong_sentence_is_cut_and_overlap_stays_small():
    text = " ".join(f"o{i}" for i in range(1000))   # bảng PDF: không có dấu câu
    parts = chunking.split_by_size(text, 300, 40)
    assert all(len(p.split()) <= 300 for p in parts)
    assert parts[0].split()[-1] in parts[1].split()


def test_pdf_sections_skip_cover_toc_stamp_and_references():
    pages = [
        "QUYẾT ĐỊNH\nĐiều 1. Ban hành tài liệu.",
        "MỤC LỤC\nCHƯƠNG 1. TỔNG QUAN ……………… 1\nabc_Nguyen Van A_15/07/2026 14:20:17",
        "CHƯƠNG 1. TỔNG QUAN VIÊM PHỔI\nMẮC PHẢI CỘNG ĐỒNG\n1.1. Định nghĩa\n"
        "Chữ giữ chỗ để kiểm thử, không phải nội dung thật.\nCâu thứ hai của mục định nghĩa có ceftriaxon.\n12",
        "1.2. Hƣớng dẫn dùng thuốc\nChữ giữ chỗ cho mục hai, đủ dài để không bị bỏ qua.\n"
        "TÀI LIỆU THAM KHẢO\n1. Tài liệu không được nạp.",
    ]
    secs = chunk_docs.sections_from_pages(pages, skip_pages=1)
    assert [s["page"] for s in secs] == [3, 4]
    assert secs[0]["heading"] == "CHƯƠNG 1. TỔNG QUAN VIÊM PHỔI MẮC PHẢI CỘNG ĐỒNG – 1.1. Định nghĩa"
    assert secs[1]["heading"].endswith("1.2. Hướng dẫn dùng thuốc")   # phông cũ ƣ -> ư
    joined = " ".join(s["text"] for s in secs)
    assert "Nguyen Van A" not in joined and "Tài liệu không được nạp" not in joined
    assert "12" not in joined.split()   # số trang


def test_ncbi_sections_drop_references_and_keep_text():
    xml = ("<book-part-wrapper><book-part><book-part-meta><title-group><title>Testdrug</title></title-group>"
           "</book-part-meta><body>"
           "<sec><title>Hepatotoxicity</title><p>Chữ giữ chỗ về gan, không phải nội dung thật <xref>1</xref>."
           " Thêm vài từ.</p></sec>"
           "<sec><title>References</title><p>Không nạp phần này vào kho tri thức.</p></sec>"
           "</body></book-part></book-part-wrapper>")
    secs = chunk_docs.ncbi_sections(xml)
    assert [t for t, _ in secs] == ["Hepatotoxicity"]
    assert "1" not in secs[0][1].split()   # số trích dẫn bị bỏ


def test_ncbi_sections_use_nested_subsections():
    xml = ("<book-part-wrapper><book-part><body>"
           "<sec><title>OVERVIEW</title>"
           "<sec><title>Hepatotoxicity</title><p>Chữ giữ chỗ về gan, không phải nội dung thật, đủ dài.</p></sec>"
           "<sec><title>References</title><p>Không nạp phần tài liệu tham khảo này.</p></sec></sec>"
           "<sec><title>CASE REPORTS</title><sec><title>Case 1</title><p>Không nạp ca lâm sàng này.</p></sec></sec>"
           "</body></book-part></book-part-wrapper>")
    assert [t for t, _ in chunk_docs.ncbi_sections(xml)] == ["Hepatotoxicity"]


def test_ddinter_lookup_checks_each_part_of_combinations(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "x.csv").write_text(
        "DDInterID_A,Drug_A,DDInterID_B,Drug_B,Level\n"
        "DDInter1,Warfarin,DDInter2,Amoxicillin,Moderate\n"
        "DDInter1,Warfarin,DDInter3,Azithromycin,Major\n", encoding="utf-8")
    db = tmp_path / "ddi.sqlite"
    assert interactions.build(db, raw) == 2
    rows = interactions.check(["amoxicillin-clavulanate", "azithromycin", "warfarin"], db)
    assert [(r["part_a"], r["part_b"], r["level"]) for r in rows] == [
        ("Azithromycin", "Warfarin", "Major"), ("Amoxicillin", "Warfarin", "Moderate")]
    assert rows[0]["url"].endswith("/DDInter3/") and rows[0]["license"]


def test_guideline_chunk_found_when_it_mentions_the_drug():
    client, emb, chunks = make_store()
    guide = dict(chunks[0], chunk_id=chunking.make_chunk_id("guide"), drug=None, doc_type="guideline",
                 drugs_mentioned=["warfarin"], text="placeholder guideline text about warfarin monitoring",
                 embed_text="guideline | warfarin monitoring placeholder")
    store.upsert_chunks(client, emb, [guide], name=NAME)
    hits = retrieve(client, emb, "warfarin monitoring", name=NAME)
    assert hits and all(h["doc_type"] == "guideline" for h in hits)


def test_redact_generalizes_age_weight_and_hides_dates():
    out = redact("Nữ 72 tuổi, 58 kg, nhập viện 03/11/2026, giường 12, liều 15 mg/kg").text
    assert "72" not in out and "70-74 tuổi" in out
    assert "58 kg" not in out and "55-60 kg" in out
    assert "03/11/2026" not in out and "giường 12" not in out
    assert "15 mg/kg" in out


def test_verify_with_attached_for_pneumonia_guideline_hits():
    refs = answer.verify_with([{"disease": "community_acquired_pneumonia"}])
    assert refs and refs[0]["source_id"] == "S-IDSA"
    assert answer.verify_with([{"disease": None}]) == []


def test_kidney_value_and_band_are_fixed_rules():
    assert renal.kidney_value("đang dùng warfarin, eGFR 48") == ("egfr", 48.0)
    assert renal.kidney_value("Clcr: 25 ml/ph") == ("clcr", 25.0)
    assert renal.kidney_value("không có chỉ số thận") is None
    assert [renal.band_for(v) for v in (95, 60, 50, 10, 9)] == [None, "clcr_50_90", "clcr_10_50", "clcr_10_50", "clcr_lt10"]


def test_renal_lookup_returns_rows_for_ordered_drugs_only():
    table = {"source_id": "S", "doc_title": "T", "section": "PL1", "url": "u#page=1", "retrieved_at": "d",
             "license": "l", "note": "n", "rows": [
                 {"name": "Ceftriaxon", "route": "Tĩnh mạch", "usual": "x", "clcr_50_90": "", "clcr_10_50": "a",
                  "clcr_lt10": "a", "page": 70, "drug_keys": ["ceftriaxone"]},
                 {"name": "Cefazolin", "route": "Tĩnh mạch", "usual": "y", "clcr_50_90": "b", "clcr_10_50": "c",
                  "clcr_lt10": "d", "page": 70, "drug_keys": []}]}
    res = renal.lookup(["ceftriaxone", "warfarin"], "Clcr 30", table)
    assert [r["name"] for r in res["rows"]] == ["Ceftriaxon"] and res["band"] == "clcr_10_50"
    assert renal.lookup(["warfarin"], "", table) is None


def test_existing_ids_and_delete_ids_keep_collection_in_sync():
    client, _, chunks = make_store()
    ids = store.existing_ids(client, NAME)
    assert ids == {c["chunk_id"] for c in chunks}
    store.delete_ids(client, [chunks[0]["chunk_id"]], NAME)
    assert store.existing_ids(client, NAME) == ids - {chunks[0]["chunk_id"]}


def test_aspects_turn_vietnamese_intents_into_english_terms():
    a = aspects("Tương tác với warfarin, liều theo eGFR 48 và lưu ý dị ứng?", ["warfarin"])
    assert "drug interactions with warfarin" in a and "renal impairment" in a and "hypersensitivity" in a
    assert aspects("Thang điểm CURB-65 gồm gì?", []) == ""


class _FakeAnthropic:
    """Client giả: ghi lại tham số gửi đi, trả về câu trả lời định sẵn. Không gọi mạng."""
    reply, stop_reason, sent = "", "end_turn", {}

    def __init__(self, *a, **kw):
        outer = self

        class _Msgs:
            def create(self, **params):
                _FakeAnthropic.sent = params
                block = type("B", (), {"type": "text", "text": outer.reply})()
                return type("M", (), {"content": [block], "stop_reason": outer.stop_reason})()

        self.messages = _Msgs()
        self.beta = type("Beta", (), {"messages": _Msgs()})()


def _generate_with(monkeypatch, reply, stop_reason="end_turn"):
    import anthropic
    _FakeAnthropic.reply, _FakeAnthropic.stop_reason = reply, stop_reason
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")   # không phụ thuộc .env của máy chạy test
    monkeypatch.setenv("LLM_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(anthropic, "Anthropic", _FakeAnthropic)
    hits = make_chunks()[:2]
    facts = [{"title": "DDInter 2.0 (tra bảng)", "section": "Azithromycin + Warfarin", "text": "Mức Moderate.",
              "url": "https://ddinter.example/x", "retrieved_at": "2026-11-16", "license": "CC BY-NC-SA 4.0"}]
    return answer.generate("Có tương tác không?", hits, "BN visit V2611-0042, 67 tuổi", facts)


def test_generate_keeps_cited_answer_and_maps_fact_sources(monkeypatch):
    out = _generate_with(monkeypatch, "Ý một [1]. Tương tác mức trung bình [3].")
    assert out["ok"] and [s["n"] for s in out["sources"]] == [1, 3]
    assert out["sources"][1]["title"].startswith("DDInter")
    sent = _FakeAnthropic.sent
    assert sent["fallbacks"] == "default" and sent["betas"] == ["server-side-fallback-2026-07-01"]
    user = sent["messages"][0]["content"]
    assert "V2611-0042" not in user and "67 tuổi" not in user and "[3] DDInter" in user


def test_generate_rejects_unknown_citation_and_refusal(monkeypatch):
    assert _generate_with(monkeypatch, "Ý một [9].")["answer"] == answer.NOT_FOUND
    out = _generate_with(monkeypatch, "", stop_reason="refusal")
    assert out["answer"] == answer.NOT_FOUND and not out["ok"]


def test_generate_retries_once_then_drops_answer_with_foreign_script(monkeypatch):
    """NIM đôi khi chèn chữ Hàn, Hán vào giữa câu: gọi lại một lần, vẫn lỗi thì bỏ cả câu trả lời."""
    from core.infrastructure.llm.client import LLMResult
    replies = iter(["Theo dõi 빈 huyết tan máu [1].", "Theo dõi thiếu máu tan máu [1]."])
    monkeypatch.setattr(answer, "generate_text", lambda system, user: LLMResult(next(replies), "end_turn"))
    out = answer.generate("Cần theo dõi gì?", make_chunks()[:1])
    assert out["ok"] and out["answer"] == "Theo dõi thiếu máu tan máu [1]."
    monkeypatch.setattr(answer, "generate_text", lambda system, user: LLMResult("Đau thắt ngực tăng重 [1].", "end_turn"))
    out = answer.generate("Cần theo dõi gì?", make_chunks()[:1])
    assert not out["ok"] and out["reason"] == "foreign_script" and out["answer"] == answer.NOT_FOUND
    assert not answer._FOREIGN.search("β-lactam, 5 µg/kg, Clcr ≥ 30 mL/phút")   # Hy Lạp, ký hiệu: hợp lệ


def test_unverified_numbers_read_grams_minutes_and_drip_rate():
    """"3 g" khớp nguồn ghi "3 grams"; thời gian truyền LLM tự tính ("33 phút") phải bị bắt."""
    hits = [{"text": "Should not exceed 3 grams per day. Infuse over approximately 30 minutes."}]
    ans = "- Không vượt 3 g/ngày [1]\n- Truyền khoảng 30 phút [1]\n- 30 giọt/phút tức khoảng 33 phút cho 500 mL [1]"
    out = answer.unverified_numbers(ans, hits, [], "NaCl 0,9% 500 mL truyền 30 giọt/phút")
    assert [u["values"] for u in out] == [["33 min"]]


def test_empty_renal_cell_is_reported_as_missing_data():
    from core.clinical_domains.pharmacy.chat import assistant
    row = {"name": "Thuốc X", "route": "Tĩnh mạch", "usual": "1 g mỗi 24h", "clcr_50_90": "",
           "clcr_10_50": "Không cần hiệu chỉnh liều", "clcr_lt10": "Không cần hiệu chỉnh liều", "page": 70}
    dosing = {"source_id": "S-X", "url": "https://example.test/d.pdf", "retrieved_at": "2026-11-18", "license": "x"}
    text = assistant._renal_fact(dosing, row)["text"]
    assert "Clcr >50-90 ml/ph: ô trống (thiếu dữ liệu, dược sĩ đối chiếu trang 70)" in text


def test_renal_table_only_when_kidney_or_dose_is_asked():
    assert renal.wants_renal("eGFR 48") and renal.wants_renal("Liều vancomycin khi suy thận?")
    assert not renal.wants_renal("Ceftriaxon có dùng được khi cho con bú không?")


def test_generate_via_nvidia_nim_strips_think_and_checks_citations(monkeypatch):
    import requests
    sent = {}

    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"finish_reason": "stop", "message": {
                "content": "<think>nháp nội bộ [7]</think>Tương tác mức trung bình [3]."}}]}

    def fake_post(url, headers, json, timeout):
        sent.update(url=url, headers=headers, body=json)
        return _Resp()

    from core.infrastructure.llm import policy
    approved = policy.load_policy().providers["nim"].default_model
    monkeypatch.setenv("LLM_PROVIDER", "nim")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", approved)
    monkeypatch.setattr(requests, "post", fake_post)
    hits = make_chunks()[:2]
    facts = [{"title": "DDInter 2.0 (tra bảng)", "section": "A + B", "text": "Mức Moderate.", "url": "https://x"}]
    out = answer.generate("Có tương tác không?", hits, "visit V2611-0042", facts)
    assert out["ok"] and out["answer"] == "Tương tác mức trung bình [3]."   # thẻ <think> bị bỏ
    assert sent["url"].endswith("/chat/completions") and sent["headers"]["Authorization"] == "Bearer test-key"
    assert sent["body"]["model"] == approved
    assert "V2611-0042" not in sent["body"]["messages"][1]["content"]


def test_root_is_repo_root_so_env_data_and_sources_are_found():
    """Chuyển thư mục module (refactor) không được làm lệch ROOT: .env, data/pharmacist, danh mục nguồn chatbox."""
    assert (env.ROOT / "pyproject.toml").exists() and config.ROOT == env.ROOT
    assert config.SOURCES.exists() and config.GOLDEN_SET.exists()


def test_env_values_lose_surrounding_quotes():
    assert env.unquote("  'khoa-gia-abc'  ") == "khoa-gia-abc" and env.unquote('"x"') == "x"
    assert env.unquote("plain") == "plain" and env.unquote("'") == "'"


def test_non_bge_m3_embedding_model_is_rejected_with_clear_message():
    with pytest.raises(RuntimeError, match="EMBEDDING_MODEL"):
        BgeM3Embedder("nvidia/nemotron-3.5-embed-8b")


def test_env_names_ignore_bom_export_and_empty_duplicates(monkeypatch):
    monkeypatch.setenv("﻿RAGTEST_KEY", "'abc'")
    assert env.get("RAGTEST_KEY") == "abc"
    monkeypatch.setenv("RAGTEST_EMPTY", "")
    assert env.get("RAGTEST_EMPTY", "dflt") == "dflt"
    assert env.clean_name("export NVIDIA_API_KEY") == "NVIDIA_API_KEY"


_SPL_TABLE = """<table><caption>Table 9 Placeholder dose table</caption>
<tfoot><tr><td colspan="3">Footnote text, not a row.</td></tr></tfoot><tbody>
<tr><td><content styleCode="bold">Regimen</content></td><td><content styleCode="bold">CrCl 20 to 49</content></td>
<td><content styleCode="bold">CrCl 10 to 19</content></td></tr>
<tr><td colspan="3">Group A</td></tr>
<tr><td rowspan="2">Dose X</td><td>X every 24 hours</td><td>X every 48 hours</td></tr>
<tr><td>Y every 24 hours</td><td>Y every 48 hours</td></tr></tbody></table>"""


def test_fda_table_rows_keep_column_headers_and_spans():
    t = fda_tables.parse_table(_SPL_TABLE)
    assert t["title"] == "Table 9 Placeholder dose table"
    assert t["lines"] == [
        "[Group A] Regimen: Dose X; CrCl 20 to 49: X every 24 hours; CrCl 10 to 19: X every 48 hours",
        "[Group A] Regimen: Dose X; CrCl 20 to 49: Y every 24 hours; CrCl 10 to 19: Y every 48 hours"]
    assert t["notes"] == ["Footnote text, not a row."]


def test_fda_table_flat_text_is_removed_from_section():
    flat = ("Intro sentence before the table. Table 9 Placeholder dose table Regimen CrCl 20 to 49 CrCl 10 to 19 "
            "Group A Dose X X every 24 hours X every 48 hours Y every 24 hours Y every 48 hours After the table.")
    text, removed = fda_tables.strip_table_text(flat, _SPL_TABLE)
    assert removed and text == "Intro sentence before the table. After the table."


def test_unverified_numbers_flags_values_missing_from_cited_source():
    hits = [{"text": "500 mg initial dose, then 250 mg every 24 hours"}, {"text": "Max 4 g per day"}]
    ans = ("- Levofloxacin: liều đầu 500 mg, sau đó 250 mg mỗi 48 giờ [1].\n"
           "- Paracetamol tối đa 2 g/ngày [2].\n"
           "- Tối đa 4000 mg mỗi ngày [2].\n"
           "- Y lệnh ghi 1g x 2 lần [1].")
    out = answer.unverified_numbers(ans, hits, [], context="Augmentin 1g x 2 lần/ngày")
    assert [o["values"] for o in out] == [["48 h"], ["2000 mg"]]   # 4000 mg = 4 g; 1 g có trong y lệnh


def test_unverified_numbers_uses_whole_line_citation_and_fact_sources():
    facts = [{"text": "Clcr 10-50 ml/ph: 875 mg mỗi 12h."}]
    ans = "- Augmentin 875 mg mỗi 12 giờ. Không cần chỉnh [1]"
    assert answer.unverified_numbers(ans, [], facts) == []
