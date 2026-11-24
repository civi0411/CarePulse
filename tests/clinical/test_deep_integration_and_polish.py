"""
Verification test suite for Deep Integration & Polish:
1. DiagnosticAgent calling ContinuityEngine for 30-day readmission, 90-day abx history, baseline creatinine.
2. ClinicalTurnEngine integrating AlertFatiguePolicy (alert_triaged_result).
3. Safety Router exposing triaged_alerts via AMIA 4-tier policy.
4. PrerequisiteOrderChecker modular decoupled verification.
5. Store B (clinical_recommendations.yaml) expanded with K92, K85, I63, J44.
"""
from pathlib import Path
import pytest
import yaml

from core.agents.clinical.diagnostic import DiagnosticAgent
from core.agents.context import ClinicalContext
from core.agents.turn import PrerequisiteOrderChecker
from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
from core.clinical_domains.alert_fatigue_policy import alert_fatigue_policy, AlertSeverityLevel
from core.domain.encounter import Encounter, ClinicalOrder
from backend.app.presentation.api_v1.routers.safety_router import check_safety, SafetyCheckRequest


def test_diagnostic_agent_with_continuity_engine():
    """Kiểm tra DiagnosticAgent tích hợp ContinuityEngine khi có đợt khám trước."""
    agent = DiagnosticAgent()

    # Tạo ca bệnh trước đó có dùng Ceftriaxone và xuất viện cách đây 10 ngày
    prior_enc = Encounter(
        encounter_id="enc-prev-001",
        patient_id="p-cont-01",
        patient_name="Nguyen Van A",
        age=68,
        metadata={"days_since_discharge": 10},
        orders=[
            ClinicalOrder(
                id="ord-abx-1",
                encounter_id="enc-prev-001",
                item_name="Ceftriaxone 1g IV",
                order_type="medication",
                dose="1g",
                route="IV",
                status="completed"
            )
        ],
        lab_results={"creatinine": 85.0}
    )

    ctx = ClinicalContext(
        patient_id="p-cont-01",
        encounter_id="enc-curr-002",
        age=68,
        gender="male",
        symptoms=["cough", "fever", "ho có đờm", "sốt cao"],
        vitals={"temp": 38.8, "rr": 24, "sbp": 120, "dbp": 80, "spo2": 94},
        lab_results={"crp": 75.0, "wbc": 13.5, "creatinine": 110.0},
        metadata={"prior_encounters": [prior_enc]}
    )

    res = agent.execute(ctx)
    assert res.status == "warning"
    assert res.data.get("continuity_insights") is not None
    insights = res.data["continuity_insights"]
    assert insights["is_30d_readmission"] is True
    assert "Ceftriaxone 1g IV" in insights["prior_antibiotics_90d"]
    assert any("tái nhập viện trong 30 ngày" in w for w in res.warnings)
    assert any("90 ngày: Ceftriaxone 1g IV" in w for w in res.warnings)


def test_turn_engine_alert_fatigue_triage():
    """Kiểm tra TurnEngine tự động phân loại cảnh báo theo AMIA qua alert_fatigue_policy."""
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-turn-triage",
        patient_id="p-triage",
        patient_name="Tran Thi B",
        age=72,
        orders=[
            ClinicalOrder(
                id="ord-nsaid-1",
                encounter_id="enc-turn-triage",
                item_name="Meloxicam 7.5mg",
                order_type="medication",
                status="active"
            )
        ]
    )

    # Sự kiện eGFR tụt xuống 22 mL/min -> Critical renal brake
    event = CLSEvent(
        event_id="evt-egfr-drop",
        encounter_id="enc-turn-triage",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="egfr",
        name="Độ lọc cầu thận ước tính",
        value=22.0
    )

    result = engine.process_cls_event(enc, event)
    assert result.status == "SUCCESS_COMMITTED"
    assert result.alert_triaged_result is not None
    triaged = result.alert_triaged_result
    # Interruptive or hard stops triaged properly
    assert len(triaged["interruptive_alerts"]) + len(triaged["hard_stops"]) > 0


def test_safety_router_exposes_triaged_alerts():
    """Kiểm tra Safety Router trả về trường triaged_alerts đầy đủ."""
    req = SafetyCheckRequest(
        proposed_drug="Ciprofloxacin",
        active_meds=["Theophylline"],
        egfr=25.0,
        allergies=["Quinolone"]
    )
    resp = check_safety(req)
    assert "triaged_alerts" in resp
    assert resp["triaged_alerts"]["total_raw_alerts"] > 0
    assert resp["is_safe_to_prescribe"] is False


def test_prerequisite_order_checker_decoupled():
    """Kiểm tra PrerequisiteOrderChecker hoạt động chuẩn mực độc lập."""
    enc = Encounter(
        encounter_id="enc-prereq-01",
        patient_id="p-prereq",
        patient_name="Le Van C",
        age=55,
        active_medications=["Metformin 500mg"],
        lab_results={"egfr": 38.0}
    )
    service_reqs = [
        {"code": "contrast_ct", "name": "Chụp CT ngực có cản quang"},
        {"code": "blood_culture", "name": "Cấy máu 2 vị trí"}
    ]
    res = PrerequisiteOrderChecker.evaluate(enc, service_reqs)
    assert res["safe_to_proceed"] is True
    assert len(res["prerequisites"]) >= 2
    types = [p["prerequisite_type"] for p in res["prerequisites"]]
    assert "HOLD_METFORMIN_48H" in types
    assert "CIN_HYDRATION_PROTOCOL" in types
    assert "PRE_ANTIBIOTIC_DRAW_GATE" in types


def test_store_b_expanded_acute_emergencies():
    """Kiểm tra Store B chứa đầy đủ các khuyến cáo cấp cứu nội trú mở rộng (K92, K85, I63, J44)."""
    p = Path("knowledge/shared_standards/clinical_recommendations.yaml")
    assert p.exists()
    with open(p, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    recs = data.get("recommendations", [])
    icds = {r.get("condition_icd10") for r in recs}
    assert "K92.2" in icds
    assert "K85.9" in icds
    assert "I63.9" in icds
    assert "J44.1" in icds
