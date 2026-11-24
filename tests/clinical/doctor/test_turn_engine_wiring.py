"""
Tests for ClinicalTurnEngine runtime wiring with ThinAIStore, CLS Triggers, and Pharmacology Reversal.
"""
import pytest
from core.agents.turn_engine import (
    CLSEvent,
    ClinicalTurnEngine,
)
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
)
from core.infrastructure.repositories.thin_ai_store import ThinAIStore


def test_turn_engine_wires_thin_ai_store_on_tier_c():
    """Kiểm tra lưu bản nháp đề xuất AI vào ThinAIStore khi có sự kiện Tier C."""
    store = ThinAIStore(":memory:")
    engine = ClinicalTurnEngine(thin_ai_store=store)

    ec = Encounter(
        encounter_id="enc-tier-c",
        patient_id="pat-01",
        patient_name="Bệnh nhân Tier C",
        age=55,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
    )

    evt = CLSEvent(
        event_id="EVT-AI-CXR-01",
        encounter_id="enc-tier-c",
        tier="TIER_C_AI_MODEL",
        modality="imaging",
        code="FIND_LUNG_CONSOLIDATION_RIGHT",
        name="AI Dự đoán X-quang",
        data_payload={"probability": 0.88, "predicted_finding": "Đông đặc phổi phải"},
    )

    res = engine.process_cls_event(ec, evt)
    assert res.status == "PENDING_CLINICIAN_CONFIRM"

    # Kiểm tra đã lưu proposal trong ThinAIStore
    rows = store._conn.execute(
        "SELECT * FROM ai_proposals WHERE encounter_id=?",
        ("enc-tier-c",),
    ).fetchall()
    assert len(rows) == 1
    assert rows[0]["proposal_type"] == "AI_VISION_TRIAGE"
    assert rows[0]["expires_at"] is None  # Đang nằm viện (inpatient active) -> Không tự xóa sau 24h!

    # Kiểm tra khi xuất viện mới kích hoạt TTL
    store.set_encounter_discharged("enc-tier-c", ttl_hours=48)
    row_discharged = store._conn.execute(
        "SELECT * FROM ai_proposals WHERE encounter_id=?",
        ("enc-tier-c",),
    ).fetchone()
    assert row_discharged["expires_at"] is not None


def test_turn_engine_cls_retraction_marks_thin_ai_proposals_stale():
    """Kiểm tra khi CLS bị đính chính/thu hồi (Retraction), toàn bộ đề xuất PENDING chuyển thành STALE."""
    store = ThinAIStore(":memory:")
    engine = ClinicalTurnEngine(thin_ai_store=store)

    ec = Encounter(
        encounter_id="enc-retract",
        patient_id="pat-retract",
        patient_name="Bệnh nhân Đính chính",
        age=50,
        orders=[
            ClinicalOrder(id="ord-draft-01", item_name="Ceftriaxone 2g IV", status="draft"),
        ],
    )

    # 1. Tạo bản nháp AI PENDING
    store.save_proposal(
        tenant_id="default_hospital",
        encounter_id="enc-retract",
        gate_id="GATE_3",
        proposal_type="AI_VISION_TRIAGE",
        payload={"finding": "Nghi ngờ viêm phổi"},
        is_inpatient_active=True,
    )

    # 2. Sự kiện CLS bị thu hồi (retracted)
    retract_evt = CLSEvent(
        event_id="EVT-RETRACT-01",
        encounter_id="enc-retract",
        tier="TIER_A_CERTIFIED",
        modality="imaging",
        code="RAD-CXR-ERR",
        name="X-quang ngực nhầm phim",
        status="retracted",
        supersedes_fact_id="EVT-ORIG-01",
    )

    res = engine.process_cls_event(ec, retract_evt)
    assert res.status == "RETRACTION_PROCESSED"
    assert "ord-draft-01" in res.retracted_draft_order_ids

    # 3. Kiểm tra đề xuất trong ThinAIStore đã được đánh dấu STALE
    rows = store._conn.execute(
        "SELECT * FROM ai_proposals WHERE encounter_id=?",
        ("enc-retract",),
    ).fetchall()
    assert len(rows) == 1
    assert rows[0]["status"] == "STALE"


def test_turn_engine_wires_thin_ai_store_audit_on_tier_a():
    """Kiểm tra ghi nhận nhật ký kiểm toán Zero-PHI vào ThinAIStore khi xử lý sự kiện Tier A."""
    store = ThinAIStore(":memory:")
    engine = ClinicalTurnEngine(thin_ai_store=store)

    ec = Encounter(
        encounter_id="enc-tier-a",
        patient_id="pat-02",
        patient_name="Bệnh nhân Tier A",
        age=60,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
    )

    evt = CLSEvent(
        event_id="EVT-LIS-KALI-01",
        encounter_id="enc-tier-a",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="K",
        name="Kali máu",
        value=6.2,
    )

    res = engine.process_cls_event(ec, evt)
    assert res.status == "SUCCESS_COMMITTED"
    assert len(res.safety_alerts) > 0

    # Kiểm tra audit event được ghi lại với Zero-PHI SHA-256 hash
    audit_events = store.list_audit_events("default_hospital")
    assert len(audit_events) >= 1
    assert audit_events[0]["actor_role"] == "CLINICAL_CO_PILOT"
    assert audit_events[0]["decision"] == "BLOCKED_BY_SAFETY"


def test_turn_engine_surgical_pivot_warfarin_reversal():
    """Kiểm tra lật chẩn đoán sang Ngoại khoa trên bệnh nhân dùng Warfarin: sinh y lệnh Vitamin K + 4F-PCC."""
    store = ThinAIStore(":memory:")
    engine = ClinicalTurnEngine(thin_ai_store=store)

    ec = Encounter(
        encounter_id="enc-surg-warfarin",
        patient_id="pat-warfarin",
        patient_name="Bệnh nhân Warfarin",
        age=70,
        primary_diagnosis=ClinicalDiagnosis(icd10="K25.0", title="Loét dạ dày tá tràng"),
        orders=[
            ClinicalOrder(id="ord-01", item_name="Warfarin 5mg", status="active"),
        ],
    )

    evt = CLSEvent(
        event_id="EVT-RIS-CXR-01",
        encounter_id="enc-surg-warfarin",
        tier="TIER_A_CERTIFIED",
        modality="imaging",
        code="RAD-CXR-01",
        name="X-quang ngực thẳng",
        text_value="Hình ảnh liềm hơi dưới hoành 2 bên, nghi ngờ thủng tạng rỗng",
    )

    res = engine.process_cls_event(ec, evt)
    assert res.diagnosis_diff is not None
    assert res.diagnosis_diff.action == "PIVOT"
    assert res.diagnosis_diff.target_department == "surgery"

    order_names = [o.drug_name for o in res.order_diffs]
    assert any("Vitamin K1" in name and "4F-PCC" in name for name in order_names)


def test_turn_engine_surgical_pivot_dapt_platelet_transfusion():
    """Kiểm tra lật chẩn đoán sang Ngoại khoa trên bệnh nhân dùng DAPT (Aspirin + Ticagrelor):
    Sinh y lệnh truyền tiểu cầu + Hội chẩn Tim mạch - Ngoại, TUYỆT ĐỐI KHÔNG dùng antidote DOAC."""
    store = ThinAIStore(":memory:")
    engine = ClinicalTurnEngine(thin_ai_store=store)

    ec = Encounter(
        encounter_id="enc-surg-dapt",
        patient_id="pat-dapt",
        patient_name="Bệnh nhân DAPT",
        age=65,
        primary_diagnosis=ClinicalDiagnosis(icd10="K25.0", title="Loét dạ dày tá tràng"),
        orders=[
            ClinicalOrder(id="ord-01", item_name="Aspirin 81mg", status="active"),
            ClinicalOrder(id="ord-02", item_name="Ticagrelor 90mg", status="active"),
        ],
    )

    evt = CLSEvent(
        event_id="EVT-RIS-CXR-02",
        encounter_id="enc-surg-dapt",
        tier="TIER_A_CERTIFIED",
        modality="imaging",
        code="RAD-CXR-02",
        name="X-quang ngực thẳng",
        text_value="Liềm hơi dưới hoành rõ, theo dõi thủng tạng rỗng",
    )

    res = engine.process_cls_event(ec, evt)
    assert res.diagnosis_diff is not None
    assert res.diagnosis_diff.action == "PIVOT"

    order_names = [o.drug_name for o in res.order_diffs]
    assert any("Truyền khối tiểu cầu" in name for name in order_names)
    dapt_order = next(o for o in res.order_diffs if "Truyền khối tiểu cầu" in o.drug_name)
    assert "KHÔNG CÓ CHẤT GIẢI ĐỘC ĐẶC HIỆU" in dapt_order.reason
