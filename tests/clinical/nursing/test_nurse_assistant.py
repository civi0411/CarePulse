"""Trợ lý điều dưỡng (chatbox v1): ẩn định danh, tra cứu có nguồn, kế hoạch chăm sóc từ thư viện, phạm vi, API."""
import csv
import json

import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.infrastructure.events.store import event_store
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.clinical_domains.nursing.assistant.agent import NurseAssistant
from core.clinical_domains.nursing.assistant.knowledge import CP03_DIR, cached_library

client = TestClient(app)
agent = NurseAssistant()
# Các chuỗi định danh dưới đây là dữ liệu BỊA, chỉ dùng để kiểm thử bộ lọc.
FAKE = "Bệnh nhân Trần Thị Bình, SĐT 0912345678, CCCD 012345678901, mã BN 10023187, sinh ngày 12/03/1950"
# Chức năng định sẵn cho từng câu: kiểm thử luồng module, không kiểm thử độ chính xác của mô hình định tuyến.
ROUTES = {
    "Thứ tự mặc đồ phòng hộ khi vào buồng cách ly không khí là gì?": "lookup",
    "Liều paracetamol cho trẻ em 10 kg là bao nhiêu?": "lookup",
    "Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm, khó thở, SpO2 89, lo lắng": "care_plan",
    "Viết giúp tôi email xin nghỉ phép": "out_of_scope",
    "Kiểm tra y lệnh: Paracetamol 1 g uống mỗi 4 giờ": "med_order",
    "Rửa tay bao lâu là đủ?": "lookup",
}


@pytest.fixture(autouse=True)
def routed(route_chat):
    return route_chat(ROUTES)


def _events(message: str) -> list[dict]:
    res = client.post("/api/v1/nurse/chat", json={"message": message})
    assert res.status_code == 200
    return [json.loads(line[6:]) for line in res.text.splitlines() if line.startswith("data: ")]


def _answer(events: list[dict]) -> dict:
    return next(e["value"] for e in events if e["type"] == "CUSTOM" and e["name"] == "answer")


def test_phi_scrub_hides_all_identifier_types():
    r = pii_redactor.scrub(FAKE)
    assert set(r.found) == {"họ tên", "số điện thoại", "số CCCD", "mã người bệnh", "ngày sinh"}
    for leak in ["Trần Thị Bình", "0912345678", "012345678901", "10023187", "12/03/1950"]:
        assert leak not in r.text


def test_phi_scrub_keeps_normal_sentences():
    assert pii_redactor.scrub("Chị cần tra cứu quy trình vệ sinh tay").found == []


def test_raw_question_never_reaches_events_audit_or_router(routed):
    events = _events(FAKE + " khó thở, cần làm gì?")
    dump = json.dumps(events, ensure_ascii=False) + json.dumps(
        [e.model_dump(mode="json") for e in event_store.query()], ensure_ascii=False) + json.dumps(routed.seen, ensure_ascii=False)
    for leak in ["Trần Thị Bình", "0912345678", "012345678901", "10023187"]:
        assert leak not in dump


def test_cp03_standard_questions():
    """Bộ câu hỏi chuẩn CP03 M1 (module tra cứu): ≥ 90% (PRD gp1 §7).

    Định tuyến các câu này bằng mô hình thật đo riêng ở test_task_routing.py (cần TYPESAFE_API_KEY).
    """
    path = CP03_DIR / "m1_tra_cuu_quy_trinh" / "05_ca_kiem_thu" / "cau_hoi_chuan.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    ok = 0
    for q in rows:
        want = {x.strip() for x in q["doan_id"].split(";") if x.strip()}
        ans = agent.lookup(pii_redactor.scrub(q["cau_hoi"]).text)
        got = {c["sourceId"] for c in ans.get("citations", [])}
        ok += (ans["found"] and bool(want & got)) if q["trang_thai_mong_doi"] == "tra_loi_duoc" else not ans["found"]
    assert ok / len(rows) >= 0.9


def test_lookup_cites_document_section_and_version():
    a = _answer(_events("Thứ tự mặc đồ phòng hộ khi vào buồng cách ly không khí là gì?"))
    assert a["kind"] == "lookup" and a["found"] and a["module"] == 1
    c = a["citations"][0]
    assert c["docCode"] and c["version"] and c["section"] and c["effectiveFrom"]
    assert client.get(f"/api/v1/nurse/documents/{c['docCode']}").status_code == 200


def test_lookup_refuses_without_basis():
    a = _answer(_events("Liều paracetamol cho trẻ em 10 kg là bao nhiêu?"))
    assert a["kind"] == "lookup" and a["found"] is False


def test_care_plan_uses_library_codes_only(hermetic_nurse_rag):
    a = _answer(_events("Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm, khó thở, SpO2 89, lo lắng"))
    assert a["kind"] == "care_plan" and a["diagnoses"]
    codes = {d["code"] for d in cached_library()}
    assert all(d["code"] in codes and d["evidence"] for d in a["diagnoses"])
    assert all(d["noc"] or d["nic"] for d in a["diagnoses"])


def test_out_of_scope_and_med_order_disabled():
    assert _answer(_events("Viết giúp tôi email xin nghỉ phép"))["kind"] == "out_of_scope"
    a = _answer(_events("Kiểm tra y lệnh: Paracetamol 1 g uống mỗi 4 giờ"))
    assert a["kind"] == "not_linked" and a["module"] == 3


def test_output_has_no_html():
    a = _answer(_events("Rửa tay bao lâu là đủ?"))
    assert "<" not in json.dumps(a, ensure_ascii=False)


def test_feedback_is_audited_without_text():
    before = len(event_store.query("nurse_assistant.feedback_given"))
    assert client.post("/api/v1/nurse/feedback", json={"messageId": "m1", "rating": "down", "reason": "missing"}).status_code == 200
    assert len(event_store.query("nurse_assistant.feedback_given")) == before + 1


def test_status_reports_module3_not_linked():
    s = {x["key"]: x for x in client.get("/api/v1/nurse/status").json()["sources"]}
    assert s["documents"]["linked"] and s["nnn"]["linked"] and not s["drug_criteria"]["linked"]
