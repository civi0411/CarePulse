"""
Wave F Test Suite: Clinical Feedback Loop, Multi-Encounter Continuity & Size Constraint.

Kiểm chứng các năng lực hoàn thiện hệ sinh thái CarePulse trong Wave F:
1. ClinicalFeedbackStore:
   - Thu thập phản hồi thực tế từ các Human Gates (GATE_3, GATE_4, GATE_6, GATE_5).
   - Tính toán tỷ lệ chấp nhận lâm sàng (AI Acceptance Rate) chuẩn xác.
   - Phân tích nguyên nhân chỉnh sửa (Override Reasons) hỗ trợ cải tiến phác đồ.
2. ContinuityEngine:
   - Theo dõi tính liên tục điều trị qua các đợt khám (Longitudinal Continuity).
   - Phát hiện nguy cơ tái nhập viện trong vòng 30 ngày (30-Day Readmission).
   - Truy hồi tiền sử kháng sinh 90 ngày và kế thừa Creatinine nền thực tế.
3. Knowledge Base Size Constraint:
   - Xác thực kích thước thư mục `knowledge/` nghiêm ngặt < 2.0 MB.
"""
from pathlib import Path
import pytest

from core.domain.encounter import Encounter, ClinicalDiagnosis, ClinicalOrder
from core.infrastructure.governance.feedback_loop import (
    ClinicalFeedbackStore,
    ClinicianAction,
)
from core.clinical_domains.doctor.continuity import ContinuityEngine


def test_clinical_feedback_store_and_acceptance_rate():
    """Kiểm tra ghi nhận phản hồi tại Human Gates và tính toán AI Acceptance Rate."""
    store = ClinicalFeedbackStore()

    # Ghi nhận 3 ca Bác sĩ duyệt nguyên bản (ACCEPTED)
    store.record_feedback(
        encounter_id="ENC-01",
        gate_id="GATE_4",
        actor_id="DR-01",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )
    store.record_feedback(
        encounter_id="ENC-02",
        gate_id="GATE_4",
        actor_id="DR-02",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )
    store.record_feedback(
        encounter_id="ENC-03",
        gate_id="GATE_4",
        actor_id="DR-03",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )

    # Ghi nhận 1 ca Bác sĩ điều chỉnh giảm liều do eGFR (MODIFIED)
    store.record_feedback(
        encounter_id="ENC-04",
        gate_id="GATE_4",
        actor_id="DR-01",
        actor_role="doctor",
        action=ClinicianAction.MODIFIED,
        override_reason="Chỉnh giảm liều Cefuroxime do eGFR giảm sâu",
    )

    # 3 / 4 = 75.0%
    rate = store.get_acceptance_rate("GATE_4")
    assert rate == 0.75

    analytics = store.get_analytics_summary()
    assert analytics["total_feedbacks"] == 4
    assert analytics["acceptance_rate"] == 0.75
    assert analytics["actions_breakdown"]["ACCEPTED"] == 3
    assert analytics["actions_breakdown"]["MODIFIED"] == 1
    assert len(analytics["common_override_reasons"]) >= 1
    assert "eGFR" in analytics["common_override_reasons"][0]["reason"]


def test_multi_encounter_continuity_30d_readmission_and_abx():
    """Kiểm tra phát hiện tái nhập viện 30 ngày và truy hồi tiền sử kháng sinh 90 ngày."""
    current_enc = Encounter(
        encounter_id="ENC-CURRENT",
        patient_id="PAT-CHRONIC-01",
        patient_name="Trần Văn D",
        age=68,
        gender="male",
        vitals={"sbp": 130, "hr": 80, "spo2": 95},
        symptoms=["symp-fever", "symp-cough"],
        lab_results={"creatinine": 160.0},  # Đang nghi ngờ AKI
    )

    # Đợt điều trị cách đây 12 ngày
    prior_enc = Encounter(
        encounter_id="ENC-PRIOR-01",
        patient_id="PAT-CHRONIC-01",
        patient_name="Trần Văn D",
        age=68,
        gender="male",
        lab_results={"creatinine": 95.0},  # Creatinine nền thực tế là 95
        orders=[
            ClinicalOrder(
                id="ord-abx-01",
                item_name="Ceftriaxone 1g IV",
                order_type="medication",
                intent="EMPIRICAL",
                status="active",
            ),
        ],
        # Giả lập ngày xuất viện cách đây 12 ngày
        metadata={"days_since_discharge": 12},
    )
    prior_enc.primary_diagnosis = ClinicalDiagnosis(
        icd10="J18.9",
        title="Viêm phổi",
        condition_name_vi="Viêm phổi mắc phải cộng đồng",
        status="active",
    )

    insights = ContinuityEngine.analyze_longitudinal_continuity(
        current_encounter=current_enc,
        prior_encounters=[prior_enc],
    )

    # 1. Phát hiện tái nhập viện 30 ngày
    assert insights.is_30d_readmission is True
    assert any("TÁI NHẬP VIỆN TRONG 30 NGÀY" in w for w in insights.continuity_warnings)

    # 2. Truy hồi tiền sử kháng sinh
    assert len(insights.prior_antibiotics_90d) > 0
    assert any("Ceftriaxone" in ab for ab in insights.prior_antibiotics_90d)
    assert any("TIỀN SỬ KHÁNG SINH" in w for w in insights.continuity_warnings)

    # 3. Kế thừa Creatinine nền 95.0 µmol/L (giúp chẩn đoán chính xác Creatinine tăng 160 vs 95 = AKI Stage 1)
    assert insights.inherited_baseline_creatinine == 95.0


def test_knowledge_base_size_constraint():
    """Bất biến hệ thống: Thư mục tri thức knowledge/ phải nhỏ hơn 2.0 MB."""
    k_dir = Path("knowledge")
    assert k_dir.is_dir()

    total_bytes = sum(f.stat().st_size for f in k_dir.rglob("*") if f.is_file())
    total_mb = total_bytes / (1024 * 1024)

    # Đảm bảo < 2.0 MB
    assert total_mb < 2.0, f"Dung lượng knowledge/ vượt ngưỡng: {total_mb:.2f} MB >= 2.0 MB"
