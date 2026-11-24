"""
Unit & Integration Tests for ClinicalTurnEngine (v4.1).
Kiểm tra toàn diện 4 cơ chế CLS và 4 quy tắc kỹ thuật:
- Rule 1: Tách bạch Certainty (WORKING, CONFIRMED, PIVOTED) & Order Intent (EMPIRICAL, TARGETED, RESCUE)
- Rule 2: cls_decision_gates được khai báo và đọc từ Disease Card YAML
- Rule 3: Phân cấp quyền phản ứng Tier A vs Tier C (Tier C -> PENDING_CLINICIAN_CONFIRM)
- Rule 4: Cơ chế Rút lại / Đính chính (Retraction) với Selective Stale Invalidation
- 4 Cơ chế Lâm sàng: Confirm/Pivot, Safety Brake, Empirical->Targeted, Trajectory
"""
import pytest
from core.agents.turn_engine import (
    CLSEvent,
    ClinicalTurnEngine,
    DiagnosisDiff,
    OrderDiffItem,
)
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    DiagnosisEntry,
    Encounter,
    MedicationAdministration,
)


def _build_test_encounter(orders=None, administrations=None, certainty="WORKING") -> Encounter:
    return Encounter(
        encounter_id="enc-cls-001",
        patient_id="pat-001",
        patient_name="Nguyen Van A",
        age=68,
        gender="male",
        primary_diagnosis=ClinicalDiagnosis(
            icd10="J18.9",
            title="Viêm phổi mắc phải cộng đồng",
            is_primary=True,
            certainty=certainty,
        ),
        orders=orders or [],
        medication_administrations=administrations or [],
    )


def test_rule_1_separation_of_certainty_and_order_intent():
    """Rule 1: Tách bạch Trạng thái Chẩn đoán (certainty) và Ý đồ Y lệnh (intent)."""
    diag = DiagnosisEntry(
        icd10="J18.9",
        title="Viêm phổi",
        certainty="WORKING",
        supporting_fact_ids=["FACT-01"],
    )
    assert diag.certainty == "WORKING"
    assert "FACT-01" in diag.supporting_fact_ids

    order = ClinicalOrder(
        item_name="Ceftriaxone 2g",
        intent="EMPIRICAL",
        supporting_fact_ids=["FACT-01"],
    )
    assert order.intent == "EMPIRICAL"
    assert order.supersedes_order_id is None


def test_rule_3_tier_c_ai_model_requires_clinician_confirmation():
    """Rule 3: Tier C (Vision DL X-quang / AI Model) chỉ sinh gợi ý PENDING_CLINICIAN_CONFIRM."""
    engine = ClinicalTurnEngine()
    encounter = _build_test_encounter()

    event = CLSEvent(
        event_id="EVT-AI-01",
        encounter_id="enc-cls-001",
        tier="TIER_C_AI_MODEL",
        modality="imaging",
        code="AI_CXR_FINDING",
        name="AI Phân tích X-quang lồng ngực",
        text_value="Đông đặc thùy dưới phổi phải",
        data_payload={"probability": 0.94, "predicted_finding": "Đông đặc phổi thùy dưới"},
    )

    result = engine.process_cls_event(encounter, event)
    assert result.status == "PENDING_CLINICIAN_CONFIRM"
    assert result.tier == "TIER_C_AI_MODEL"
    assert result.diagnosis_diff is None
    assert len(result.order_diffs) == 0
    assert "Phát hiện AI hỗ trợ" in (result.urgent_toast_alert or "")


def test_rule_4_retraction_invalidates_draft_orders_and_alerts_executed_meds():
    """Rule 4: Retraction dọn dẹp y lệnh nháp và bật toast khẩn nếu đã dùng thuốc trên MAR."""
    engine = ClinicalTurnEngine()
    draft_order = ClinicalOrder(
        id="ord-draft-01",
        item_name="Kalimate 5g",
        dose="1 gói",
        status="draft",
    )
    mar_admin = MedicationAdministration(
        administration_id="mar-01",
        order_id="ord-draft-01",
        item_name="Kalimate 5g",
        dose_given="1 gói",
        status="completed",
    )
    encounter = _build_test_encounter(orders=[draft_order], administrations=[mar_admin])

    event = CLSEvent(
        event_id="EVT-RETRACT-01",
        encounter_id="enc-cls-001",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="k",
        name="Kali máu",
        status="retracted",
        supersedes_fact_id="FACT-K-PREV",
    )

    result = engine.process_cls_event(encounter, event)
    assert result.status == "RETRACTION_PROCESSED"
    assert "ord-draft-01" in result.retracted_draft_order_ids
    assert result.urgent_toast_alert is not None
    assert "thu hồi/đính chính" in result.urgent_toast_alert


def test_mechanism_1_confirm_diagnosis():
    """Cơ chế 1: Khóa chẩn đoán từ WORKING lên CONFIRMED khi X-quang khẳng định đông đặc."""
    engine = ClinicalTurnEngine()
    encounter = _build_test_encounter(certainty="WORKING")

    event = CLSEvent(
        event_id="EVT-XRAY-01",
        encounter_id="enc-cls-001",
        tier="TIER_A_CERTIFIED",
        modality="imaging",
        code="ORD-IMG-CXR",
        name="X-quang ngực thẳng",
        text_value="Hình ảnh đông đặc phế nang thùy dưới phổi phải",
    )

    result = engine.process_cls_event(encounter, event)
    assert result.status == "SUCCESS_COMMITTED"
    assert result.diagnosis_diff is not None
    assert result.diagnosis_diff.action == "CONFIRM"
    assert result.diagnosis_diff.certainty == "CONFIRMED"
    assert result.diagnosis_diff.new_icd10 == "J18.9"


def test_mechanism_1b_pivot_diagnosis_to_perforation_and_surgical_pack():
    """Cơ chế 1b: Lật chẩn đoán sang Thủng tạng rỗng khi X-quang phát hiện liềm hơi dưới hoành."""
    engine = ClinicalTurnEngine()
    encounter = _build_test_encounter(certainty="WORKING")

    event = CLSEvent(
        event_id="EVT-XRAY-PIVOT",
        encounter_id="enc-cls-001",
        tier="TIER_A_CERTIFIED",
        modality="imaging",
        code="ORD-IMG-CXR",
        name="X-quang ngực thẳng / bụng đứng",
        text_value="Thấy hình ảnh liềm hơi dưới vòm hoành hai bên, nghi ngờ thủng tạng rỗng",
    )

    result = engine.process_cls_event(encounter, event)
    assert result.status == "SUCCESS_COMMITTED"
    diff = result.diagnosis_diff
    assert diff is not None
    assert diff.action == "PIVOT"
    assert diff.certainty == "PIVOTED"
    assert diff.new_icd10 == "K26.5"
    assert diff.target_department == "surgery"

    # Kiểm tra y lệnh: hủy phác đồ nội khoa cũ và thêm gói mổ
    discontinued = [o for o in result.order_diffs if o.action == "DISCONTINUE"]
    added_new = [o for o in result.order_diffs if o.action == "ADD_NEW"]
    assert len(discontinued) > 0
    assert len(added_new) > 0
    assert added_new[0].intent == "RESCUE"


def test_mechanism_2_safety_brake_renal_egfr_drop():
    """Cơ chế 2: eGFR giảm < 30 kích hoạt phanh an toàn thận: đình chỉ NSAID, chỉnh liều Levofloxacin."""
    engine = ClinicalTurnEngine()
    med1 = ClinicalOrder(id="ord-01", item_name="Meloxicam 7.5mg", dose="1 viên", status="active")
    med2 = ClinicalOrder(id="ord-02", item_name="Levofloxacin 750mg", dose="1 lọ truyền", status="active")
    encounter = _build_test_encounter(orders=[med1, med2])

    event = CLSEvent(
        event_id="EVT-LAB-EGFR",
        encounter_id="enc-cls-001",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="egfr",
        name="Độ lọc cầu thận eGFR",
        value=24.5,
        unit="mL/min/1.73m2",
    )

    result = engine.process_cls_event(encounter, event)
    assert result.status == "SUCCESS_COMMITTED"
    assert any(a["type"] == "CRITICAL_RENAL_BRAKE" for a in result.safety_alerts)

    discontinue_actions = [o for o in result.order_diffs if o.action == "DISCONTINUE"]
    adjust_actions = [o for o in result.order_diffs if o.action == "ADJUST_DOSE"]

    assert any("Meloxicam" in o.drug_name for o in discontinue_actions)
    assert any("Levofloxacin" in o.drug_name for o in adjust_actions)


def test_mechanism_2b_safety_brake_qtc_prolongation():
    """Cơ chế 2b: ECG QTc > 500ms đình chỉ khẩn cấp Azithromycin / Quinolone."""
    engine = ClinicalTurnEngine()
    med1 = ClinicalOrder(id="ord-01", item_name="Azithromycin 500mg IV", dose="1 lọ", status="active")
    encounter = _build_test_encounter(orders=[med1])

    event = CLSEvent(
        event_id="EVT-ECG-QTC",
        encounter_id="enc-cls-001",
        tier="TIER_A_CERTIFIED",
        modality="functional",
        code="qtc",
        name="Khoảng QTc trên điện tim",
        value=520.0,
        unit="ms",
    )

    result = engine.process_cls_event(encounter, event)
    assert any(a["type"] == "CRITICAL_QTC_PROLONGATION" for a in result.safety_alerts)
    discontinued = [o for o in result.order_diffs if o.action == "DISCONTINUE"]
    assert any("Azithromycin" in o.drug_name for o in discontinued)


def test_mechanism_3_empirical_to_targeted_ast_step_down():
    """Cơ chế 3: Kháng sinh đồ AST vi sinh trả về kích hoạt chuyển đổi sang điều trị đích."""
    engine = ClinicalTurnEngine()
    med1 = ClinicalOrder(
        id="ord-emp-01",
        item_name="Ceftriaxone 2g IV",
        dose="2g",
        status="active",
        intent="EMPIRICAL",
    )
    encounter = _build_test_encounter(orders=[med1])

    event = CLSEvent(
        event_id="EVT-AST-01",
        encounter_id="enc-cls-001",
        tier="TIER_A_CERTIFIED",
        modality="microbiology",
        code="AST_SPUTUM",
        name="Kháng sinh đồ cấy đờm",
        data_payload={
            "organism": "Streptococcus pneumoniae",
            "ast": {"amoxicillin": "S", "ceftriaxone": "S", "azithromycin": "R"},
        },
    )

    result = engine.process_cls_event(encounter, event)
    step_down = [o for o in result.order_diffs if o.action == "STEP_DOWN"]
    assert len(step_down) > 0
    assert step_down[0].intent == "TARGETED"
    assert "Xuống thang" in step_down[0].reason

