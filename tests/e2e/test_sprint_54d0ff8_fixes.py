"""
Regression Tests for Sprint Chốt Hạ 5 Lỗ Hổng (54d0ff8):
1. Real SHA-256 audit hash in WardService & /export/print
2. Default two_lane order mode (doctor signoff -> official immediately) + Pharmacist Exception Queue APIs
3. EvidenceBundle.retrieval_mode == "DEGRADED" when Qdrant falls back
4. ClaimPlan live runtime determinism & Verifier V0-V4 fallback (llm_used=False)
5. Unified /api/v1/chat routing for Doctor, Pharmacist (with include_rag), and Nurse
"""
from __future__ import annotations

import re
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.session import ClinicalProductSession
from core.clinical_domains.nursing.ward.evidence_assembler import build_evidence_bundle
from core.clinical_domains.nursing.ward.orders import resolve_order_mode
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.encounter import ClinicalDiagnosis, Encounter
from core.domain.ports import Principal


def test_default_two_lane_doctor_signoff_immediately_official():
    """Mặc định CAREPULSE_ORDER_MODE='two_lane': Bác sĩ ký đơn nội trú là official ngay, không nghẽn chờ Dược sĩ."""
    w = WardService()
    s0 = w.sheet("ca-01")
    assert resolve_order_mode(s0) == "two_lane"

    bs = Principal("bs-noitru-01", "doctor_order")
    for ln in s0["lines"]:
        if ln["safety"]["status"] != "blocked" and not ln["confirm"].get("doctor_order"):
            w.act("ca-01", "confirm", bs, ln["id"])

    s_after = w.sheet("ca-01")
    assert s_after["status"] == "official"
    assert s_after["officialAt"]
    assert re.fullmatch(r"[0-9A-F]{64}", s_after["audit_sha256"])


def test_pharmacist_exceptions_api_and_review_flow(monkeypatch):
    """Kiểm tra GET /api/v1/pharmacist/exceptions và POST /review đẩy khuyến nghị về Bác sĩ."""
    secret = "test-secret-key-min-32-bytes-long-001"
    monkeypatch.setenv("CAREPULSE_AUTH_SECRET", secret)
    from core.infrastructure.governance.identity import HmacTokenVerifier

    verifier = HmacTokenVerifier(secret.encode())
    c = TestClient(app)
    bs_tok = verifier.issue(Principal("bs-01", "doctor_order"), 600)
    ds_tok = verifier.issue(Principal("ds-01", "doctor_drug"), 600)
    c.post("/api/v1/ward/reset", headers={"Authorization": f"Bearer {bs_tok}"})
    try:
        # Thêm dòng y lệnh Ceftriaxone trên ca-02 rồi kích hoạt STAT Break-the-Glass để sinh ticket hậu kiểm
        r_add = c.post(
            "/api/v1/ward/patients/ca-02/orders/lines",
            json={
                "line": {
                    "kind": "drug",
                    "drug": "Ceftriaxone 2g",
                    "dose": "2 g",
                    "route": "IV",
                    "frequency": "q24h",
                    "duration": "7 ngày",
                    "text": "",
                    "reason": "Viêm phổi cộng đồng nặng",
                }
            },
            headers={"Authorization": f"Bearer {bs_tok}"},
        )
        assert r_add.status_code == 200

        r_stat = c.post(
            "/api/v1/ward/patients/ca-02/orders/stat-break-the-glass",
            json={"reason": "Sốc nhiễm khuẩn"},
            headers={"Authorization": f"Bearer {bs_tok}"},
        )
        assert r_stat.status_code == 200

        r_list = c.get("/api/v1/pharmacist/exceptions")
        assert r_list.status_code == 200
        data = r_list.json()
        assert data["total"] >= 1
        stat_ticket = next((x for x in data["exceptions"] if "STAT-ca-02" in x["ticket_id"]), None)
        assert stat_ticket is not None
        assert stat_ticket["case_id"] == "ca-02"
        assert stat_ticket["status"] == "PENDING_REVIEW"

        # Dược sĩ gửi khuyến nghị chỉnh liều 1 chạm về hàng đợi của Bác sĩ
        r_rev = c.post(
            f"/api/v1/pharmacist/exceptions/{stat_ticket['ticket_id']}/review",
            json={
                "action": "recommend_adjustment",
                "note": "Giảm liều theo eGFR 48",
                "recommended_dose": "Ceftriaxone 1g q24h",
            },
            headers={"Authorization": f"Bearer {ds_tok}"},
        )
        assert r_rev.status_code == 200
        rev_json = r_rev.json()
        assert rev_json["ok"] is True
        assert rev_json["ticket"]["status"] == "REVIEWED"
        assert rev_json["ticket"]["forwarded_request"] is not None

        # Kiểm tra khuyến nghị đã xuất hiện trong danh sách đề nghị của ca-02
        sheet = c.get("/api/v1/ward/patients/ca-02/orders", headers={"Authorization": f"Bearer {bs_tok}"}).json()
        assert any("Khuyến nghị Dược lâm sàng" in req["text"] for req in sheet["requests"])
    finally:
        c.post("/api/v1/ward/reset", headers={"Authorization": f"Bearer {bs_tok}"})


def test_evidence_bundle_reports_degraded_when_qdrant_falls_back(monkeypatch):
    """Khi UnifiedQdrantStore ở chế độ fallback DEGRADED, EvidenceBundle.retrieval_mode phải là 'DEGRADED'."""
    class _FakeDegradedStore:
        retrieval_mode = "DEGRADED"
        last_retrieval_mode = "DEGRADED"

    monkeypatch.setattr(
        "core.infrastructure.vector.qdrant_store.get_unified_vector_store",
        lambda: _FakeDegradedStore(),
    )
    case = {
        "id": "ca-test",
        "allergies": ["Penicillin"],
        "weight": 60,
        "labs": {"33914-3": 65.0, "1988-5": 40.0, "6690-2": 11.0},
        "imaging": ["CXR"],
        "diagnoses": [{"icd10": "J18.9", "primary": True, "dataTitle": "Viêm phổi"}],
        "vitals": {"temp": 38.5, "hr": 98, "sbp": 120, "dbp": 75, "rr": 22, "spo2": 95},
        "homeMeds": [],
    }
    bundle = build_evidence_bundle(case)
    assert bundle["retrieval_mode"] == "DEGRADED"


def test_claim_plan_runtime_determinism_and_verifier_fallback():
    """Chạy lặp nhiều lần trên cùng EvidenceBundle phải cho cùng tập khẳng định; LLM bịa số/thuốc bị chặn về fallback."""
    enc = Encounter(
        encounter_id="enc-claim-01",
        patient_id="V2611-9999",
        patient_name="Nguyễn Văn B",
        age=68,
        gender="male",
        vitals={"temp": 38.5, "spo2": 93.0},
        lab_results={"egfr": 48.0},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi cộng đồng", is_primary=True),
    )
    sess = ClinicalProductSession(enc)
    bundle = {
        "encounterId": enc.encounter_id,
        "vitals": {"temp": 38.5, "spo2": 93.0},
        "labs": {"egfr": 48.0},
        "fact_catalog": {"FACT-DX": "Chẩn đoán J18.9 (Viêm phổi cộng đồng)"},
    }

    r1 = sess.build_grounded_clinical_explanation(evidence_bundle=bundle)
    r2 = sess.build_grounded_clinical_explanation(evidence_bundle=bundle)
    assert r1["claims"] == r2["claims"]
    assert r1["text"] == r2["text"]
    assert r1["llm_used"] is False

    # LLM bịa thuốc/số liệu ngoài bundle (Meropenem 9999 mg + trích sai FACT-999) -> trượt Verifier -> fallback
    hallucinated_draft = "Đề nghị dùng Meropenem 9999 mg [FACT-999] ngay lập tức."
    r_bad = sess.build_grounded_clinical_explanation(evidence_bundle=bundle, llm_draft=hallucinated_draft)
    assert r_bad["llm_used"] is False
    assert r_bad["used_fallback"] is True
    assert "Meropenem" not in r_bad["text"]
    assert "9999" not in r_bad["text"]


def test_unified_chat_endpoint_supports_pharmacist_include_rag():
    """POST /api/v1/chat hỗ trợ include_rag=True cho Dược sĩ hỏi chung, vẫn giữ tương thích schema cũ."""
    c = TestClient(app)
    res = c.post(
        "/api/v1/chat",
        json={
            "message": "eGFR 48 có cần chỉnh liều levofloxacin không?",
            "role": "doctor_drug",
            "include_rag": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["role"] == "pharmacist"
    assert data["agent_id"] == "pharmacist.safety_consultant"
    assert "pharm_reply" in data

    # Câu chứa từ "khi" ("chỉnh liều ... khi eGFR 45?") không được khớp nhầm "hi\b" thành greeting
    res_khi = c.post(
        "/api/v1/chat",
        json={
            "message": "Levofloxacin chỉnh liều thế nào khi eGFR 45?",
            "role": "doctor_drug",
            "case_id": "ca-01",
            "include_rag": True,
        },
    )
    assert res_khi.status_code == 200
    d_khi = res_khi.json()
    assert d_khi["task"] == "drug_interaction_check"
    assert "pharm_reply" in d_khi

