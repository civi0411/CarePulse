"""Integration tests for unified /api/v1/speech/* router & ISpeechIntakePort."""
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from capabilities.speech.container import CarePulseSpeechAdapter
from core.domain.ports import ISpeechIntakePort

client = TestClient(app)


def test_speech_adapter_implements_domain_port():
    adapter = CarePulseSpeechAdapter()
    assert isinstance(adapter, ISpeechIntakePort)
    draft = adapter.build_intake_draft(
        {
            "dictation_id": "dict-port-1",
            "asr_model": "rules",
            "segments": [{"segment_id": "s1", "start_s": 0.0, "end_s": 2.0, "text": "Bệnh nhân đau lưng nhiều, không sốt."}],
        },
        encounter_id="MOCK_PORT_01",
    )
    assert draft["case_id"] == "MOCK_PORT_01"
    assert draft["draft"]["case_id"] == "MOCK_PORT_01"


def test_unified_speech_router_requires_auth_and_runs_end_to_end(bearer_headers):
    h_doc = bearer_headers("doctor_order", "dr-speech-01")
    assert client.get("/api/v1/speech/health").status_code == 200
    assert client.get("/api/v1/speech/catalog").status_code == 200

    # Write endpoints require HMAC token (401 without token)
    payload = {
        "case_id": "MOCK_SPEECH_01",
        "transcript": {
            "dictation_id": "dict-api-1",
            "asr_model": "rules",
            "segments": [{"segment_id": "s1", "start_s": 0.0, "end_s": 3.0, "text": "Bệnh nhân sốt 38.5 độ, không dị ứng penicillin."}],
        },
    }
    assert client.post("/api/v1/speech/dictations/transcript", json=payload).status_code == 401

    res = client.post("/api/v1/speech/dictations/transcript", json=payload, headers=h_doc)
    assert res.status_code == 200
    data = res.json()
    assert data["case_id"] == "MOCK_SPEECH_01"

    # Non-MOCK case refused in synthetic_only mode
    bad = dict(payload, case_id="BN-REAL-01")
    assert client.post("/api/v1/speech/dictations/transcript", json=bad, headers=h_doc).status_code == 403


def test_speech_samples_suggestions_and_exports_end_to_end(bearer_headers):
    h_doc = bearer_headers("doctor_order", "dr-speech-02")

    samples_res = client.get("/api/v1/speech/samples")
    assert samples_res.status_code == 200
    samples = samples_res.json()
    assert len(samples) >= 2
    assert all(s["case_id"].startswith("MOCK_") and s["turns"] for s in samples)

    first = samples[0]
    transcript = {
        "dictation_id": "dict-e2e-1",
        "asr_model": "rules",
        "segments": [
            {"segment_id": t["segment_id"], "start_s": t["start_s"], "end_s": t["end_s"], "text": t["text"]}
            for t in first["turns"]
        ],
    }
    dict_res = client.post(
        "/api/v1/speech/dictations/transcript",
        json={"case_id": first["case_id"], "transcript": transcript},
        headers=h_doc,
    )
    assert dict_res.status_code == 200
    dict_data = dict_res.json()
    draft = dict_data["draft"]
    norm_transcript = dict_data["transcript"]

    out_draft_res = client.post(
        "/api/v1/speech/outpatient/drafts",
        json={"draft": draft, "transcript": norm_transcript},
        headers=h_doc,
    )
    assert out_draft_res.status_code == 200
    assert "candidates" in out_draft_res.json()

    all_decisions = [{"index": i, "action": "accept"} for i in range(len(draft["fields"]))]
    reviewed = {
        "draft": draft,
        "transcript": norm_transcript,
        "review": {"verified_by": "BS. Test", "decisions": all_decisions},
        "values": {},
        "accepted": list(out_draft_res.json()["candidates"].keys()),
        "rejected": [],
        "spoken": [],
    }
    sug_res = client.post("/api/v1/speech/outpatient/suggestions", json=reviewed, headers=h_doc)
    assert sug_res.status_code == 200, sug_res.text
    sug_json = sug_res.json()
    assert sug_json["record_summary"]["icd10_match"] == "M51.1"
    sections = sug_json["sections"]
    assert any(s["section"] == "medication" and len(s["items"]) >= 1 for s in sections)
    assert any(s["section"] == "working_diagnosis" and len(s["items"]) >= 1 for s in sections)

    exp_res = client.post(
        "/api/v1/speech/exports",
        json={"draft": draft, "review": {"decisions": [{"index": 0, "action": "accept"}]}, "elapsed_s": 12.5},
        headers=h_doc,
    )
    assert exp_res.status_code == 200
    assert exp_res.json()["form"]["case_id"] == first["case_id"]
    assert exp_res.json()["stats"]["accepted"] == 1

    out_exp_res = client.post(
        "/api/v1/speech/outpatient/exports",
        json=reviewed,
        headers=h_doc,
    )
    assert out_exp_res.status_code == 200, out_exp_res.text
    assert out_exp_res.json()["form"]["case_id"] == first["case_id"]
    assert out_exp_res.json()["stats"]["accepted"] == len(all_decisions)
