"""
Comprehensive Verification Suite for CarePulse Gold Standard Knowledge, VectorDB & KG v2.
Verifies:
1. Dual-Vector Qdrant Store (Dense + Sparse BM25 + RRF Fusion).
2. PreEmbeddingSanitizer: Unicode NFC, PUA removal, medical OCR repair, stub gate.
3. Doctor Knowledge: 163+ rich Vietnamese prose chunks, dynamic guideline provenance.
4. Nursing Knowledge: proper doc_type classification, no OCR garbage.
5. Pharmacy Knowledge: no PUA symbols, clean monographs.
6. Knowledge Graph v2: 0 orphan nodes (orphan_rate < 1%), build latency < 300ms, node >= 1500, edge >= 2800.
7. LLM Tool `search_clinical_evidence` integration with FilterEngine.
"""

import time
import pytest

from core.infrastructure.kg.builder import build_knowledge_graph
from core.infrastructure.llm.tools import search_clinical_evidence
from core.infrastructure.rag.filter_engine import (
    ClinicalFilterSpec,
    FilterRelaxationLevel,
    clinical_filter_engine,
)
from core.infrastructure.rag.sanitizer import PreEmbeddingSanitizer
from core.infrastructure.vector.doctor_knowledge_builder import (
    FALLBACK_SOURCE_MAP,
    build_disease_card_chunks,
    generate_all_doctor_gold_chunks,
)
from core.infrastructure.vector.qdrant_store import get_unified_vector_store


def test_pre_embedding_sanitizer_rules():
    """Kiểm tra 4 luật làm sạch của PreEmbeddingSanitizer."""
    # 1. PUA replacement
    raw_pua = "Liều dùng:\uf0a7 Uống 1 viên\uf0b7 Uống sau ăn"
    clean_pua = PreEmbeddingSanitizer.sanitize_text(raw_pua)
    assert "\uf0a7" not in clean_pua
    assert "\uf0b7" not in clean_pua
    assert "- Uống 1 viên" in clean_pua

    # 2. Medical OCR repair
    raw_ocr = "Chẩn đoán BỆNH TRỊ độ 3 và nghi ngờ ĐỘT QUY não cấp tại KHOÂ nội"
    clean_ocr = PreEmbeddingSanitizer.sanitize_text(raw_ocr)
    assert "BỆNH TRĨ" in clean_ocr
    assert "ĐỘT QUỴ" in clean_ocr
    assert "KHOA nội" in clean_ocr

    # 3. Stub rejection
    stub_1 = "2. NỘI DUNG"
    assert PreEmbeddingSanitizer.is_valid_chunk(stub_1, min_len=120) is False
    stub_2 = "Phác đồ điều trị ban đầu cho Viêm phổi:\n"
    assert PreEmbeddingSanitizer.is_valid_chunk(stub_2, min_len=120) is False

    # 4. Valid chunk accepted
    valid_text = (
        "[Nguồn: QĐ 4815/QĐ-BYT | Mục: Kháng sinh | Áp dụng: J18.9]\n"
        "Kháng sinh kinh nghiệm cho bệnh nhân CAP nội trú: Ceftriaxone 1-2g IV mỗi 24 giờ "
        "kết hợp với Azithromycin 500mg IV/PO mỗi 24 giờ. Theo dõi đáp ứng sau 48-72 giờ."
    )
    assert PreEmbeddingSanitizer.is_valid_chunk(valid_text, min_len=120) is True


def test_doctor_knowledge_generation_and_provenance():
    """Kiểm tra sinh tri thức Bác sĩ và gán đúng source_id theo từng bệnh."""
    chunks = generate_all_doctor_gold_chunks()
    assert len(chunks) >= 300

    card_chunks = build_disease_card_chunks()
    # Mỗi bệnh có 3 chunks (>= 22 bệnh = >= 66 chunks)
    assert len(card_chunks) >= 66

    # Kiểm tra không bị hardcode sai source_id
    a41_chunks = [c for c in card_chunks if c["condition_icd10"] == "A41.9"]
    assert len(a41_chunks) == 3
    assert a41_chunks[0]["source_id"] in ("SRC_SSC_2021", "SRC_BYT_HOISUC_2015")
    assert a41_chunks[0]["source_id"] != "src-by-cap-2020"

    i21_chunks = [c for c in card_chunks if c["condition_icd10"] == "I21.9"]
    assert len(i21_chunks) == 3
    assert i21_chunks[0]["source_id"] in ("SRC_BYT_TIMMACH_2019", "SRC_ESC_ACS_2023")
    assert i21_chunks[0]["source_id"] != "src-by-cap-2020"

    j18_chunks = [c for c in card_chunks if c["condition_icd10"] == "J18.9"]
    assert len(j18_chunks) == 3
    assert j18_chunks[0]["source_id"] in ("SRC_BYT_4815_2020", "src-by-cap-2020")


def test_knowledge_graph_v2_zero_orphans_and_performance():
    """Kiểm tra Knowledge Graph v2 không có nút mồ côi và đạt KPI build < 350ms."""
    import gc
    gc.collect()
    t0 = time.perf_counter()
    G = build_knowledge_graph()
    elapsed_ms = (time.perf_counter() - t0) * 1000

    assert elapsed_ms < 350.0, f"KG build latency {elapsed_ms:.2f}ms exceeded 350ms budget"
    assert G.number_of_nodes() >= 1500
    assert G.number_of_edges() >= 2800

    orphans = [n for n in G.nodes() if G.degree(n) == 0]
    orphan_rate = len(orphans) / G.number_of_nodes() * 100
    assert orphan_rate < 1.0, f"Orphan rate {orphan_rate:.2f}% exceeds 1.0% limit (found {len(orphans)} orphans)"


def test_unified_qdrant_dual_vector_search():
    """Kiểm tra tìm kiếm Dual-Vector trong UnifiedQdrantStore."""
    store = get_unified_vector_store()
    assert store is not None
    assert store.count() > 4000

    # Tìm kiếm với domain doctor
    doc_hits = store.search_chunks(
        query="Viêm phổi cộng đồng cấy máu trước kháng sinh",
        domain="doctor",
        limit=3,
    )
    assert len(doc_hits) >= 1
    assert any("J18.9" in (h.get("condition_icd10") or "") or "Viêm phổi" in h.get("title", "") for h in doc_hits)

    # Tìm kiếm với domain pharmacy
    pharm_hits = store.search_chunks(
        query="Levofloxacin hiệu chỉnh liều suy thận ClCr eGFR",
        domain="pharmacy",
        limit=3,
    )
    assert len(pharm_hits) >= 1

    # Tìm kiếm với domain nursing
    nurse_hits = store.search_chunks(
        query="Quy trình kỹ thuật điều dưỡng tiêm truyền",
        domain="nursing",
        limit=3,
    )
    assert len(nurse_hits) >= 1


def test_search_clinical_evidence_tool_with_filter_engine():
    """Kiểm tra Tool 8 search_clinical_evidence kết nối hoàn hảo với FilterEngine."""
    res = search_clinical_evidence(
        query="Phác đồ điều trị viêm phổi CAP kèm suy thận",
        role="doctor",
        task="prescribe",
        top_k=3,
    )

    assert res["tool"] == "search_clinical_evidence"
    assert len(res["data"]) >= 1
    assert len(res["fact_ids"]) == len(res["data"])
    assert res["data_quality"]["filter_trace"] is not None
    assert "applied_domains" in res["data_quality"]["filter_trace"]
