"""End-to-End Verification Suite for Unified AI Reasoning + Knowledge Graph + Dual-Vector Qdrant DB."""
from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.chat_orchestrator import unified_chat_orchestrator
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.ports import Principal
from core.infrastructure.kg.service import kg_service
from core.infrastructure.vector.qdrant_store import get_unified_vector_store


def test_kg_drug_normalization_parent_contraindication_and_chapter_bounds():
    """KG phải chuẩn hóa biệt dược/hàm lượng sang ATC gốc, giữ đủ hai ngưỡng Metformin và phân chương D55.0 đúng."""
    # 1. Metformin giữ đủ cả ngưỡng < 30 (chống chỉ định) lẫn < 45 (giảm liều)
    met_edges = [
        d for _, tgt, d in kg_service.graph.out_edges("metformin", data=True)
        if d.get("relation") == "DOSE_ADJUSTED_FOR"
    ]
    thresholds = {float(e["threshold"]) for e in met_edges}
    assert 30.0 in thresholds and 45.0 in thresholds

    # 2. Subgraph I50.9 với liều đi kèm ("Warfarin 3mg", "Ibuprofen 400mg") không bị đói nút và bắt được CONTRAINDICATED_IN trên I50
    facts = kg_service.get_anomaly_pruned_facts(
        condition_icds=["I50.9"],
        symptoms=["khó thở", "phù hai chân"],
        active_meds=["Warfarin 3mg"],
        proposed_drug="Ibuprofen 400mg",
    )
    rels = {(f["relation"], f["source"], f["target"]) for f in facts}
    assert ("CONTRAINDICATED_IN", "I50", "ibuprofen") in rels
    assert any(r[0] == "INTERACTS_WITH" and {"ibuprofen", "warfarin"} == {r[1], r[2]} for r in rels)

    # 3. D55.0 (Thiếu men G6PD / Huyết học) thuộc Chương III (D50-D89), không rơi nhầm sang Chương II (Ung bướu C00-D48)
    ch = kg_service.get_tier_c_chapter_fallback("D55.0")
    assert ch["chapter"] == "III"


def test_qdrant_dual_vector_sync_litm_order_and_ocr_draft_isolation():
    """Qdrant phải đồng bộ đủ thẻ bệnh mới (M51.1/M54.5), giữ thứ tự giảm dần Top-K và tách nháp OCR chưa kiểm chứng."""
    store = get_unified_vector_store()
    assert store.retrieval_mode == "REAL_HYBRID"
    assert store.count() >= 5500
    assert store.count("doctor") >= 480

    # 1. Tìm đúng thẻ bệnh M51.1 mới và điểm sắp xếp giảm dần (không bị LITM làm rơi Rank 2)
    hits = store.search_chunks("thoát vị đĩa đệm cột sống thắt lưng M51.1 gabapentin", domain="doctor", limit=4)
    assert len(hits) >= 3
    scores = [h["effective_score"] for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert any("M51.1" in str(h.get("chunk_id", "")) for h in hits)

    # 2. Bảo toàn doc_type lactmed & lọc status='current' trên miền nursing không lọt nháp OCR chưa kiểm chứng
    lact_hits = store.search_chunks("warfarin breastfeeding lactation", domain="pharmacy", doc_types=["lactmed"], limit=3)
    assert len(lact_hits) >= 1
    assert all(h.get("doc_type") == "lactmed" for h in lact_hits)

    nurse_curr = store.search_chunks("chăm sóc người bệnh suy tim khó thở", domain="nursing", filters={"status": "current"}, limit=5)
    assert len(nurse_curr) >= 1
    assert all(not h.get("is_ocr_draft", False) for h in nurse_curr)


def test_chat_orchestrator_resolves_ward_case_id_and_inline_narrative_labs():
    """Chat `/api/v1/chat` khi truyền `case_id='ca-01'` phải nạp đúng hồ sơ bệnh án thực tế cho cả Bác sĩ và Dược sĩ."""
    # 1. Bác sĩ hỏi chẩn đoán trên ca-01 (chỉ truyền case_id, không truyền encounter_id)
    code_doc, payload_doc = unified_chat_orchestrator.handle_clinical_turn(
        message="Đánh giá chẩn đoán và phân tầng nguy cơ ca này",
        role="doctor",
        case_id="ca-01",
    )
    assert code_doc == 200
    assert payload_doc["status"] in ("ok", "warning", "success")
    assert "regimen_options" in payload_doc["data"] or "evidence_bundle" in payload_doc["data"]

    # 2. Dược sĩ kiểm tra Levofloxacin trên ca-01 (đang dùng Warfarin -> phải bắt được tương tác/cảnh báo)
    code_ph, payload_ph = unified_chat_orchestrator.handle_clinical_turn(
        message="Bệnh nhân ca này dùng thêm Levofloxacin 500mg có an toàn không?",
        role="pharmacist",
        case_id="ca-01",
    )
    assert code_ph == 200
    assert len(payload_ph.get("hard_blocks", [])) > 0 or len(payload_ph.get("warnings", [])) > 0

    # 3. Truy vấn tự do có sinh hiệu & xét nghiệm nội dòng được bóc tách tự động qua NarrativeClinicalIntakeEngine
    code_free, payload_free = unified_chat_orchestrator.handle_clinical_turn(
        message="Bệnh nhân nữ 32 tuổi sốt 39.2 độ, ho đờm, HA 85/50 mmHg, nhịp thở 32 l/p, eGFR 28 ml/phút, dị ứng penicillin",
        role="doctor",
    )
    assert code_free == 200
    assert payload_free["status"] == "warning"
    assert len(payload_free["warnings"]) >= 1

    # 4. Nurse chat với task bất kỳ không gây lỗi HTTP 500 ValidationError
    client = TestClient(app)
    res = client.post(
        "/api/v1/chat",
        json={"message": "5 thời điểm vệ sinh tay là gì?", "role": "nurse", "task": "lookup"},
    )
    assert res.status_code == 200


def test_ward_cls_diff_discontinue_removes_line_instead_of_adding():
    """Khi CLS Turn Engine phát lệnh DISCONTINUE thuốc đang dùng, WardService phải gỡ dòng thuốc chứ không thêm dòng mới."""
    ws = WardService()
    who = Principal(user_id="bs_test", role="doctor_order")
    sheet_before = ws.sheet("ca-01")
    target_line = next(ln for ln in sheet_before["lines"] if not ln.get("removed") and ln.get("drug"))
    drug_name = target_line["drug"]
    active_before = [ln for ln in sheet_before["lines"] if not ln.get("removed")]

    fake_cls_res = SimpleNamespace(
        status="STOPPED_BY_SAFETY",
        processed_at="2026-12-06T15:00:00+07:00",
        order_diffs=[SimpleNamespace(action="DISCONTINUE", drug_name=drug_name, reason="Kháng thuốc trên kháng sinh đồ")],
        nursing_mar_diffs=[],
        pharmacy_tickets=[],
    )
    ws._apply_cls_diffs("ca-01", "Kháng sinh đồ đờm", "TIER_A", "AST-01", fake_cls_res, who)
    sheet_after = ws.sheet("ca-01")
    active_after = [ln for ln in sheet_after["lines"] if not ln.get("removed")]
    assert len(active_after) == len(active_before) - 1
