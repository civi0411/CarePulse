"""
Unit tests for 6-Layer Paraclinical Reasoning Bundle & KDIGO AKI Surge Detection in ClinicalTurnEngine.
"""
import pytest
from core.agents.turn_engine import ClinicalTurnEngine, CLSEvent
from core.domain.encounter import Encounter, ClinicalOrder


def test_paraclinical_bundle_6_layers_present():
    """Kiểm tra CLSTriggerResult trả ra bó suy luận 6 lớp chuẩn."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-bundle-01",
        patient_id="p-01",
        patient_name="Nguyễn Văn A",
        age=65,
        gender="male",
        lab_results={"creatinine": 85.0},
    )

    event = CLSEvent(
        event_id="EVT-CREAT-01",
        encounter_id="enc-bundle-01",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="creatinine",
        name="Định lượng Creatinine huyết thanh",
        value=135.0,  # Tăng 50 µmol/L (> 26.5) -> KDIGO AKI
    )

    res = engine.process_cls_event(enc, event)
    assert res.paraclinical_bundle is not None
    b = res.paraclinical_bundle

    # 6 Lớp đầy đủ
    assert "layer_1_sanity" in b
    assert "layer_2_panic_red_flags" in b
    assert "layer_3_longitudinal_delta" in b
    assert "layer_4_organ_function_scores" in b
    assert "layer_5_pharmacotherapy_triggers" in b
    assert "layer_6_counter_measures" in b

    # Lớp 1: Sinh lý hợp lý
    assert b["layer_1_sanity"]["status"] == "PLAUSIBLE"

    # Lớp 3: KDIGO AKI surge
    assert b["layer_3_longitudinal_delta"]["delta_status"] == "KDIGO_AKI_SURGE"
    assert b["layer_3_longitudinal_delta"]["delta_abs_umol"] == 50.0
    assert "KDIGO STAGE_1" in b["layer_3_longitudinal_delta"]["message"]

    # Lớp 4: eGFR
    assert "egfr_ckd_epi" in b["layer_4_organ_function_scores"]
    assert b["layer_4_organ_function_scores"]["egfr_ckd_epi"]["egfr"] is not None

    # Lớp 6: Có lệnh hồi sức dịch & hội chẩn thận
    cm_types = [cm["type"] for cm in b["layer_6_counter_measures"]]
    assert "FLUID_RESUSCITATION" in cm_types
    assert "NEPHROLOGY_CONSULT" in cm_types


def test_kdigo_aki_holds_sadmans_orders():
    """Khi có KDIGO AKI, TurnEngine tự động sinh AUTO_HOLD_DOSE cho nhóm thuốc SADMANS."""
    engine = ClinicalTurnEngine()
    orders = [
        ClinicalOrder(id="ord-met", item_name="Metformin 500mg", dose="1 viên x 2 lần", status="active", order_type="medication"),
        ClinicalOrder(id="ord-los", item_name="Losartan 50mg", dose="1 viên", status="active", order_type="medication"),
        ClinicalOrder(id="ord-par", item_name="Paracetamol 500mg", dose="1 viên", status="active", order_type="medication"),
    ]
    enc = Encounter(
        encounter_id="enc-sadmans-01",
        patient_id="p-02",
        patient_name="Lê Thị B",
        age=72,
        gender="female",
        orders=orders,
        lab_results={"creatinine": 70.0},
    )

    event = CLSEvent(
        event_id="EVT-CREAT-02",
        encounter_id="enc-sadmans-01",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="creatinine",
        name="Định lượng Creatinine huyết thanh",
        value=115.0,  # Delta = 45 µmol/L (>= 26.5) -> AKI
    )

    res = engine.process_cls_event(enc, event)
    # Kiểm tra chỉ thị điều dưỡng MAR
    held_drugs = [i.drug_name for i in res.nursing_mar_diffs if i.instruction_type == "AUTO_HOLD_DOSE"]
    assert any("Metformin" in d for d in held_drugs)
    assert any("Losartan" in d for d in held_drugs)
    # Paracetamol không thuộc SADMANS nên không bị hold
    assert not any("Paracetamol" in d for d in held_drugs)
    # Kiểm tra pharmacy ticket
    assert any(t.ticket_type == "AKI_POLYPHARMACY_REVIEW" for t in res.pharmacy_tickets)
