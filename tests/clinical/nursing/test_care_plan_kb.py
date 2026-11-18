"""
Unit Tests for CP03 NANDA-NIC-NOC Care Plan Knowledge Base (core/nursing/care_plan_kb.py).
Xác thực cây cấu trúc dữ liệu quy trình điều dưỡng chuẩn hóa.
"""
import pytest
from core.clinical_domains.nursing.care_plan_kb import care_plan_kb


def test_list_procedures_returns_all_21():
    """Kiểm tra danh mục mục lục có đủ 21 quy trình chăm sóc."""
    procs = care_plan_kb.list_procedures()
    assert len(procs) == 21
    ids = [p["id"] for p in procs]
    assert "qt01" in ids
    assert "qt03" in ids
    assert "qt04" in ids


def test_load_procedure_qt01_copd():
    """Kiểm tra QT01 (Đợt cấp COPD) có 8 chẩn đoán NANDA và cây hành động đầy đủ."""
    data = care_plan_kb.load_procedure("qt01")
    assert data is not None
    assert data["chan_doan_count"] == 8
    assert len(data["chan_doan"]) == 8

    # Kiểm tra chẩn đoán 1: Làm sạch đường thở không hiệu quả (00031)
    cd1 = data["chan_doan"][0]
    assert cd1["ma_nanda"] == "00031"
    assert "Làm sạch đường thở" in cd1["ten_chan_doan"]
    assert len(cd1["muc_tieu"]) > 0

    # Kiểm tra can thiệp NIC và hành động điều dưỡng cụ thể
    mt1 = cd1["muc_tieu"][0]
    assert len(mt1["nhom_can_thiep"]) > 0
    nic1 = mt1["nhom_can_thiep"][0]
    assert len(nic1["hanh_dong"]) > 0
    first_action = nic1["hanh_dong"][0]
    assert "Đặt NB ở tư thế" in first_action["hanh_dong"]
    assert "Đảm bảo thông thoáng" in first_action["ly_do"]


def test_load_procedure_qt03_heart_failure_mi():
    """Kiểm tra QT03 (Suy tim sau NMCT) có 11 chẩn đoán điều dưỡng."""
    data = care_plan_kb.load_procedure("qt03")
    assert data is not None
    assert data["chan_doan_count"] == 11
    assert len(data["chan_doan"]) == 11

    # Kiểm tra chẩn đoán nguy cơ chảy máu do thuốc chống đông (00206)
    bleeding_cd = next((c for c in data["chan_doan"] if c["ma_nanda"] == "00206"), None)
    assert bleeding_cd is not None
    assert "chảy máu" in bleeding_cd["ten_chan_doan"]


def test_load_procedure_qt04_coronary_intervention():
    """Kiểm tra QT04 (Sau can thiệp động mạch vành qua da) có 10 chẩn đoán điều dưỡng."""
    data = care_plan_kb.load_procedure("qt04")
    assert data is not None
    assert data["chan_doan_count"] == 10
    assert len(data["chan_doan"]) == 10


def test_search_chunks_excludes_unverified_ocr():
    """Kiểm tra tìm kiếm chunk không trả về dữ liệu 'nhap_ocr_chua_kiem'."""
    chunks = care_plan_kb.search_chunks(query="phù phổi cấp", limit=5)
    assert len(chunks) > 0
    for ch in chunks:
        assert ch.get("trang_thai") != "nhap_ocr_chua_kiem"
        text = (ch.get("text") or ch.get("noi_dung", "")).lower()
        assert "phù phổi cấp" in text
