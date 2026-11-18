import pytest
from core.clinical_domains.nursing.order_checker import NurseOrderChecker

@pytest.fixture
def checker():
    return NurseOrderChecker()

def test_high_alert_warfarin_detection(checker):
    order = {"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "uống"}
    warnings = checker.check_order(order)
    high_alert = [w for w in warnings if w["tieu_chi_id"] == "tc008"]
    assert len(high_alert) == 1
    assert "NGUY CƠ CAO" in high_alert[0]["noi_dung"]
    assert "Double Check" in high_alert[0]["noi_dung"]

def test_lasa_ceftriaxone_detection(checker):
    order = {"thuoc": "Ceftriaxone 1g", "lieu": "1g", "duong_dung": "tiêm tĩnh mạch"}
    warnings = checker.check_order(order)
    lasa = [w for w in warnings if w["tieu_chi_id"] == "tc010"]
    assert len(lasa) == 1
    assert "DỄ NHẦM LẪN" in lasa[0]["noi_dung"]
    assert "cefazolin" in lasa[0]["cap_nham"].lower()

def test_missing_infusion_rate(checker):
    order = {"thuoc": "Natri clorid 0.9% 500ml", "lieu": "500ml", "duong_dung": "truyền tĩnh mạch"}
    warnings = checker.check_order(order)
    rate_warning = [w for w in warnings if w["tieu_chi_id"] == "tc006"]
    assert len(rate_warning) == 1
    assert "tốc độ truyền" in rate_warning[0]["noi_dung"]

def test_kcl_concentrated_warning(checker):
    order = {"thuoc": "Kali clorid 10% 10ml", "lieu": "1 ống", "duong_dung": "tiêm truyền tĩnh mạch"}
    warnings = checker.check_order(order)
    kcl_warning = [w for w in warnings if w["tieu_chi_id"] == "tc009"]
    assert len(kcl_warning) == 1
    assert "TUYỆT ĐỐI KHÔNG tiêm trực tiếp" in kcl_warning[0]["noi_dung"]

