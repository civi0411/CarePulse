"""Kiểm thử bảng tra danh mục BHYT bằng tệp JSON giả cùng cấu trúc bản chuyển chữ của Datalab.

Tên hoạt chất là tên thật để kiểm việc khớp với drugs.py; số thứ tự, đường dùng, ghi chú là dữ liệu giữ chỗ.
"""
import json

from core.clinical_domains.pharmacy.rag import bhyt


def _table(html: str, page: int) -> dict:
    return {"block_type": "Table", "page": page, "html": f"<table>{html}</table>"}


SAMPLE = {"children": [{"children": [
    _table("<tr><td>STT</td><td>Tên hoạt chất</td><td>Đường dùng</td><td>Hạng bệnh viện</td><td>Ghi chú</td></tr>"
           "<tr><td colspan='8'><b>6.2.1. Thuốc nhóm beta-lactam</b></td></tr>"
           "<tr><td rowspan='2'>1</td><td rowspan='2'>Amoxicilin + acid clavulanic</td><td>Tiêm</td>"
           "<td>+</td><td>+</td><td>+</td><td></td><td></td></tr>"
           "<tr><td>Uống</td><td>+</td><td>+</td><td>+</td><td>+</td><td></td></tr>"
           "<tr><td>2</td><td>Ceftriaxon</td><td>Tiêm</td><td>+</td><td>+</td><td>+</td><td></td>"
           "<td>Ghi chú giữ chỗ về điều kiện thanh toán.</td></tr>", page=21),
    # trang sau: dòng 7 ô (mất một cột hạng), dòng có ô gộp dọc tràn từ dòng trên, thuốc phối hợp lạ
    _table("<tr><td>3</td><td>Paracetamol + chlorpheniramin</td><td>Uống</td><td>+</td><td>+</td><td>+</td><td></td></tr>"
           "<tr><td>4</td><td>Methyl prednisolon</td><td>Tiêm,<br>uống</td><td>+</td><td>+</td><td>+</td><td></td>"
           "<td rowspan='2'></td></tr>"
           "<tr><td>5</td><td>Levofloxacin</td><td>Uống, nhỏ<br>mắt</td><td>+</td><td>+</td><td>+</td><td></td><td></td></tr>",
           page=22),
]}]}


def _build(tmp_path, monkeypatch):
    path = tmp_path / "ocr.json"
    path.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(bhyt, "EXPECTED", 5)
    return bhyt.build(path)


def test_build_groups_routes_by_stt_and_flags_conditions(tmp_path, monkeypatch):
    t = _build(tmp_path, monkeypatch)
    assert t["count"] == 5 and t["missing_stt"] == []
    amox, ceftri, para, mp, levo = t["rows"]
    assert [r["route"] for r in amox["routes"]] == ["Tiêm", "Uống"] and amox["group"].startswith("6.2.1.")
    assert amox["routes"][1]["tiers"] == [True, True, True, True] and not amox["has_condition"]
    assert ceftri["has_condition"] and ceftri["page"] == 22          # trang bản gốc đếm từ 1
    assert para["tier_uncertain"] and para["routes"][0]["tiers"] is None   # dòng 7 ô
    assert mp["routes"][0]["route"] == "Tiêm, uống"                  # <br> thành dấu cách
    assert levo["routes"][0]["route"] == "Uống, nhỏ mắt"             # không bị ô gộp tràn làm mất dòng


def test_drug_keys_respect_combination_parts(tmp_path, monkeypatch):
    rows = {r["stt"]: r for r in _build(tmp_path, monkeypatch)["rows"]}
    assert rows[1]["drug_keys"] == ["amoxicillin-clavulanate"]
    assert rows[3]["drug_keys"] == []                 # phối hợp với chất lạ: không nhận nhầm thành paracetamol
    assert rows[4]["drug_keys"] == ["methylprednisolone"]


def test_lookup_by_key_by_name_and_not_found(tmp_path, monkeypatch):
    table = _build(tmp_path, monkeypatch)
    res = bhyt.lookup(["ceftriaxone", "warfarin"], "Ceftriaxon, levofloxacin có được BHYT thanh toán không?", table)
    assert [r["stt"] for r in res["rows"]] == [2, 5]
    assert [d["key"] for d in res["not_found"]] == ["warfarin"]
    assert "condition_text" not in json.dumps(res) and "Ghi chú giữ chỗ" not in json.dumps(res)


def test_wants_bhyt_only_for_insurance_questions():
    assert bhyt.wants_bhyt("Thuốc này có được BHYT chi trả không?")
    assert bhyt.wants_bhyt("điều kiện thanh toán") and not bhyt.wants_bhyt("Liều ceftriaxon khi suy thận?")


def test_bhyt_facts_link_each_row_to_its_page():
    """Mỗi thuốc trong danh mục BHYT trích nguồn tới đúng trang của bản lưu; chưa có bản lưu thì về link tải PDF gốc."""
    from core.clinical_domains.pharmacy.chat import assistant
    insured = {"source_id": "S-BHYT", "pdf_url": "https://example.test/download", "license": "x", "not_found": [],
               "view_url": "/api/v1/pharmacist/chat/docs/x.pdf",
               "rows": [{"stt": 1, "name": "Thuốc X", "page": 7, "routes": [{"route": "Tiêm"}], "has_condition": False}]}
    assert assistant._bhyt_facts(insured)[0]["url"] == "/api/v1/pharmacist/chat/docs/x.pdf#page=7"
    assert assistant._bhyt_facts({**insured, "view_url": None})[0]["url"] == "https://example.test/download"
