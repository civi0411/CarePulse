"""ClinLoop · ApprovedIntakeBundle v1 → SafetyReview v1 (VoiceForm → lưới an toàn Làn 1)."""
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.intake_review import resolve_drugs

client = TestClient(app)
URL = "/api/v1/collab/intake-review"
NSAID = {"suggestion_id": "s-med", "section": "medication",
         "text": "Phương án thuốc mô phỏng: cân nhắc ibuprofen 200 mg uống khi đau, tối đa 3 lần mỗi ngày."}
FOLLOW_UP = {"suggestion_id": "s-fu", "section": "follow_up", "text": "Tái đánh giá sau 7 ngày."}


def _bundle(**over):
    base = {"case_ref": "MOCK_V2T_L4L5_PLAN", "allergy_status": "none_confirmed", "allergies": [],
            "medication_status": "present", "medications": ["Warfarin 3 mg"], "egfr": 38,
            "proposals": [NSAID, FOLLOW_UP]}
    base.update(over)
    return base


def test_resolve_drugs_finds_drug_inside_free_text():
    assert resolve_drugs(NSAID["text"]) == ["ibuprofen"]
    assert resolve_drugs("Tái đánh giá sau 7 ngày, làm creatinin.") == []


def test_nsaid_blocked_with_low_egfr_and_warfarin(bearer_headers):
    assert client.post(URL, json=_bundle()).status_code == 401
    r = client.post(URL, json=_bundle(), headers=bearer_headers("doctor_order", "dr-collab-01"))
    assert r.status_code == 200
    body = r.json()
    assert body["schema_version"] == "1.0"
    assert body["coverage"]["status"] == "OK"
    med = next(p for p in body["proposals"] if p["suggestion_id"] == "s-med")
    assert med["verdict"] == "BLOCKED"
    assert "ibuprofen" in body["drug_constraints"]["excluded_drugs"]
    assert {a["layer"] for a in med["alerts"] if a["severity"] == "CRITICAL"} & {"RENAL", "DDI"}
    follow_up = next(p for p in body["proposals"] if p["suggestion_id"] == "s-fu")
    assert follow_up["verdict"] == "NO_DRUG"


def test_drug_named_in_non_medication_section_is_not_a_prescription(bearer_headers):
    investigation = {"suggestion_id": "s-inv", "section": "investigations",
                     "text": "Nếu cân nhắc ibuprofen và chưa có kết quả gần đây, làm creatinin huyết thanh kèm eGFR nền."}
    body = client.post(
        URL,
        json=_bundle(proposals=[investigation]),
        headers=bearer_headers("doctor_order", "dr-collab-01"),
    ).json()
    assert body["proposals"][0]["verdict"] == "NO_DRUG"
    assert body["drug_constraints"]["excluded_drugs"] == []


def test_missing_background_data_never_green(bearer_headers):
    r = client.post(
        URL,
        json=_bundle(egfr=None, allergy_status="unknown", medication_status="none_confirmed",
                     medications=[], proposals=[{"suggestion_id": "p", "text": "Paracetamol 500 mg khi đau"}]),
        headers=bearer_headers("doctor_order", "dr-collab-01"),
    )
    body = r.json()
    assert body["coverage"]["status"] == "INSUFFICIENT_DATA"
    assert any("eGFR" in m for m in body["coverage"]["missing"])
    assert body["proposals"][0]["verdict"] == "INSUFFICIENT_DATA"


def test_unresolved_home_medication_is_flagged_not_guessed(bearer_headers):
    body = client.post(
        URL,
        json=_bundle(medications=["thuốc nam không rõ tên"]),
        headers=bearer_headers("doctor_order", "dr-collab-01"),
    ).json()
    assert any("chưa chuẩn hóa" in m for m in body["coverage"]["missing"])
    assert body["active_medications"] == []


def test_real_case_ids_are_refused(bearer_headers):
    assert (
        client.post(
            URL,
            json=_bundle(case_ref="BN-0001"),
            headers=bearer_headers("doctor_order", "dr-collab-01"),
        ).status_code
        == 422
    )
