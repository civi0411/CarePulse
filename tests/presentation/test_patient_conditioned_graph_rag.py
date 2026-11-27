"""Integration tests (NO MOCKS) cho Patient-Conditioned GraphRAG & CompositeHybridRetriever."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient
import yaml

from backend.app.presentation.main import app
from core.domain.ports import CompositeHybridRetriever
from core.infrastructure.kg.service import kg_service
from core.infrastructure.rag import get_composite_hybrid_retriever
from core.infrastructure.vector.qdrant_store import UnifiedQdrantStore, get_unified_vector_store

client = TestClient(app)


def _load_valid_source_ids() -> set[str]:
    src_path = Path(__file__).resolve().parents[2] / "knowledge" / "shared_standards" / "sources.yaml"
    data = yaml.safe_load(src_path.read_text(encoding="utf-8")) or {}
    return {str(s["id"]) for s in data.get("sources", []) if s.get("id")}


def test_anomaly_pruned_subgraph_caps_at_25_and_marks_excluded():
    """KG Anomaly-Pruned Subgraph giới hạn cứng <= 25 cạnh ưu tiên cao và tách cạnh loại trừ."""
    valid_sources = _load_valid_source_ids()
    facts = kg_service.get_anomaly_pruned_facts(
        condition_icds=["I50.9", "J18.9", "N18.3"],
        symptoms=["sốt", "khó thở", "ho"],
        active_meds=["warfarin", "furosemide", "digoxin", "ceftriaxone", "metformin", "amlodipine"],
        proposed_drug="levofloxacin",
        allergies=["penicillin"],
        max_edges=25,
    )
    assert 0 < len(facts) <= 25
    assert any(f["is_excluded"] for f in facts), "Phải bắt được cạnh chống chỉ định/loại trừ trên đơn đa thuốc"
    for f in facts:
        sid = f["source_id"]
        assert sid and (sid in valid_sources or sid.startswith(("S-FDA-", "S-LACTMED-", "S-LIVERTOX-"))), f"Unknown source_id: {sid}"


def test_composite_hybrid_retriever_preserves_channels_and_degraded_flag():
    """CompositeHybridRetriever trả đồng thời channel=KG + channel=TEXT vào EvidenceBundle và giữ nguyên cờ DEGRADED."""
    composite = get_composite_hybrid_retriever()
    bundle = composite.retrieve_evidence_bundle(
        "Levofloxacin tương tác Warfarin và chỉnh liều suy thận",
        top_k=6,
        kg_max_edges=25,
        domain="pharmacist",
        condition_icds=["J18.9", "I48"],
        active_meds=["warfarin"],
        proposed_drug="levofloxacin",
    )
    all_items = bundle.facts + bundle.excluded
    channels = {it.channel for it in all_items}
    assert "KG" in channels
    assert "TEXT" in channels
    assert len(bundle.excluded) > 0
    assert all(it.source_id for it in all_items)

    # Kiểm tra bảo toàn cờ DEGRADED khi Qdrant local không truy cập được
    degraded_vec = UnifiedQdrantStore(storage_path=Path(tempfile.mkdtemp()))
    degraded_vec._client = None
    degraded_vec.last_retrieval_mode = "DEGRADED"
    degraded_comp = CompositeHybridRetriever(retrievers=[kg_service, degraded_vec])
    degraded_bundle = degraded_comp.retrieve_evidence_bundle(
        "Levofloxacin tương tác Warfarin",
        top_k=4,
        domain="pharmacist",
        active_meds=["warfarin"],
        proposed_drug="levofloxacin",
    )
    assert degraded_bundle.retrieval_mode == "DEGRADED"
    assert any(it.channel == "KG" for it in degraded_bundle.facts + degraded_bundle.excluded)
    assert any(it.channel == "TEXT" for it in degraded_bundle.facts)


def test_unified_chat_3_roles_real_case_calls_composite_graph_rag():
    """Kiểm chứng không mock cả 3 vai (Bác sĩ, Dược sĩ, Điều dưỡng) có case_id đều qua CompositeHybridRetriever."""
    v_store = get_unified_vector_store()
    expected_mode = "DEGRADED" if (v_store.retrieval_mode == "DEGRADED" or v_store.last_retrieval_mode == "DEGRADED") else "REAL_HYBRID"

    # 1. Bác sĩ hỏi câu đa chặng có encounter_id
    doc_res = client.post(
        "/api/v1/chat",
        json={
            "message": "Ca này kèm suy thận dùng Levofloxacin có tương tác hay làm sai kết quả xét nghiệm nào không?",
            "encounter_id": "enc-V2611-0042-01",
            "role": "doctor",
        },
    )
    assert doc_res.status_code == 200
    doc_json = doc_res.json()
    doc_bundle = doc_json["data"]["evidence_bundle"]
    doc_items = doc_bundle["facts"] + doc_bundle["excluded"]
    assert {it["channel"] for it in doc_items} >= {"KG", "TEXT"}
    assert all(it["source_id"] for it in doc_items)
    assert doc_bundle["retrieval_mode"] in ("REAL_HYBRID", "DEGRADED")
    if expected_mode == "DEGRADED":
        assert doc_bundle["retrieval_mode"] == "DEGRADED"

    # 2. Dược sĩ hỏi ca có encounter_id + order
    pharm_res = client.post(
        "/api/v1/chat",
        json={
            "message": "Đánh giá tương tác Levofloxacin và chỉnh liều eGFR cho ca này",
            "encounter_id": "enc-V2611-0042-01",
            "order": "Levofloxacin 500mg IV",
            "role": "pharmacist",
        },
    )
    assert pharm_res.status_code == 200
    pharm_json = pharm_res.json()
    pharm_bundle = pharm_json["data"]["evidence_bundle"]
    pharm_items = pharm_bundle["facts"] + pharm_bundle["excluded"]
    assert {it["channel"] for it in pharm_items} >= {"KG", "TEXT"}
    assert len(pharm_bundle["excluded"]) > 0
    assert all(it["source_id"] for it in pharm_items)

    # 3. Điều dưỡng hỏi ca có case_id qua SSE /api/v1/chat
    nurse_res = client.post(
        "/api/v1/chat",
        json={
            "message": "Ca này đang dùng thuốc gì có vướng đường truyền điều dưỡng hay NANDA/SOP nào không?",
            "case_id": "ca-01",
            "role": "nurse",
        },
    )
    assert nurse_res.status_code == 200
    assert "text/event-stream" in nurse_res.headers.get("content-type", "")
    answer_val = None
    for line in nurse_res.text.splitlines():
        if line.startswith("data: "):
            ev = json.loads(line[6:])
            if ev.get("type") == "CUSTOM" and ev.get("name") == "answer":
                answer_val = ev.get("value")
    assert answer_val is not None
    nurse_bundle = answer_val["evidence_bundle"]
    nurse_items = nurse_bundle["facts"] + nurse_bundle["excluded"]
    assert {it["channel"] for it in nurse_items} >= {"KG", "TEXT"}
    assert all(it["source_id"] for it in nurse_items)


def test_v1_product_core_vs_rd_lab_and_pure_domain():
    """Kiểm chứng R&D chưa hiệu chuẩn tắt mặc định ở Pilot, endpoint kiến trúc 6 mặt phẳng, và core.domain thuần."""
    import core.domain.paraclinical as pure_para
    from core.infrastructure.governance.kill_switch import kill_switch

    # 1. Pure domain không chứa UI presentation DTOs
    assert not hasattr(pure_para, "UnifiedParaclinicalDTO")
    assert not hasattr(pure_para, "CLSBlockSummary")

    # 2. Pilot mặc định tắt R&D Lab chưa hiệu chuẩn
    assert kill_switch.is_enabled("enable_experimental_rd") is False

    arch = client.get("/api/v1/system/architecture")
    assert arch.status_code == 200
    body = arch.json()
    assert body["operating_model"] == "two_lane"
    assert len(body["planes"]) == 6
    assert body["experimental_rd_lab"]["enabled"] is False

