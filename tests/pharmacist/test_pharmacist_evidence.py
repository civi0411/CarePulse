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
