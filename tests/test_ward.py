"""Test luồng theo người bệnh (core/ward): y lệnh nháp, bác sĩ + dược sĩ duyệt, chặn an toàn, kế hoạch điều dưỡng, xuất."""
import json

import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.infrastructure.events.store import event_store
from core.clinical_domains.nursing.ward import knowledge as kb
from core.clinical_domains.nursing.ward.cases import load_cases
from tests.ward_fixture_cases import WARD_CASES
from core.clinical_domains.nursing.ward.orders import ROLES, SIGNERS, OrderError
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.ports import Principal
from core.infrastructure.governance.identity import SECRET_ENV
from tests.conftest import TEST_SECRET, make_bearer_headers

ALL = SIGNERS
AS = {r: Principal(user_id=f"u-{r}", role=r) for r in ROLES}  # mỗi vai một người khác nhau


@pytest.fixture
def w():
    return WardService(cases=WARD_CASES)


def line(sheet, lid):
    return next(x for x in sheet["lines"] if x["id"] == lid)


def by_drug(sheet, word):
    return next(x for x in sheet["lines"] if word.lower() in x["drug"].lower() and not x["removed"])


def confirm_all(w, cid, roles=ALL):
    s = w.sheet(cid)
    for ln in s["lines"]:
        if ln["removed"]:
            continue
        for r in roles:
            if not ln["confirm"][r]:
                s = w.act(cid, "confirm", AS[r], ln["id"])
    return s


# ------------------------------------------------------------------ dữ liệu
def test_demo_cases_use_only_codes_from_knowledge():
    icd, loinc = kb.icd10(), kb.lab_ranges()
    for c in WARD_CASES:
        for d in c["diagnoses"]:
            assert d["icd10"] in icd, d
        for code in list(c["labs"]) + list(c.get("previousLabs") or {}):
            assert code in loinc, code


def test_every_source_id_in_sheet_exists(w):
    known = kb.sources()
    for cid in w.cases:
        s = w.sheet(cid)
        for ln in s["lines"]:
            for sid in ln["sources"] + [x for f in ln["safety"]["findings"] for x in f["sources"]]:
                assert sid in known, sid


def test_record_has_units_and_reference_ranges(w):
    r = w.record("ca-01")
    assert all(v["unit"] and v["ref"] for v in r["vitals"])
    egfr = next(lab for lab in r["labs"] if lab["loinc"] == "33914-3")
    assert egfr["unit"] and egfr["min"] is not None and egfr["flag"] == "low"


# ------------------------------------------------------------------ soạn nháp
def test_draft_from_pathway_day1(w):
    s = w.sheet("ca-01")
    assert s["mode"] == "pathway" and s["pathway"]["day"] == 1
    assert s["assessment"]["curb65"]["score"] == 2
    drugs = [x["drug"] for x in s["lines"] if x["kind"] == "drug"]
    assert any("Ceftriaxone" in d for d in drugs) and any("Warfarin" in d for d in drugs)
    assert all(x["sources"] for x in s["lines"]), "mọi dòng AI soạn phải có nguồn"
    assert "Amlodipine 5mg uống sáng" in s["homeMedsOutside"]  # thuốc đang dùng ngoài phác đồ: không tự bỏ, báo bác sĩ
    assert not any(any(x["confirm"].values()) for x in s["lines"]), "không tự động duyệt"


def test_draft_flags_allergy_and_ddi(w):
    s = w.sheet("ca-01")
    cef = by_drug(s, "ceftriaxone")
    assert cef["safety"]["status"] == "warning"
    assert any(f["kind"] == "allergy" for f in cef["safety"]["findings"])
    assert cef["safety"]["nurseNotes"], "dị ứng chéo → ghi chú theo dõi cho điều dưỡng"
    azi = by_drug(s, "azithromycin")
    assert any(f["kind"] == "ddi" and "INR" in f["action"] for f in azi["safety"]["findings"])


def test_chronic_pathway_meds_only_when_patient_takes_them(w):
    s = w.sheet("ca-02")
    assert s["pathway"]["day"] == 3
    assert not any("warfarin" in x["drug"].lower() for x in s["lines"])
    assert s["assessment"]["stepDown"]["met"] is True
    assert s["homeMedsOutside"] == ["Metformin 500mg uống 2 lần/ngày"]


def test_no_pathway_goes_safe_mode(w):
    s = w.sheet("ca-03")
    assert s["status"] == "degraded" and s["mode"] == "manual" and not s["lines"]
    assert "chưa có phác đồ" in s["degradedReason"]


# ------------------------------------------------------------------ duyệt hai vai (dual_sign)
def test_official_only_with_doctor_and_pharmacist(monkeypatch):
    monkeypatch.setenv("CAREPULSE_ORDER_MODE", "dual_sign")
    w2 = WardService()
    s = confirm_all(w2, "ca-01", roles=("doctor_order",))
    assert s["status"] == "draft"
    s = confirm_all(w2, "ca-01")
    assert s["status"] == "official" and s["officialAt"]
    assert all(set(ln["confirm"]) == {"doctor_order", "doctor_drug"} for ln in s["lines"])


def test_nurse_cannot_sign_orders(w):
    lid = w.sheet("ca-01")["lines"][0]["id"]
    with pytest.raises(OrderError) as e:
        w.act("ca-01", "confirm", AS["nurse"], lid)
    assert e.value.status == 403
    with pytest.raises(OrderError) as e:
        w.stat_break_the_glass("ca-01", "Sốc nhiễm khuẩn", AS["nurse"])
    assert e.value.status == 403


def test_doctor_edit_resets_other_roles(monkeypatch):
    monkeypatch.setenv("CAREPULSE_ORDER_MODE", "dual_sign")
    w2 = WardService()
    confirm_all(w2, "ca-01")
    cef = by_drug(w2.sheet("ca-01"), "ceftriaxone")["id"]
    s = w2.act("ca-01", "edit", AS["doctor_order"], cef, changes={"frequency": "1 lần/ngày, truyền 60 phút"}, reason="Truyền chậm hơn")
    ln = line(s, cef)
    assert ln["edited"] and ln["rev"] == 2 and ln["history"][-1]["reason"] == "Truyền chậm hơn"
    assert ln["confirm"] == {"doctor_order": AS["doctor_order"].user_id, "doctor_drug": None}
    assert s["status"] == "draft" and s["wasOfficial"]


def test_only_doctor_order_can_edit(w):
    lid = w.sheet("ca-01")["lines"][0]["id"]
    for role in ("doctor_drug", "nurse"):
        with pytest.raises(OrderError) as e:
            w.act("ca-01", "edit", AS[role], lid, changes={"dose": "1g"}, reason="x")
        assert e.value.status == 403
    with pytest.raises(OrderError):
        w.act("ca-01", "edit", AS["doctor_order"], lid, changes={"dose": "1g"}, reason="  ")  # bắt buộc lý do


def test_same_user_cannot_hold_two_confirmations_on_a_line(w):
    lid = w.sheet("ca-01")["lines"][0]["id"]
    w.act("ca-01", "confirm", Principal("mot-nguoi", "doctor_order"), lid)
    with pytest.raises(OrderError) as e:
        w.act("ca-01", "confirm", Principal("mot-nguoi", "doctor_drug"), lid)
    assert e.value.status == 403
    with pytest.raises(OrderError):
        w.act("ca-01", "comment", Principal("mot-nguoi", "doctor_drug"), lid, text="góp ý cũng là xác nhận")
    assert line(w.sheet("ca-01"), lid)["comments"] == [], "bị từ chối thì không ghi góp ý"


def test_audit_events_record_authenticated_user(w):
    n0 = len(event_store._memory_store)
    lid = w.sheet("ca-01")["lines"][0]["id"]
    w.act("ca-01", "confirm", AS["doctor_drug"], lid)
    assert event_store._memory_store[n0].actor.user_id == AS["doctor_drug"].user_id


def test_pharmacist_comment_confirms_and_keeps_versions(w):
    lid = by_drug(w.sheet("ca-01"), "azithromycin")["id"]
    w.act("ca-01", "comment", AS["doctor_drug"], lid, text="Theo dõi QT")
    s = w.act("ca-01", "comment", AS["doctor_drug"], lid, text="Đã hẹn INR sau 48 giờ")
    ln = line(s, lid)
    assert ln["confirm"]["doctor_drug"] and [c["n"] for c in ln["comments"]] == [1, 2]
    with pytest.raises(OrderError):
        w.act("ca-01", "comment", AS["doctor_order"], lid, text="x")


def test_nurse_comment_is_a_note_not_a_signature(w):
    lid = by_drug(w.sheet("ca-01"), "azithromycin")["id"]
    s = w.act("ca-01", "comment", AS["nurse"], lid, text="Truyền sau ceftriaxone, cách 30 phút")
    ln = line(s, lid)
    assert ln["comments"][-1]["role"] == "nurse"
    assert AS["nurse"].user_id not in ln["confirm"].values()


def test_critical_interaction_blocks_and_cannot_be_confirmed(w):
    confirm_all(w, "ca-01")
    cef = by_drug(w.sheet("ca-01"), "ceftriaxone")["id"]
    s = w.act("ca-01", "edit", AS["doctor_order"], cef, changes={"drug": "Levofloxacin 750mg IV"}, reason="Đổi kháng sinh")
    levo, warf = line(s, cef), by_drug(s, "warfarin")
    assert levo["safety"]["status"] == "blocked" and warf["safety"]["status"] == "blocked"
    assert not any(levo["confirm"].values())
    assert any(f["kind"] == "renal" for f in levo["safety"]["findings"])  # eGFR 48 < 50
    for role in ALL:
        with pytest.raises(OrderError):
            w.act("ca-01", "confirm", AS[role], cef)
    s = w.act("ca-01", "remove", AS["doctor_order"], cef, reason="Chống chỉ định với warfarin")
    assert by_drug(s, "warfarin")["safety"]["status"] != "blocked"
    assert s["status"] != "official", "dòng đổi kết quả soát phải được xác nhận lại"


def test_manual_orders_in_safe_mode_still_checked(w):
    s = w.act("ca-03", "add", AS["doctor_order"], fields={"kind": "drug", "drug": "Ciprofloxacin 400mg IV", "reason": "Đợt cấp nhiễm khuẩn"})
    ln = s["lines"][-1]
    assert ln["origin"] == "doctor" and ln["confirm"]["doctor_order"] is None  # bị chặn → không ai xác nhận
    assert ln["safety"]["status"] == "blocked"  # ciprofloxacin + theophylline (CRITICAL)
    s = w.act("ca-03", "edit", AS["doctor_order"], ln["id"], changes={"drug": "Ceftriaxone 1g IV"}, reason="Tránh tương tác theophylline")
    assert line(s, ln["id"])["safety"]["status"] != "blocked" and line(s, ln["id"])["confirm"]["doctor_order"]


# ------------------------------------------------------------------ kế hoạch điều dưỡng
def test_careplan_locked_until_official(w, hermetic_nurse_rag):
    cp = w.careplan("ca-01")
    assert cp["locked"] and cp["suggestions"] is None
    with pytest.raises(OrderError):
        w.save_plan("ca-01", AS["nurse"], {"diagnoses": []})
    confirm_all(w, "ca-01")
    cp = w.careplan("ca-01")
    assert not cp["locked"] and cp["suggestions"]["diagnoses"]
    assert cp["suggestions"]["diagnoses"][0]["code"] in {"00031", "00032", "00030"}  # hô hấp trước
    assert cp["suggestions"]["fromOrders"], "ghi chú thực hiện từ y lệnh (dị ứng chéo, thuốc nguy cơ cao)"


def test_order_required_items_become_requests_and_relock(monkeypatch, hermetic_nurse_rag):
    monkeypatch.setenv("CAREPULSE_ORDER_MODE", "dual_sign")
    w2 = WardService(cases=WARD_CASES)
    confirm_all(w2, "ca-01")
    d = w2.careplan("ca-01")["suggestions"]["diagnoses"][0]
    plan = {"diagnoses": [{"id": d["id"], "noc": [{"code": n["code"], "target": 4, "time": "24 giờ"} for n in d["noc"]],
                           "nic": [{"code": n["code"], "acts": n["activities"] + ["Cho thở oxy 2 lít/phút"]} for n in d["nic"]]}],
            "custom": ["Hướng dẫn người nhà nhận biết dấu hiệu chảy máu", "Truyền dịch nếu sốt cao"], "reviewed": True}
    with pytest.raises(OrderError):
        w2.save_plan("ca-01", AS["doctor_order"], plan)  # bác sĩ chỉ xem, góp ý
    r = w2.save_plan("ca-01", AS["nurse"], plan)
    assert set(r["moved"]) == {"Cho thở oxy 2 lít/phút", "Truyền dịch nếu sốt cao"}
    assert r["plan"]["custom"] == ["Hướng dẫn người nhà nhận biết dấu hiệu chảy máu"]
    acts = [a["text"] for n in r["plan"]["diagnoses"][0]["nic"] for a in n["acts"]]
    assert "Cho thở oxy 2 lít/phút" not in acts  # hoạt động có sẵn trong thư viện thì giữ, hoạt động tự viết cần y lệnh thì chuyển
    s = w2.resolve_request("ca-01", "R1", AS["doctor_order"], True)
    assert s["lines"][-1]["origin"] == "nurse_request" and s["status"] == "draft"
    assert w2.careplan("ca-01")["locked"], "y lệnh đổi sau khi chốt → kế hoạch khóa"


def test_unknown_nanda_rejected(w, hermetic_nurse_rag):
    confirm_all(w, "ca-01")
    r = w.save_plan("ca-01", AS["nurse"], {"diagnoses": [{"id": "khong-co", "noc": [], "nic": []}]})
    assert r["plan"]["diagnoses"] == []


# ------------------------------------------------------------------ an toàn dữ liệu
def test_events_carry_no_free_text(w):
    n0 = len(event_store._memory_store)
    lid = w.sheet("ca-01")["lines"][0]["id"]
    w.act("ca-01", "comment", AS["nurse"], lid, text="GOPY-BI-MAT truyền chậm")
    w.act("ca-01", "edit", AS["doctor_order"], lid, changes={"dose": "1g"}, reason="LYDO-BI-MAT")
    dumped = json.dumps([e.model_dump(mode="json") for e in event_store._memory_store[n0:]], ensure_ascii=False)
    assert "GOPY-BI-MAT" not in dumped and "LYDO-BI-MAT" not in dumped and "1g" not in dumped


def test_free_text_is_scrubbed(w):
    lid = w.sheet("ca-01")["lines"][0]["id"]
    s = w.act("ca-01", "comment", AS["nurse"], lid, text="Đã báo người nhà, số 0912345678")
    assert "0912345678" not in line(s, lid)["comments"][-1]["text"]


def test_fhir_export_only_when_official(w):
    with pytest.raises(OrderError):
        w.export_fhir("ca-01", AS["doctor_order"])
    confirm_all(w, "ca-01")
    b = w.export_fhir("ca-01", AS["doctor_order"])
    kinds = [e["resource"]["resourceType"] for e in b["entry"]]
    assert kinds.count("MedicationRequest") == 4 and "ServiceRequest" in kinds and kinds[-1] == "Provenance"
    assert all(e["resource"]["status"] == "draft" for e in b["entry"] if e["resource"]["resourceType"].endswith("Request"))


# ------------------------------------------------------------------ API
@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv(SECRET_ENV, TEST_SECRET)
    c = TestClient(app)
    c.post("/api/v1/ward/reset", headers=bearer("nurse"))
    yield c
    c.post("/api/v1/ward/reset", headers=bearer("nurse"))


def bearer(role, user_id=None, secret=TEST_SECRET, ttl=600):
    return make_bearer_headers(role=role, user_id=user_id or AS[role].user_id, secret=secret, ttl=ttl)


def test_api_roundtrip(api, monkeypatch):
    monkeypatch.setenv("CAREPULSE_ORDER_MODE", "dual_sign")
    c = api
    c.post("/api/v1/ward/reset", headers=bearer("nurse"))
    ids = [p["id"] for p in c.get("/api/v1/ward/patients", headers=bearer("nurse")).json()]
    assert ids == [case["id"] for case in load_cases()]
    lid = c.get("/api/v1/ward/patients/ca-01/orders", headers=bearer("nurse")).json()["lines"][0]["id"]
    r = c.post(f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/edit", json={"changes": {"dose": "1g"}, "reason": "x"}, headers=bearer("nurse"))
    assert r.status_code == 403
    assert c.post(f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/confirm", json={}, headers=bearer("nurse")).status_code == 403
    r = c.post(f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/confirm", json={}, headers=bearer("doctor_drug"))
    assert r.status_code == 200 and r.json()["lines"][0]["confirm"]["doctor_drug"] == AS["doctor_drug"].user_id
    assert c.get("/api/v1/ward/patients/ca-01/orders/export/fhir", headers=bearer("doctor_order")).status_code == 400
    assert c.post("/api/v1/ward/classify", json={"text": "Tiêm insulin trước ăn"}, headers=bearer("nurse")).json()["authority"] == "ORDER_REQUIRED"
    assert c.post("/api/v1/ward/classify", json={"text": "Vỗ rung lồng ngực"}, headers=bearer("nurse")).json()["authority"] == "AUTONOMOUS"
    assert c.get("/api/v1/ward/patients/khong-co", headers=bearer("nurse")).status_code == 404


def test_api_rejects_missing_forged_or_expired_token(api):
    lid = api.get("/api/v1/ward/patients/ca-01/orders", headers=bearer("nurse")).json()["lines"][0]["id"]
    url = f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/confirm"
    assert api.post(url, json={}).status_code == 401
    assert api.get("/api/v1/ward/patients").status_code == 401
    assert api.post("/api/v1/ward/reset").status_code == 401
    assert api.post(url, json={}, headers=bearer("doctor_drug", secret="ky-gia-" + "y" * 32)).status_code == 401
    assert api.post(url, json={}, headers=bearer("doctor_drug", ttl=-1)).status_code == 401
    assert api.post(url, json={}, headers={"Authorization": "Bearer khong.hop-le"}).status_code == 401


def test_api_role_comes_from_token_not_body(api):
    lid = api.get("/api/v1/ward/patients/ca-01/orders", headers=bearer("nurse")).json()["lines"][0]["id"]
    r = api.post(f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/edit",
                 json={"role": "doctor_order", "changes": {"dose": "1g"}, "reason": "x"}, headers=bearer("nurse"))
    assert r.status_code == 403, "vai trong body bị bỏ qua, chỉ tin vai trong token"


def test_api_one_user_cannot_confirm_as_two_roles(api):
    lid = api.get("/api/v1/ward/patients/ca-01/orders", headers=bearer("nurse")).json()["lines"][0]["id"]
    url = f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/confirm"
    assert api.post(url, json={}, headers=bearer("doctor_order", user_id="mot-nguoi")).status_code == 200
    r = api.post(url, json={}, headers=bearer("doctor_drug", user_id="mot-nguoi"))
    assert r.status_code == 403
    assert api.post(url, json={}, headers=bearer("doctor_drug")).status_code == 200


# ------------------------------------------------------------------ chatbox + ngữ cảnh ca
def _chat(c, message, case_id=None):
    r = c.post("/api/v1/nurse/chat", json={"message": message, "caseId": case_id})
    assert r.status_code == 200, r.text
    evs = [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]
    return next(e["value"] for e in evs if e["type"] == "CUSTOM" and e["name"] == "answer")


CASE_ROUTES = {
    "Soạn y lệnh nháp": "case_orders",
    "Soát an toàn thuốc": "case_safety",
    "Lập kế hoạch chăm sóc": "case_plan",
    "Ghi phiếu chăm sóc": "case_note",
    "Đánh giá phân tầng điều trị và chẩn đoán ca này": "case_diagnosis",
    "Rửa tay bao lâu là đủ?": "lookup",
}


def test_chat_with_case_context_routes_to_ward_tools(api, route_chat):
    c = api
    route_chat(CASE_ROUTES)
    n0 = len(event_store._memory_store)
    a = _chat(c, "Soạn y lệnh nháp", "ca-01")
    assert a["kind"] == "case" and a["view"] == "orders" and a["caseId"] == "ca-01" and a["module"] == 3
    s = _chat(c, "Soát an toàn thuốc", "ca-01")
    assert s["view"] == "safety" and any(f["kind"] == "allergy" for f in s["findings"]) and s["sources"]
    assert _chat(c, "Lập kế hoạch chăm sóc", "ca-01")["view"] == "plan"
    diag = _chat(c, "Đánh giá phân tầng điều trị và chẩn đoán ca này", "ca-01")
    assert diag["kind"] == "case" and diag["view"] == "diagnosis" and diag["caseId"] == "ca-01"
    assert "disposition" in diag and "prerequisite_orders" in diag
    note = _chat(c, "Ghi phiếu chăm sóc", "ca-01")
    assert "09/BV-01" in note["note"]["form"]["code"] and "TT 32/2023" in note["note"]["form"]["code"] and "THEO DÕI DIỄN BIẾN" in note["text"]
    assert "NB dị ứng Penicillin" in note["note"]["rows"][0]["follow"]
    # không gắn ca: vẫn là chatbox tra cứu như cũ
    assert _chat(c, "Rửa tay bao lâu là đủ?")["kind"] == "lookup"
    assert _chat(c, "Soạn y lệnh nháp")["kind"] == "clarify", "chức năng theo ca không được chọn khi chưa gắn ca"
    # nhật ký chat không ghi mã ca
    chat_events = [e for e in event_store._memory_store[n0:] if e.event_type == "nurse_assistant.query_answered"]
    assert chat_events and all("ca-01" not in json.dumps(e.payload, ensure_ascii=False) for e in chat_events)
    assert c.post("/api/v1/nurse/chat", json={"message": "Tóm tắt ca", "caseId": "khong-co"}).status_code == 404


def test_care_note_lists_official_orders_only(w):
    from core.clinical_domains.nursing.ward.note import care_note
    draft = care_note(w.case("ca-01"), w.sheets["ca-01"], None)
    assert any("chưa chính thức" in x for x in draft["rows"][0]["do"])
    confirm_all(w, "ca-01")
    done = care_note(w.case("ca-01"), w.sheets["ca-01"], None)
    assert any(x.startswith("+ Ceftriaxone") for x in done["rows"][0]["do"])


# ------------------------------------------------------------------ lịch sử thao tác theo ca (F10) + nguồn (F9)
def test_activity_per_case_codes_only(api):
    c, h = api, bearer("nurse")
    assert c.post("/api/v1/ward/patients/ca-01/viewed", headers=h).status_code == 200
    lid = c.get("/api/v1/ward/patients/ca-01/orders", headers=h).json()["lines"][0]["id"]
    c.post(f"/api/v1/ward/patients/ca-01/orders/lines/{lid}/comment", json={"text": "GOPY-RIENG-TU truyền chậm"}, headers=h)
    evs = c.get("/api/v1/ward/patients/ca-01/activity", headers=h).json()
    types = [e["type"] for e in evs]
    assert types.index("order_line.commented") < types.index("case_record.viewed"), "mới nhất trước"
    assert all("caseId" not in e["payload"] for e in evs)
    assert "GOPY-RIENG-TU" not in json.dumps(evs, ensure_ascii=False)
    other = c.get("/api/v1/ward/patients/ca-02/activity", headers=h).json()
    assert all(e["id"] not in {x["id"] for x in evs} for e in other), "lịch sử tách theo ca"
    assert c.get("/api/v1/ward/patients/khong-co/activity", headers=h).status_code == 404
    c.post("/api/v1/ward/reset", headers=h)
    assert c.get("/api/v1/ward/patients/ca-01/activity", headers=h).json()[0]["type"] == "case.demo_reset"


def test_note_endpoint_and_safe_mode_cases(api):
    c, h = api, bearer("nurse")
    r = c.get("/api/v1/ward/patients/ca-01/note", headers=h).json()
    assert r["note"]["form"]["code"] and r["note"]["rows"]
    s1 = c.get("/api/v1/ward/patients/ca-01/orders", headers=h).json()
    assert s1["mode"] == "manual" and len(s1["lines"]) == 2, "ca có y lệnh trong hồ sơ → nạp đúng các dòng đó"
    assert all(ln["origin"] == "doctor" and ln["confirm"]["doctor_order"] for ln in s1["lines"])
    s4 = c.get("/api/v1/ward/patients/ca-04/orders", headers=h).json()
    assert s4["mode"] == "manual" and not s4["lines"], "Z96.6 chưa có phác đồ → AI không soạn nháp"


def test_patients_full_names_for_clinicians_and_zero_phi_for_ai(api):
    import json as _json
    from core.agents.blackboard import EncounterBlackboard
    from core.agents.pipeline import SanitizationInterceptor
    from core.clinical_domains.nursing.ward.cases import SEED_FILE

    c, h = api, bearer("nurse")
    seed = _json.loads(SEED_FILE.read_text(encoding="utf-8"))
    names = [p["full_name"] for p in seed["patients"] if p.get("full_name")]
    expected = sorted(e["ward_case_id"] for p in seed["patients"] for e in p["encounters"] if e.get("ward_case_id") and e["encounter_type"] == "inpatient")
    lst = c.get("/api/v1/ward/patients", headers=h).json()
    assert [x["id"] for x in lst] == expected
    blob = _json.dumps([lst] + [c.get(f"/api/v1/ward/patients/{x['id']}", headers=h).json() for x in lst], ensure_ascii=False)
    assert any(n in blob for n in names), "bác sĩ/điều dưỡng trên sản phẩm phải thấy rõ họ tên người bệnh"
    ca4 = next(x for x in lst if x["id"] == "ca-04")
    assert ca4["diagnoses"][0]["known"] is False and ca4["diagnoses"][0]["title"]

    # Ranh giới AI (Zero-PHI): thông tin nhạy cảm bị khóa & khử trước khi Agent xử lý
    bb = EncounterBlackboard(
        patient_name="Nguyễn Văn An",
        chief_complaint="Bệnh nhân Nguyễn Văn An SĐT 0912345678 CCCD 079090001234 sốt cao",
        proposed_orders=[{"thuoc": "Paracetamol cho Nguyễn Văn An"}],
        metadata={"phone": "0912345678", "cccd": "079090001234", "address": "123 Lê Lợi"},
    )
    SanitizationInterceptor().before_process(None, bb)
    assert bb.patient_name == "Bệnh nhân ẩn danh"
    assert "0912345678" not in bb.chief_complaint and "079090001234" not in bb.chief_complaint
    assert "Nguyễn Văn An" not in bb.chief_complaint
    assert "Nguyễn Văn An" not in bb.proposed_orders[0]["thuoc"]
    assert not any(k in bb.metadata for k in ("phone", "cccd", "address"))


def test_document_has_provenance_fields():
    c = TestClient(app)
    d = c.get("/api/v1/nurse/documents/GL-KSNK-01").json()
    refs = d["provenance"]["references"]
    assert refs and all({"license", "url", "checked"} <= set(r) for r in refs)
    assert any(r["url"] for r in refs), "nguồn công khai có link"
