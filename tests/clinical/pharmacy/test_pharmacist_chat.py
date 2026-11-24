"""Kiểm thử chatbox, che định danh, danh mục nguồn. Dữ liệu giả, embedding giả, không cần mạng hay model."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from backend.app.presentation.main import app
from core.infrastructure.governance.pii_redactor import pii_redactor
redact = pii_redactor.redact_clinical_text
from core.clinical_domains.pharmacy.rag import engine, store
from core.clinical_domains.pharmacy.rag.embedder import FakeEmbedder
from core.clinical_domains.pharmacy.rag.ingest import chunking
from core.clinical_domains.pharmacy.rag.retriever import retrieve, verify_sources

FIXTURE = Path(__file__).parent / "fixtures" / "openfda_testdrug.json"


@pytest.fixture
def fake_engine(monkeypatch):
    for name in ("LLM_MODEL", "LLM_API_KEY", "ANTHROPIC_API_KEY", "NVIDIA_API_KEY", "NIM_API_KEY", "NVIDIA_NIM_API_KEY",
                 "NGC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")   # không có khoá: chatbox chỉ trả đoạn nguồn
    client, emb = QdrantClient(":memory:"), FakeEmbedder()
    chunks = list(chunking.chunks_from_label(json.loads(FIXTURE.read_text(encoding="utf-8"))))
    store.upsert_chunks(client, emb, chunks, name="t")
    engine.set_engine(engine.Engine(emb, None, client, "t", None))
    yield
    engine.set_engine(None)


def test_redact_contract_returns_kinds_not_values():
    r = redact("Bà Trần Thị Ánh 72 tuổi, 58 kg, visit V2611-0042, nhập viện 03/11/2026, SĐT 0912345678")
    assert "Trần" not in r.text and "Ánh" not in r.text and "[TÊN]" in r.text
    assert "V2611-0042" not in r.text and "03/11/2026" not in r.text and "0912345678" not in r.text
    assert r.generalized == {"tuổi": "70-74 tuổi", "cân_nặng": "55-60 kg"}
    assert set(r.found_kinds) >= {"tên", "mã_visit", "ngày", "dãy_số", "tuổi", "cân_nặng"}
    assert "72" not in " ".join(r.found_kinds + list(r.generalized.values()))


def test_redact_keeps_drug_names_after_titles():
    assert redact("BN đang dùng Warfarin 3 mg").text == "BN đang dùng Warfarin 3 mg"


def test_redact_names_after_colon_or_name_label():
    """Phiếu y lệnh hay ghi "Bệnh nhân: <tên>" hay "Họ và tên: <tên>": trước đây dấu ":" làm lọt tên ra LLM. Tên bịa."""
    for s in ("Bệnh nhân: Lê Văn Bịa, 68 tuổi, nam", "Họ và tên - Lê Văn Bịa", "HỌ TÊN: Lê Văn Bịa", "Bệnh nhân Lê Văn Bịa"):
        out = redact(s).text
        assert "Bịa" not in out and "[TÊN]" in out, s
    assert redact("Bệnh nhân: Nam, 68 tuổi").text.startswith("Bệnh nhân: Nam")   # một từ viết hoa: không phải tên
    # scrub() (lớp 2 của chatbox điều dưỡng) dùng cùng luật với lớp 1 trên trình duyệt (frontend/src/lib/phi.ts)
    for s in ("Bệnh nhân: Lê Văn Bịa, 68 tuổi", "Họ và tên - Lê Văn Bịa"):
        assert "Bịa" not in pii_redactor.scrub(s).text, s


def test_verify_sources_accepts_patterns_and_flags_unknown():
    assert verify_sources(["S-FDA-WARFARIN", "S-BYT-2147-2026", "S-DDINTER"]) == []
    assert verify_sources(["S-KHONG-CO"]) == ["S-KHONG-CO"]


def test_retrieve_contract_returns_source_chunks(fake_engine):
    out = retrieve("ceftriaxone calcium containing solutions")
    assert out and out[0].source_id == "S-FDA-CEFTRIAXONE" and out[0].url and out[0].locator


def test_backend_mounts_pharmacist_chat_routes():
    paths = app.openapi()["paths"]   # FastAPI mới không liệt kê router con trong app.routes
    assert "post" in paths["/api/v1/pharmacist/chat/ask"] and "get" in paths["/api/v1/pharmacist/chat/status"]


def test_chat_ask_returns_passages_without_llm(fake_engine):
    r = TestClient(app).post("/api/v1/pharmacist/chat/ask",
                             json={"question": "ceftriaxone calcium containing solutions", "order": ""})
    body = r.json()
    assert r.status_code == 200 and body["llm_used"] is False and body["answer"] is None
    assert body["passages"] and body["passages"][0]["source_id"] == "S-FDA-CEFTRIAXONE"
    assert [d["key"] for d in body["drugs"]] == ["ceftriaxone"]


def test_chat_ask_redacts_with_carepulse_redactor_first(fake_engine, monkeypatch):
    """Bất biến 4 (AGENTS.md): pii_redactor của CarePulse chạy trước khi nội dung đi vào module."""
    from core.clinical_domains.pharmacy.chat import assistant
    seen = {}
    monkeypatch.setattr(assistant, "ask", lambda q, o: seen.update(q=q, o=o) or {"ok": True})
    r = TestClient(app).post("/api/v1/pharmacist/chat/ask",
                             json={"question": "Gọi 0912345678 hỏi liều ceftriaxone", "order": "CCCD 012345678901"})
    assert r.status_code == 200
    assert "0912345678" not in seen["q"] and "[ĐÃ_ẨN_SĐT]" in seen["q"]
    assert "012345678901" not in seen["o"] and "[ĐÃ_ẨN_CCCD]" in seen["o"]


def test_chat_degrades_when_knowledge_base_unavailable(monkeypatch):
    """Bất biến 7: thiếu Qdrant, dữ liệu hay thư viện thì trả "degraded", không làm sập backend."""
    def broken():
        raise RuntimeError("qdrant not reachable")
    monkeypatch.setattr(engine, "get_engine", broken)
    client = TestClient(app)
    r = client.post("/api/v1/pharmacist/chat/ask", json={"question": "Liều vancomycin khi suy thận?"})
    assert r.status_code == 503 and r.json()["detail"]["status"] == "degraded"
    s = client.get("/api/v1/pharmacist/chat/status").json()
    assert s["status"] == "degraded" and s["llm"] is False and s["chunks"] == 0


def test_docs_endpoint_serves_only_listed_pdfs_inline(tmp_path, monkeypatch):
    """Link "bản gốc, trang N" của BHYT: bản lưu mở trực tiếp (inline) để #page=N tới đúng trang. Tệp ngoài danh sách: 404."""
    from core.clinical_domains.pharmacy.rag import config
    name = config.BHYT["pdf_file"]
    (tmp_path / "docs").mkdir()
    for f in (name, "other.pdf"):
        (tmp_path / "docs" / f).write_bytes(b"%PDF-1.4 placeholder")
    monkeypatch.setattr(config, "BRONZE", tmp_path)
    client = TestClient(app)
    r = client.get(f"/api/v1/pharmacist/chat/docs/{name}")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline")
    assert client.get("/api/v1/pharmacist/chat/docs/other.pdf").status_code == 404
    assert client.get("/api/v1/pharmacist/chat/docs/..%2F..%2F.env").status_code == 404
    assert config.view_url(name, 12) == f"/api/v1/pharmacist/chat/docs/{name}#page=12"


def test_chat_rejects_empty_or_too_long_question(fake_engine):
    client = TestClient(app)
    assert client.post("/api/v1/pharmacist/chat/ask", json={"question": ""}).status_code == 422
    assert client.post("/api/v1/pharmacist/chat/ask", json={"question": "x" * 2001}).status_code == 422


def test_chat_status_hides_key(fake_engine, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "nim")
    monkeypatch.setenv("LLM_API_KEY", "secret-test-key")
    body = TestClient(app).get("/api/v1/pharmacist/chat/status").json()
    assert body["status"] == "ok" and body["llm"] and body["llm_provider"] == "nim"
    assert "secret-test-key" not in json.dumps(body)


def test_pharmacist_assistant_deterministic_review_tables():
    """Kiểm tra tra cứu 4 bảng cố định (DDInter, QĐ 5948, Clcr, BHYT) hoàn toàn độc lập với Qdrant."""
    from core.clinical_domains.pharmacy.chat.assistant import pharmacist_assistant
    res = pharmacist_assistant.review_tables(
        question="Kiểm tra tương tác thuốc và chỉnh liều khi Clcr 35 ml/phút",
        order_text="Warfarin 5mg uống 1 viên\nLevofloxacin 500mg IV\nVancomycin 1g IV"
    )
    assert len(res["drugs"]) >= 2
    assert "interactions" in res
    assert "source_ids" in res
    assert "S-DDINTER" in res["source_ids"]

