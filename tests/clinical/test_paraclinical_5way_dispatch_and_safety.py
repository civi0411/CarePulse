"""
Tests for Phase 3: Paraclinical 5-Way Fan-Out, Pre-Analytical Prerequisites & Missing Safety Checks.
100% Deterministic — Không hallucination, chuẩn Bộ Y tế Việt Nam.
"""
import pytest
from core.agents.turn_engine import ClinicalTurnEngine, CLSEvent
from core.clinical_domains.doctor.scoring import calculate_shock_index, check_red_flags
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
from core.domain.encounter import ClinicalDiagnosis, ClinicalOrder, Encounter
from core.domain.timeline import DerivedTimeline
from core.infrastructure.governance.pii_redactor import PIIRedactor


def test_shock_index_calculation_and_red_flags():
    """Kiểm tra tính toán Shock Index (SI = HR / SBP) và cảnh báo cờ đỏ sớm."""
    # 1. Huyết động bình thường (SI < 0.9)
    res_normal = calculate_shock_index(hr=75, sbp=120)
    assert res_normal["status"] == "NORMAL"
    assert res_normal["si"] == 0.62

    # 2. Sốc tiềm tàng (Occult/Impending Shock: SI >= 0.9, dù SBP chưa tụt < 90)
    res_impending = calculate_shock_index(hr=105, sbp=100)
    assert res_impending["status"] == "IMPENDING_SHOCK"
    assert res_impending["si"] == 1.05
    assert "sốc tiềm tàng" in res_impending["message"].lower()

    flags_impending = check_red_flags([], {"hr": 105, "sbp": 100})
    si_codes = [f["code"] for f in flags_impending]
    assert "SHOCK_INDEX_WARNING" in si_codes

    # 3. Sốc nặng tiến triển (Severe Shock: SI >= 1.2)
    res_severe = calculate_shock_index(hr=130, sbp=95)
    assert res_severe["status"] == "SEVERE_SHOCK"
    assert res_severe["si"] == 1.37
    assert "sốc nặng" in res_severe["message"].lower()

    flags_severe = check_red_flags([], {"hr": 130, "sbp": 95})
    si_codes = [f["code"] for f in flags_severe]
    assert "SHOCK_INDEX_CRITICAL" in si_codes


def test_timeline_shock_index_and_unstable_hemodynamics():
    """Kiểm tra DerivedTimeline tự động sinh fact Shock Index và cập nhật renal_stability."""
    enc = Encounter(
        encounter_id="enc-si-test",
        patient_id="p-si-test",
        patient_name="Nguyễn Văn A",
        age=65,
        vitals={"hr": 130, "sbp": 100},  # SI = 1.3 >= 1.2
    )
    tl = DerivedTimeline.build(enc)
    assert tl.vital_snapshot.get("shock_index") == 1.3
    assert tl.renal_stability == "UNSTABLE_HEMODYNAMICS"

    hemo_facts = [f for f in tl.fact_catalog.values() if f.category == "hemodynamic_warning"]
    assert len(hemo_facts) >= 1
    assert "Shock Index = 1.30" in hemo_facts[0].summary


def test_pii_redactor_bhyt_card_scrubbing():
    r"""Kiểm tra quy tắc ẩn danh 15 ký tự thẻ BHYT Việt Nam (\b[A-Z]{2}\d{13}\b)."""
    redactor = PIIRedactor()
    raw = "Bệnh nhân Nguyễn Văn B, số thẻ BHYT GD4010123456789 đến khám tại khoa Cấp cứu."
    res = redactor.scrub(raw)
    assert "GD4010123456789" not in res.text
    assert "[ĐÃ ẨN]" in res.text
    assert "số thẻ BHYT" in res.found


def test_hepatic_guard_paracetamol_ceiling_and_nsaid_hard_block():
    """Kiểm tra HepaticGuard trong DeterministicSafetyGrid."""
    grid = DeterministicSafetyGrid()

    # 1. Bệnh nhân xơ gan dùng Paracetamol > 2g/ngày -> HARD BLOCK
    res_over = grid.check_drug_safety(
        proposed_drug="Paracetamol 1g x 3",
        active_meds=[],
        comorbidities=["Xơ gan Child-Pugh B do virus viêm gan B"],
    )
    assert not res_over["safe"]
    block_types = [b["type"] for b in res_over["hard_blocks"]]
    assert "HEPATIC_PARACETAMOL_OVERDOSE_HARD_BLOCK" in block_types

    # 2. Bệnh nhân xơ gan dùng Paracetamol <= 2g/ngày (500mg x 3) -> An toàn kèm Cảnh báo
    res_ok = grid.check_drug_safety(
        proposed_drug="Paracetamol 500mg x 3",
        active_meds=[],
        comorbidities=["Xơ gan K74"],
    )
    assert res_ok["safe"]
    warn_types = [w["type"] for w in res_ok["warnings"]]
    assert "HEPATIC_PARACETAMOL_CAUTION" in warn_types

    # 3. Bệnh nhân xơ gan dùng NSAID (Meloxicam, Ibuprofen) -> HARD BLOCK
    res_nsaid = grid.check_drug_safety(
        proposed_drug="Meloxicam 7.5mg",
        active_meds=[],
        comorbidities=["Xơ gan mất bù K74"],
    )
    assert not res_nsaid["safe"]
    block_types_nsaid = [b["type"] for b in res_nsaid["hard_blocks"]]
    assert "HEPATIC_NSAID_CONTRAINDICATION_HARD_BLOCK" in block_types_nsaid

    # 4. Bệnh nhân có men gan tăng cao AST/ALT > 120 U/L (> 3x ULN) dùng NSAID -> HARD BLOCK
    res_transam = grid.check_drug_safety(
        proposed_drug="Ibuprofen 400mg",
        active_meds=[],
        labs={"ast": 150.0, "alt": 180.0},
    )
    assert not res_transam["safe"]
    assert "HEPATIC_NSAID_CONTRAINDICATION_HARD_BLOCK" in [b["type"] for b in res_transam["hard_blocks"]]


def test_pre_analytical_prerequisites_check():
    """Kiểm tra đánh giá tiền điều kiện trước khi chỉ định CLS."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-pre-test",
        patient_id="p-pre-test",
        patient_name="Trần Thị C",
        age=58,
        active_medications=["Metformin 500mg", "Warfarin 2mg"],
        labs={"creatinine": 140.0, "inr": 2.2, "platelets": 42.0},
    )

    requests = [
        {"code": "blood_culture", "name": "Cấy máu 2 vị trí"},
        {"code": "contrast_ct", "name": "CT ngực có cản quang"},
        {"code": "lumbar_puncture", "name": "Chọc dò tủy sống"},
    ]

    prereq_res = engine.evaluate_cls_order_prerequisites(enc, requests)
    assert prereq_res["safe_to_proceed"] is True

    # 1. Cấy máu tạo chỉ thị điều dưỡng PRE_ANTIBIOTIC_DRAW_GATE
    inst_types = [i.instruction_type for i in prereq_res["nursing_instructions"]]
    assert "PRE_ANTIBIOTIC_DRAW_GATE" in inst_types

    # 2. Metformin được yêu cầu Soft-Hold 48h
    assert "AUTO_HOLD_DOSE" in inst_types
    metformin_inst = next(i for i in prereq_res["nursing_instructions"] if i.drug_name == "Metformin")
    assert "48h" in metformin_inst.reason

    # 3. Chọc dò tủy sống cảnh báo đông máu INR > 1.5 và tiểu cầu < 50
    warnings_text = " ".join(prereq_res["warnings"])
    assert "INR" in warnings_text
    assert "Tiểu cầu" in warnings_text
    assert "Warfarin" in warnings_text or "đuôi PK" in warnings_text


def test_bug_drug_mismatch_and_5way_dispatch():
    """Kiểm tra phát hiện Bug-Drug Mismatch và phân bổ đồng thời sang 5 đích lâm sàng."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-ast-mismatch",
        patient_id="p-ast-01",
        patient_name="Phạm Văn D",
        age=68,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi nặng"),
        orders=[
            ClinicalOrder(
                id="ord-ctx-01",
                item_name="Ceftriaxon 2g",
                dose="2g tiêm tĩnh mạch",
                order_type="medication",
                intent="EMPIRICAL",
                status="active",
            ),
            ClinicalOrder(
                id="ord-draft-01",
                item_name="Thuốc thử nghiệm nháp",
                status="draft",
            )
        ],
    )

    # Sự kiện AST: Klebsiella pneumoniae đề kháng (R) với Ceftriaxone, nhạy cảm (S) với Meropenem
    ast_event = CLSEvent(
        event_id="evt-ast-01",
        encounter_id="enc-ast-mismatch",
        tier="TIER_A_CERTIFIED",
        modality="microbiology",
        code="AST_KLEB_PNEU",
        name="Kháng sinh đồ Klebsiella pneumoniae (ESBL+)",
        data_payload={
            "organism": "Klebsiella pneumoniae (ESBL+)",
            "ast": {
                "Ceftriaxone": "R",
                "Levofloxacin": "R",
                "Meropenem": "S",
                "Amikacin": "S",
            }
        }
    )

    result = engine.process_cls_event(enc, ast_event)

    # 1. Target 1: Physician (Discontinue Ceftriaxon + Add Meropenem)
    assert any(o.action == "DISCONTINUE" and "Ceftriaxon" in o.drug_name for o in result.order_diffs)
    assert any(o.action == "ADD_NEW" and "Meropenem" in o.drug_name for o in result.order_diffs)

    # 2. Target 2: Bedside Nurse (AUTO_HOLD_DOSE for Ceftriaxon + ISOLATION_PRECAUTION for ESBL)
    nursing_types = [i.instruction_type for i in result.nursing_mar_diffs]
    assert "AUTO_HOLD_DOSE" in nursing_types
    assert "ISOLATION_PRECAUTION" in nursing_types

    # 3. Target 3: Pharmacist Queue (AMS_RESTRICTED_ANTIBIOTIC ticket for Meropenem)
    ticket_types = [t.ticket_type for t in result.pharmacy_tickets]
    assert "AMS_RESTRICTED_ANTIBIOTIC" in ticket_types
    ams_ticket = next(t for t in result.pharmacy_tickets if t.ticket_type == "AMS_RESTRICTED_ANTIBIOTIC")
    assert "Meropenem" in ams_ticket.drug_name

    # 4. Target 5: Optimistic Locking / Selective 409
    assert result.triggers_selective_409 is True

    # 5. Safety Alert
    alert_types = [a["type"] for a in result.safety_alerts]
    assert "CRITICAL_BUG_DRUG_MISMATCH" in alert_types


def test_cls_renal_and_inr_brake_5way_dispatch():
    """Kiểm tra phanh thận eGFR < 30 và phanh đông máu INR >= 4.0 kích hoạt MAR soft-hold."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-renal-inr",
        patient_id="p-renal-01",
        patient_name="Lê Văn E",
        age=74,
        orders=[
            ClinicalOrder(id="ord-melo-01", item_name="Meloxicam 7.5mg", order_type="medication", status="active"),
            ClinicalOrder(id="ord-warf-01", item_name="Warfarin 2mg", order_type="medication", status="active"),
        ],
    )

    # 1. Thử thách eGFR = 22 mL/min (< 30)
    egfr_event = CLSEvent(
        event_id="evt-egfr-22",
        encounter_id="enc-renal-inr",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="eGFR",
        name="Mức lọc cầu thận eGFR",
        value=22.0,
        unit="mL/min/1.73m2",
    )
    res_egfr = engine.process_cls_event(enc, egfr_event)
    assert res_egfr.triggers_selective_409 is True
    assert any(i.instruction_type == "AUTO_HOLD_DOSE" and "Meloxicam" in (i.drug_name or "") for i in res_egfr.nursing_mar_diffs)
    assert any(t.ticket_type == "AKI_POLYPHARMACY_REVIEW" for t in res_egfr.pharmacy_tickets)

    # 2. Thử thách INR = 4.8 (>= 4.0)
    inr_event = CLSEvent(
        event_id="evt-inr-48",
        encounter_id="enc-renal-inr",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="INR",
        name="Chỉ số đông máu INR",
        value=4.8,
    )
    res_inr = engine.process_cls_event(enc, inr_event)
    assert res_inr.triggers_selective_409 is True
    assert any(i.instruction_type == "AUTO_HOLD_DOSE" and "Warfarin" in (i.drug_name or "") for i in res_inr.nursing_mar_diffs)


def test_pneumoperitoneum_pivot_continuity_gate():
    """Kiểm tra PIVOT lật chẩn đoán sang Ngoại khoa sinh ra PERIOPERATIVE_HANDOVER gate."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-pivot-01",
        patient_id="p-pivot-01",
        patient_name="Đặng Văn F",
        age=62,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
        active_medications=["Warfarin 2mg"],
        orders=[
            ClinicalOrder(id="ord-abx", item_name="Ceftriaxon 2g", order_type="medication", status="active")
        ],
    )

    free_air_event = CLSEvent(
        event_id="evt-cxr-free-air",
        encounter_id="enc-pivot-01",
        tier="TIER_A_CERTIFIED",
        modality="imaging",
        code="CXR_FREE_AIR",
        name="X-quang ngực thẳng",
        text_value="Liềm hơi dưới hoành bên phải, nghi thủng tạng rỗng",
    )

    res_pivot = engine.process_cls_event(enc, free_air_event)
    assert res_pivot.diagnosis_diff is not None
    assert res_pivot.diagnosis_diff.action == "PIVOT"
    assert res_pivot.diagnosis_diff.new_icd10 == "K26.5"
    assert res_pivot.triggers_selective_409 is True

    # Kiểm tra SBAR Bàn giao chu phẫu
    assert len(res_pivot.continuity_gates) >= 1
    gate = res_pivot.continuity_gates[0]
    assert gate.gate_type == "PERIOPERATIVE_HANDOVER"
    assert gate.status == "BLOCKED"
