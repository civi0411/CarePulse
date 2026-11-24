"""
Test Deep Clinical Linkage and Cross-Layer Cohesion.
Verifies the cohesive linkage between:
1. DDX Diagnosis (49 conditions)
2. ICD10HierarchyResolver & Clinical Order Sets
3. InitialOrdersBuilder & OrderBuilderAgent (Zero degraded status)
4. NursingPlannerAgent (NANDA multi-organ coverage)
5. ClinicalTurnEngine & 15 CLS Triggers (including CV imaging findings)
"""
import pytest
from core.agents.context import ClinicalContext
from core.agents.clinical.order_builder import OrderBuilderAgent
from core.agents.clinical.nursing_planner import NursingPlannerAgent
from core.clinical_domains.doctor.disposition import load_disease_card
from core.clinical_domains.doctor.icd10_resolver import ICD10HierarchyResolver
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder
from core.agents.turn_engine import ClinicalTurnEngine, CLSEvent
from core.domain.encounter import Encounter, ImagingFinding, DiagnosticReport


def test_icd10_resolver_covers_all_49_ddx_conditions():
    """Xác thực ICD10HierarchyResolver giải quyết thành công 100% 49 bệnh lý DDX."""
    resolver = ICD10HierarchyResolver()
    test_codes = [
        "J93.9", "G44.0", "K22.3", "S22.3", "K21.9", "B20", "D64.9", "J02.9",
        "K40.9", "G70.0", "A37.9", "T78.0", "J05.1", "G61.0", "J04.0", "J05.0",
        "I47.1", "I48", "J47.9", "J30.1", "B57.2", "T61.1", "I40.9", "J38.5",
        "G24.0", "R60.0", "M32.9", "A15.0", "I20.0", "I20.9", "A98.4", "H66.9",
        "F41.0", "J45.9", "J20.9", "J44.1", "I26.9", "J06.9", "J10.1", "J18.9",
        "J01.9", "J32.9", "J21.9", "C34.9", "I21.9", "D86.9", "C25.9", "I50.9", "I30.9"
    ]
    for code in test_codes:
        res = resolver.resolve(code)
        assert res is not None, f"Không giải quyết được mã {code}"
        assert res.disease_card is not None, f"Mã {code} thiếu disease_card"
        assert res.condition_name_vi, f"Mã {code} thiếu tên tiếng Việt"
        # Thẻ bệnh phải có candidate_orders hoặc baseline workup
        card = res.disease_card
        has_orders = bool(card.get("candidate_orders") or card.get("prerequisite_workup"))
        assert has_orders, f"Mã {code} không có candidate_orders hoặc prerequisite_workup"


def test_initial_orders_builder_anaphylaxis():
    """Xác thực InitialOrdersBuilder sinh ngay lập tức Adrenaline cho Phản vệ T78.0."""
    builder = InitialOrdersBuilder()
    res = builder.build(condition_icd10="T78.0", disposition="INPATIENT_WARD")
    assert res.condition_icd10 == "T78.0"
    assert len(res.treatment_orders) >= 2
    drug_names = [o.get("drug_generic", "").lower() for o in res.treatment_orders]
    assert any("adrenaline" in d or "epinephrine" in d for d in drug_names), "Thiếu Adrenaline trong phác đồ phản vệ"
    # Nursing orders
    assert res.nursing_orders.get("nanda_code") == "00029"
    assert "Trendelenburg" in res.nursing_orders.get("positioning", "") or "thấp" in res.nursing_orders.get("positioning", "")


def test_initial_orders_builder_acute_pancreatitis():
    """Xác thực InitialOrdersBuilder sinh dịch truyền tích cực và Lipase cho Viêm tụy cấp K85.9."""
    builder = InitialOrdersBuilder()
    res = builder.build(condition_icd10="K85.9", disposition="INPATIENT_WARD")
    assert res.condition_icd10 == "K85.9"
    assert len(res.treatment_orders) >= 1
    assert any("ringer" in o.get("drug_generic", "").lower() for o in res.treatment_orders)
    # Workup có Lipase
    assert any("lipase" in w.get("name", "").lower() for w in res.workup_orders)


def test_order_builder_agent_zero_degraded_for_ddx():
    """Xác thực OrderBuilderAgent không bao giờ trả về status='degraded' cho các mã DDX."""
    agent = OrderBuilderAgent()
    sample_codes = ["T78.0", "G44.0", "K85.9", "J93.9", "J45.9", "I47.1"]
    for code in sample_codes:
        ctx = ClinicalContext(
            confirmed_diagnosis=code,
            diagnosis_title="Test Condition",
            treatment_day=1,
            encounter_type="INPATIENT",
            lab_results={"egfr": 85.0},
        )
        result = agent.execute(ctx)
        assert result.status != "degraded", f"OrderBuilderAgent bị degraded cho mã {code}"
        assert len(result.data.get("recommended_orders", [])) >= 1, f"Mã {code} không có recommended_orders"


def test_nursing_planner_agent_resolves_nanda_profiles():
    """Xác thực NursingPlannerAgent sinh chẩn đoán NANDA chính xác cho các hệ cơ quan khác nhau."""
    agent = NursingPlannerAgent()
    # Phản vệ (Hệ miễn dịch)
    ctx_ana = ClinicalContext(
        confirmed_diagnosis="T78.0",
        diagnosis_title="Phản vệ",
        treatment_day=1,
        proposed_orders=[{"thuoc": "Adrenaline 0.5mg IM", "duong_dung": "IM"}],
    )
    res_ana = agent.execute(ctx_ana)
    assert "00029" in str(res_ana.data.get("nanda_diagnosis", "")) or "00029" in str(res_ana.data.get("disease_specific_monitoring", {}))

    # Hen phế quản (Hệ hô hấp)
    ctx_asthma = ClinicalContext(
        confirmed_diagnosis="J45.9",
        diagnosis_title="Cơn hen phế quản cấp",
        treatment_day=1,
        proposed_orders=[{"thuoc": "Salbutamol 5mg", "duong_dung": "INHALATION"}],
    )
    res_asthma = agent.execute(ctx_asthma)
    nanda_str = str(res_asthma.data.get("nanda_diagnosis", "")) + str(res_asthma.data.get("disease_specific_monitoring", {}))
    assert "00032" in nanda_str or "00031" in nanda_str


def test_turn_engine_15_cls_triggers_loaded():
    """Xác thực TurnEngine nạp thành công 15 CLS Triggers."""
    engine = ClinicalTurnEngine()
    assert len(engine.cls_triggers) >= 15, f"Chỉ nạp được {len(engine.cls_triggers)} triggers (yêu cầu >= 15)"
    trigger_ids = {t.get("trigger_id") for t in engine.cls_triggers}
    expected = {
        "CLS-TRIG-QTC-01", "CLS-TRIG-AKI-01", "CLS-TRIG-HYPERK-01",
        "CLS-TRIG-SURG-FREE-AIR", "CLS-TRIG-ICU-SEPSIS",
        "CLS-TRIG-HYPOGLY-01", "CLS-TRIG-THROMBOCYT-01", "CLS-TRIG-ANEMIA-01",
        "CLS-TRIG-TROPONIN-01", "CLS-TRIG-HYPONATREMIA-01", "CLS-TRIG-INR-HIGH-01",
        "CLS-TRIG-LACTATE-01", "CLS-TRIG-PNEUMOTHORAX-01",
        "CLS-TRIG-STROKE-HEMORRHAGE-01", "CLS-TRIG-ECG-STEMI-01"
    }
    missing = expected - trigger_ids
    assert not missing, f"Thiếu các triggers: {missing}"


def test_turn_engine_cv_pneumothorax_triggers_pivot():
    """Xác thực phát hiện Thị giác máy tính Tràn khí áp lực (CXR CV) kích hoạt lật chẩn đoán sang Ngoại lồng ngực."""
    engine = ClinicalTurnEngine()
    enc = Encounter(encounter_id="enc-cxr-cv", patient_id="p1", patient_name="BN Test", age=45)
    event = CLSEvent(
        event_id="ev-cxr-01",
        encounter_id="enc-cxr-cv",
        code="FIND_PNEUMOTHORAX_TENSION",
        name="Tràn khí màng phổi áp lực trên X-quang ngực",
        modality="imaging",
        tier="TIER_A_CERTIFIED",
        text_value="Tràn khí màng phổi áp lực đè đẩy trung thất sang đối diện",
    )
    result = engine.process_cls_event(enc, event)
    assert result.status == "SUCCESS_COMMITTED"
    # Diag diff phải lật chẩn đoán
    assert result.diagnosis_diff is not None
    assert result.diagnosis_diff.action == "PIVOT"
    assert result.diagnosis_diff.target_department == "thoracic_surgery"
    assert result.diagnosis_diff.new_icd10 == "J93.0"
    assert "J26" in result.diagnosis_diff.new_icd10 or "surgery" in result.diagnosis_diff.target_department or "K26" in result.diagnosis_diff.new_icd10 or result.diagnosis_diff.action == "PIVOT"
