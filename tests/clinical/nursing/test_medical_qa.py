"""Hỏi đáp y khoa (general_question): trích nguyên văn từ kho tri thức, kho được đọc lọc theo vai trong token (RBAC)."""
import importlib
import json
import secrets

import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.clinical_domains.nursing.assistant.agent import NurseAssistant
from core.domain.ports import BaseKnowledgeRetriever, Principal, RetrievedChunk
from core.infrastructure.governance.identity import SECRET_ENV, HmacTokenVerifier

Q = "Rửa tay bao lâu là đủ?"
SIGNING_KEY = secrets.token_urlsafe(32)  # khóa ký token sinh ngẫu nhiên mỗi lần chạy, không ghi khóa cố định vào repo


class FakeKB(BaseKnowledgeRetriever):
    retriever_id = "test.kb"

    def __init__(self, scope: str, fail: bool = False):
        self.domain_scope, self.fail, self.calls = scope, fail, 0

    def _do_retrieve(self, clean_query, top_k=5, **filters):
        self.calls += 1
        if self.fail:
            raise ConnectionError("qdrant down")
        return [RetrievedChunk(chunk_id=f"{self.domain_scope}-1", source_id=f"S-{self.domain_scope.upper()}",
                               title="Tài liệu thử", section="Mục 1", text="Đoạn tri thức " * 60, url="/api/x.pdf")]


@pytest.fixture
def kb():
    return FakeKB("pharmacist")


@pytest.fixture
def agent(kb):
    return NurseAssistant(knowledge=[kb, FakeKB("nurse", fail=True)])


def test_no_role_is_forbidden(agent, kb):
    assert agent.medical_qa(Q, None) == {"kind": "forbidden"}
    assert agent.medical_qa(Q, "lab_tech") == {"kind": "forbidden"}
    assert kb.calls == 0


def test_nurse_reads_cp03_but_not_pharmacy(agent, kb):
    a = agent.medical_qa(Q, "nurse")
    assert a["found"] and kb.calls == 0
    assert all(not c["sourceId"].startswith("S-PHARMACIST") for c in a["citations"])


def test_drug_reviewer_reads_pharmacy_only_extractive(agent, kb):
    a = agent.medical_qa(Q, "doctor_drug")
    assert [c["sourceId"] for c in a["citations"]] == ["S-PHARMACIST"]
    assert a["citations"][0]["url"] == "/api/x.pdf"
    assert a["groups"][0]["points"][0].endswith("…") and len(a["groups"][0]["points"][0]) <= 401


def test_unavailable_store_is_skipped_not_guessed():
    a = NurseAssistant(knowledge=[FakeKB("nurse", fail=True)]).medical_qa("câu không có trong tài liệu nào", "nurse")
    assert a["kind"] == "lookup" and a["found"] is False


def test_api_role_comes_from_signed_token(route_chat, monkeypatch, kb):
    route_chat({Q: "general_question"})
    nurse_router = importlib.import_module("backend.app.presentation.api_v1.routers.nurse_router")
    monkeypatch.setattr(nurse_router.assistant, "knowledge", (kb,))
    monkeypatch.setenv(SECRET_ENV, SIGNING_KEY)
    api = TestClient(app)

    def answer(headers=None):
        res = api.post("/api/v1/nurse/chat", json={"message": Q}, headers=headers or {})
        assert res.status_code == 200
        evs = [json.loads(ln[6:]) for ln in res.text.splitlines() if ln.startswith("data: ")]
        return next(e["value"] for e in evs if e["type"] == "CUSTOM" and e["name"] == "answer")

    assert answer()["kind"] == "forbidden"
    token = HmacTokenVerifier(SIGNING_KEY.encode()).issue(Principal("bs-test", "doctor_drug"), 600)
    a = answer({"Authorization": f"Bearer {token}"})
    assert a["module"] == 4 and [c["sourceId"] for c in a["citations"]] == ["S-PHARMACIST"]
    assert api.post("/api/v1/nurse/chat", json={"message": Q},
                    headers={"Authorization": "Bearer khong.hop-le"}).status_code == 401
