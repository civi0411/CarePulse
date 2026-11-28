"""Kiểm chứng chuẩn hóa LOINC 2 chiều, 5 Block CLS, 9+1 Hệ cơ quan, PrescribingCascade, ConformalGate & Chuyển khoa."""
from __future__ import annotations

from core.agents.council.cascade_interceptor import PrescribingCascadeInterceptor
from core.agents.turn.handlers.safety_brake import SafetyBrakeHandler
from core.agents.turn.models import CLSEvent, TurnExecutionState
from core.agents.ward_coordinator import ward_coordinator
from core.clinical_domains.doctor.department_hub import DepartmentHubService
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.encounter import ClinicalDiagnosis, ClinicalOrder, Encounter
from core.domain.paraclinical import LOINCCanonicalResolver, resolve_case_body_systems


def test_loinc_canonical_resolver_and_triggers():
    labs = {"2524-7": 4.6, "33914-3": 26.0, "2160-0": 210.0, "2823-3": 6.2}
    assert LOINCCanonicalResolver.get_value(labs, "lactate") == 4.6
    assert LOINCCanonicalResolver.get_value(labs, "egfr") == 26.0
    assert LOINCCanonicalResolver.get_value(labs, "creatinine") == 210.0
    assert LOINCCanonicalResolver.get_value(labs, "potassium") == 6.2
    assert LOINCCanonicalResolver.matches("2823-3", "potassium")

    enc = Encounter(
        encounter_id="enc-loinc-1",
        patient_id="pt-1",
        patient_name="Bệnh nhân ẩn danh",
        age=72,
        gender="male",
        department_id="internal_medicine_general",
        lab_results=labs,
        primary_diagnosis=ClinicalDiagnosis(icd10="A41.9", title="Nhiễm khuẩn huyết", is_primary=True),
        orders=[ClinicalOrder(id="o1", order_type="medication", item_name="Spironolactone 25mg", status="active")],
    )
    trig = DepartmentHubService().detect_transfer_triggers(enc)
    assert trig is not None and trig["target_department"] == "icu"

    # SafetyBrakeHandler kích hoạt với mã LOINC 2823-3
    st = TurnExecutionState(
        encounter=enc,
        event=CLSEvent(event_id="ev-k", encounter_id="enc-loinc-1", modality="blood_lab", code="2823-3", name="Kali máu", value=6.2),
        timeline=None,
        curr_icd10="A41.9",
        card=None,
        gates={},
        bundle={},
    )
    SafetyBrakeHandler().handle(st)
    assert any(a["type"] == "CRITICAL_HYPERKALEMIA_BRAKE" for a in st.safety_alerts)
    assert any(m.instruction_type == "AUTO_HOLD_DOSE" for m in st.nursing_mar_diffs)


def test_prescribing_cascade_interceptor():
    alerts = PrescribingCascadeInterceptor.evaluate(
        active_meds=["Methylprednisolone 40mg", "Amlodipine 5mg"],
        draft_meds=["Furosemide 40mg", "Levofloxacin 750mg"],
        labs={"6690-2": 14.5, "2345-7": 12.4},
        qtc_ms=515.0,
    )
    ids = {a.cascade_id for a in alerts}
    assert "CASCADE-STEROID-WBC" in ids
    assert "CASCADE-STEROID-HYPERGLY" in ids
    assert "CASCADE-QTC-TORSADES" in ids
    assert "CASCADE-CCB-EDEMA-LOOP" in ids


def test_body_systems_cls_blocks_and_transfer():
    bs = resolve_case_body_systems([{"icd10": "I50.9", "primary": True}, {"icd10": "N18.3", "primary": False}])
    assert bs["primary"]["id"] == "CARDIOVASCULAR"
    assert bs["secondary"][0]["id"] == "RENAL_ELECTROLYTE"

    ws = WardService()
    rec = ward_coordinator.enrich_case_record(ws.case("ca-010"), ws.record("ca-010"), ws.sheets["ca-010"])
    assert rec["cls_blocks"]["blocks"][0]["block_id"] == "lis_core"
    assert "conformal_gate" in rec["clinical_radar"]
    assert "prescribing_cascades" in rec["clinical_radar"]
    assert rec["external_context"]["scope"] == "PERSONAL_OUTSIDE_HOSPITAL"

    res = ward_coordinator.transfer_department(ws, "ca-010", to_department="Nội Tổng hợp", reason="Đa bệnh nền ổn định", who="doctor_order")
    assert res["to_department"] == "Nội Tổng hợp"
    assert res["sbar"]["situation"].startswith("Chuyển từ")

