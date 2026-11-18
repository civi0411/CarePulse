"""Kiểm thử tìm câu căn cứ và link tô sáng. Văn bản giữ chỗ, không phải nội dung nhãn thật."""
from core.clinical_domains.pharmacy.chat import evidence


def test_sentences_merge_short_fragments_and_split_table_rows():
    s = evidence.sentences("5.1 Heading. First real sentence has enough words here. Row one a b c d e\nRow two a b c d e")
    assert s[0].startswith("5.1 Heading. First real sentence") and s[-1] == "Row two a b c d e"


def test_find_picks_best_sentence_per_cited_source():
    hits = [{"text": "Placeholder about dosing every day in adults. Cross allergy may occur in up to ten percent of patients."}]
    ans = "- Cross allergy may occur in ten percent [1].\n- Tiêu đề không trích nguồn"
    ev = evidence.find(ans, hits)
    assert list(ev) == [1] and ev[1][0]["sentence"].startswith("Cross allergy")


def test_cite_gives_each_claim_its_own_sentence_and_quotes_table_rows():
    """Dòng nhiều ý cùng trích [1]: mỗi ý một câu căn cứ riêng (trước đây cả dòng chỉ được một câu)."""
    hits = [{"text": "Hypersensitivity may occur in patients allergic to penicillin. Diarrhea caused by difficile toxin "
                     "may occur. Neurological reactions such as seizures were reported.", "url": "https://example.test/x"}]
    facts = [{"text": "Clcr 10-50 ml/ph: Không cần hiệu chỉnh liều.", "url": "https://example.test/d.pdf#page=70"}]
    ans = ("- Thuốc X: hypersensitivity in penicillin allergic patients [1], diarrhea difficile toxin [1], "
           "seizures neurological reactions [1]; Clcr 10-50 không cần hiệu chỉnh [2]")
    cs = evidence.cite(ans, hits, facts)
    assert [c["n"] for c in cs] == [1, 1, 1, 2]
    assert [c["sentence"].split()[0] for c in cs[:3]] == ["Hypersensitivity", "Diarrhea", "Neurological"]
    assert cs[1]["url"].startswith("https://example.test/x#:~:text=")
    assert cs[3]["kind"] == "table" and cs[3]["sentence"].startswith("Clcr 10-50") and not cs[3]["weak"]
    assert len(evidence.find(ans, hits)[1]) == 3   # danh sách nguồn: đủ ba câu, không trùng


def test_claims_split_at_each_citation_group():
    assert evidence.claims("A dài [1][9]; B ngắn [6], **C** [7].") == [("A dài", [1, 9]), ("B ngắn", [6]), ("C", [7])]


def test_text_fragment_url_encodes_and_skips_pdf():
    url = evidence.text_fragment_url("https://example.test/label?setid=x",
                                     "5.1 Hypersensitivity Reactions cross-hypersensitivity may occur in up to 10% of patients, so monitor closely")
    assert "#:~:text=cross%2Dhypersensitivity%20may%20occur%20in%20up," in url and url.endswith("so%20monitor%20closely")
    assert evidence.text_fragment_url("https://example.test/doc.pdf#page=4", "any sentence long enough here") == \
        "https://example.test/doc.pdf#page=4"


def test_attach_adds_evidence_only_to_knowledge_sources():
    hits = [{"text": "Monitor INR closely when starting the antibiotic course in patients."}]
    sources = [{"n": 1, "url": "https://example.test/a"}, {"n": 2, "url": "https://example.test/ddinter"}]
    out = evidence.attach(sources, hits, "- Theo dõi INR closely when starting antibiotic [1][2]")
    assert "evidence" in out[0] and "evidence" not in out[1]


def test_dailymed_links_go_to_full_text_view_and_table_rows_skip_fragment():
    url = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=abc-123"
    full = "https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=abc-123&type=display"
    assert evidence.text_fragment_url(url, "Placeholder sentence that has enough words to highlight").startswith(full + "#:~:text=")
    row = "CrCl 20 to 49: 500 mg every 24 hours; CrCl 10 to 19: 250 mg every 48 hours"
    assert evidence.text_fragment_url(url, row) == full


def test_fragment_avoids_bracketed_references():
    s = "Ceftriaxone is contraindicated in patients with known allergy to the drug class [see Warnings and Precautions (5.1) ]."
    url = evidence.text_fragment_url("https://example.test/x", s)
    frag = url.split("#:~:text=")[1]
    assert frag.startswith("Ceftriaxone%20is%20contraindicated") and frag.endswith("allergy%20to%20the%20drug%20class")
