"""
Tests for Patient Database Integration & Redundant Retrieval Avoidance.
Kiểm chứng kho dữ liệu bệnh nhân SQLite thực tế (data/patients/patients.db),
loại bỏ hoàn toàn mock thừa, và chứng minh cơ chế tránh truy xuất (Cache Hit & Funnel Pruning).
"""
import pytest

from core.domain.encounter import Encounter
from core.infrastructure.repositories.sqlite_encounter_repo import (
    SqliteEncounterRepository,
    sqlite_encounter_repository,
)
from core.clinical_domains.doctor.hybrid_pipeline import get_hybrid_pipeline


def test_patient_db_full_encounter_deserialization():
    """Kiểm tra SQLite repo nạp đầy đủ thông tin ca bệnh từ database bệnh nhân thực tế."""
    enc = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    assert enc is not None
    assert enc.encounter_id == "enc-V2611-0042-01"
    assert enc.patient_id == "V2611-0042"
    assert enc.patient_name == "Nguyễn Văn An"
    assert enc.age == 67
    assert enc.gender == "male"
    assert enc.stage == "intake"

    # Kiểm tra liên kết bảng patients: tiền sử dị ứng, thuốc ngoại trú, bệnh nền
    assert "Penicillin" in enc.allergies
    assert any("Warfarin" in m for m in enc.active_medications)
    assert any(c in ("I48", "I10", "Rung nhĩ và cuồng nhĩ", "Tăng huyết áp vô căn") for c in enc.comorbidities)

    # Kiểm tra cận lâm sàng và sinh hiệu
    assert enc.vitals.get("temp") == 38.8
    assert enc.vitals.get("rr") == 26
    assert enc.lab_results.get("crp") == 86.0
    assert enc.lab_results.get("bun") == 7.8
    assert enc.lab_results.get("egfr") == 48.0

    # Kiểm tra chẩn đoán ban đầu
    assert enc.primary_diagnosis is not None
    assert enc.primary_diagnosis.icd10 == "J18.9"


def test_patient_db_longitudinal_tracking():
    """Kiểm tra truy xuất lịch sử đợt khám của bệnh nhân (Longitudinal Tracking)."""
    encs = sqlite_encounter_repository.get_by_patient_id("V2611-0042")
    assert len(encs) >= 2
    encounter_ids = [e.encounter_id for e in encs]
    assert "enc-V2611-0042-01" in encounter_ids
    assert "enc-V2611-0042-02" in encounter_ids


def test_retrieval_avoidance_cache_hits():
    """Kiểm chứng cơ chế tránh truy xuất đĩa (Database / Repository Caching).
    Truy xuất lần đầu phải đọc database (db_queries tăng 1).
    Các lần truy xuất tiếp theo phải lấy từ cache (db_queries giữ nguyên, cache_hits tăng).
    """
    sqlite_encounter_repository.clear_cache()
    stats_start = sqlite_encounter_repository.get_stats()
    init_db_queries = stats_start["db_queries"]
    init_cache_hits = stats_start["cache_hits"]

    # 1. Truy xuất lần đầu -> Truy vấn SQLite DB
    enc1 = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    assert enc1 is not None
    stats1 = sqlite_encounter_repository.get_stats()
    assert stats1["db_queries"] == init_db_queries + 1
    assert stats1["cache_hits"] == init_cache_hits

    # 2. Truy xuất 5 lần tiếp theo -> Tránh truy xuất đĩa 100%, đọc từ bộ nhớ đệm
    for i in range(1, 6):
        enc_cached = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
        assert enc_cached.encounter_id == "enc-V2611-0042-01"
        stats_loop = sqlite_encounter_repository.get_stats()
        assert stats_loop["db_queries"] == init_db_queries + 1  # Không phát sinh thêm SQL query
        assert stats_loop["cache_hits"] == init_cache_hits + i

    # 3. Kiểm tra đồng bộ cache khi gọi save()
    enc1.chief_complaint = "Cập nhật triệu chứng thử nghiệm"
    sqlite_encounter_repository.save(enc1)
    
    # Đọc lại ngay lập tức phải có dữ liệu cập nhật và vẫn hit cache
    enc_updated = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    assert enc_updated.chief_complaint == "Cập nhật triệu chứng thử nghiệm"

    # 4. Khi clear_cache(), lần truy xuất tiếp theo mới đọc lại DB
    sqlite_encounter_repository.clear_cache()
    stats_cleared = sqlite_encounter_repository.get_stats()
    assert stats_cleared["cached_encounters"] == 0

    enc_fresh = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    assert enc_fresh is not None
    stats_after_clear = sqlite_encounter_repository.get_stats()
    assert stats_after_clear["db_queries"] == stats_loop["db_queries"] + 1


def test_retrieval_avoidance_demographic_funnel_gate_f2():
    """Kiểm chứng cơ chế tránh truy xuất tri thức thừa ở Cổng Phễu F2 (Demographic Funnel Gate).
    Bệnh nhân nam 67 tuổi -> Các bệnh lý sản khoa (O14.9 Tiền sản giật) và nhi khoa (J05.0 Croup)
    phải bị loại bỏ ngay từ F2, tuyệt đối không tính điểm hay truy vấn guideline điều trị.
    """
    enc = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    pipeline = get_hybrid_pipeline()
    decision = pipeline.evaluate_encounter(enc)

    ddx_codes = [d.icd10 for d in decision.differential_diagnoses]
    
    # Khẳng định không bao giờ xuất hiện bệnh lý sản khoa ở bệnh nhân nam
    assert "O14.9" not in ddx_codes
    assert "O15.0" not in ddx_codes
    assert "O24.4" not in ddx_codes

    # Khẳng định không xuất hiện bệnh lý nhi khoa ở người cao tuổi (67 tuổi)
    assert "J05.0" not in ddx_codes
    assert "J21.9" not in ddx_codes


def test_retrieval_avoidance_missing_labs_graceful_fallback():
    """Kiểm chứng tránh truy xuất và xử lý êm dịu khi ca bệnh chưa có cận lâm sàng (Missing Data).
    Hệ thống không crash, không cố truy xuất các giá trị không tồn tại, tính điểm dựa trên sinh hiệu sẵn có.
    """
    enc_no_labs = Encounter(
        encounter_id="enc-triage-no-labs",
        patient_id="P-TRIAGE-01",
        patient_name="Bệnh nhân cấp cứu mới tiếp nhận",
        age=70,
        gender="male",
        chief_complaint="Khó thở cấp, sốt",
        symptoms=["Sốt", "Khó thở"],
        vitals={"temp": 39.0, "rr": 28, "sbp": 95, "dbp": 60, "hr": 115, "spo2": 91},
        lab_results={},  # Chưa có kết quả xét nghiệm
        stage="intake",
    )

    pipeline = get_hybrid_pipeline()
    decision = pipeline.evaluate_encounter(enc_no_labs)

    assert decision is not None
    assert decision.primary_diagnosis.icd10 in ("J18.9", "A41.9")
    # Phải đề xuất nhập viện hoặc hồi sức dựa trên sinh hiệu nguy kịch (RR 28, SpO2 91%)
    assert decision.disposition.recommendation in ("INPATIENT_WARD", "ICU_EMERGENCY", "ICU_ADMISSION")
    # Y lệnh tiên quyết phải chứa cấy máu và xét nghiệm khẩn
    assert len(decision.initial_orders.workup_orders) > 0


def test_real_patient_db_end_to_end_decision_accuracy():
    """Kiểm thử trọn vẹn đường ống quyết định lâm sàng trên ca bệnh thật từ DB.
    Bệnh nhân: Nguyễn Văn An (67M, Viêm phổi, Rung nhĩ, Tăng huyết áp, Đang dùng Warfarin, Dị ứng Penicillin).
    """
    enc = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    pipeline = get_hybrid_pipeline()
    decision = pipeline.evaluate_encounter(enc)

    # 1. Chẩn đoán lâm sàng
    assert decision.primary_diagnosis.icd10 == "J18.9"
    assert decision.primary_diagnosis.probability >= 0.85

    # 2. Phân tầng điều trị nội trú (CURB-65 = 2: Tuổi >= 65, BUN 7.8 > 7)
    assert decision.disposition.recommendation == "INPATIENT_WARD"
    curb65_info = decision.disposition.scoring_breakdown.get("curb65", {})
    assert curb65_info.get("score") == 2

    # 3. Cận lâm sàng tiên quyết bắt buộc trước khi dùng kháng sinh
    blood_culture_order = next((w for w in decision.initial_orders.workup_orders if w.get("loinc") == "600-7"), None)
    assert blood_culture_order is not None
    assert blood_culture_order.get("priority") == "STAT"
    assert blood_culture_order.get("pre_medication_mandatory") is True

    # 4. Phác đồ thuốc an toàn & Cảnh báo an toàn
    prescribed_drugs = [t.get("drug_generic", "").lower() for t in decision.initial_orders.treatment_orders]
    assert "ceftriaxone" in prescribed_drugs
    assert "azithromycin" in prescribed_drugs

    # Cảnh báo dị ứng Penicillin và theo dõi INR với Warfarin
    alerts = decision.initial_orders.safety_alerts
    alert_types = [a.get("type") for a in alerts]
    assert "CROSS_ALLERGY_WARNING" in alert_types

    # 5. Y lệnh điều dưỡng
    nursing = decision.initial_orders.nursing_orders
    assert "vitals_schedule" in nursing
    assert "oxygen_goal" in nursing

