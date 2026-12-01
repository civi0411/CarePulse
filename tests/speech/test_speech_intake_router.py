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
