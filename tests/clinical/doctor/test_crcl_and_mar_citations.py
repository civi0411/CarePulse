"""
Unit tests for Cockcroft-Gault CrCl calculation and Nursing Task Regulatory Citations.
"""
from core.clinical_domains.doctor.scoring import calculate_cockcroft_gault_crcl
from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
from core.domain.encounter import Encounter, ClinicalOrder


def test_cockcroft_gault_crcl_normal_male():
    """Kiểm tra tính CrCl cho nam giới 50 tuổi, 70kg, Creatinine 88.4 µmol/L (1.0 mg/dL)."""
    res = calculate_cockcroft_gault_crcl(
        creatinine_umol_l=88.4,
        age=50,
        weight_kg=70.0,
        is_male=True,
    )
    assert res["is_valid"] is True
    # CrCl = (140 - 50) * 70 / 72 = 87.5 mL/min
    assert 85.0 <= res["crcl"] <= 90.0
    assert res["is_renal_impaired"] is False
    assert res["requires_dose_adjustment"] is False


def test_cockcroft_gault_crcl_impaired_female_obese():
    """Kiểm tra tính CrCl cho nữ giới 75 tuổi, béo phì (90kg, cao 155cm), Creatinine 160 µmol/L."""
    res = calculate_cockcroft_gault_crcl(
        creatinine_umol_l=160.0,
        age=75,
        weight_kg=90.0,
        is_male=False,
        height_cm=155.0,
    )
    assert res["is_valid"] is True
    assert res["crcl"] < 50.0
    assert res["is_renal_impaired"] is True
    assert res["requires_dose_adjustment"] is True
    assert res["ibw_kg"] is not None
    # Cân nặng dùng để tính phải được hiệu chỉnh theo ABW vì thực tế 90kg > 1.2 * IBW
    assert res["weight_used_kg"] < 90.0


def test_nursing_task_regulatory_citations_attached():
    """Kiểm tra các nhiệm vụ điều dưỡng MAR 24h đều gắn kèm trích dẫn quy chuẩn pháp quy."""
    scheduler = NursingTaskScheduler()
    orders = [
        ClinicalOrder(
            id="ord-01",
            item_name="Ceftriaxone 1g",
            dose="1g",
            route="IV",
            frequency="q24h",
            status="active",
            order_type="medication",
        ),
        ClinicalOrder(
            id="ord-02",
            item_name="Warfarin 2mg",
            dose="2mg",
            route="PO",
            frequency="18:00",
            status="active",
            order_type="medication",
        ),
    ]
    enc = Encounter(
        encounter_id="enc-mar-reg",
        patient_id="p-mar",
        patient_name="Phạm Văn D",
        age=60,
        gender="male",
        orders=orders,
        bedside_devices=[{"device_type": "cvc", "device_name": "Catheter tĩnh mạch trung tâm 3 nòng"}],
    )

    tasks = scheduler.schedule_tasks(enc)
    assert len(tasks) >= 4

    # Tất cả các task đều có trích dẫn quy chuẩn pháp quy
    for t in tasks:
        assert len(t.regulatory_citations) >= 1
        assert any("TT-31-2021-BYT" in c for c in t.regulatory_citations)

    # Thuốc High-Alert (Warfarin) có trích dẫn JCI IPSG 3 và đối kiểm 2 điều dưỡng
    warfarin_task = next(t for t in tasks if "Warfarin" in t.title)
    assert warfarin_task.requires_double_check is True
    assert any("JCI-IPSG-3" in c for c in warfarin_task.regulatory_citations)
    assert any("QD-5631-BYT" in c for c in warfarin_task.regulatory_citations)

    # Chăm sóc CVC có trích dẫn JCI IPSG 5 (Kiểm soát nhiễm khuẩn)
    cvc_task = next(t for t in tasks if "CVC" in t.title)
    assert any("JCI-IPSG-5" in c for c in cvc_task.regulatory_citations)

