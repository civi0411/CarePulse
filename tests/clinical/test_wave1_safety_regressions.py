"""Regression checks for Wave 1–3 clinical safety, unit conversion, fail-closed & store fixes."""
from types import SimpleNamespace

from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
from core.clinical_domains.doctor.disposition import DispositionEngine
from core.clinical_domains.pharmacy.safety_checkers.comorbidity_hepatic import check_hepatic_safety
from core.clinical_domains.scoring.internal_medicine import GlasgowBlatchfordStrategy
from core.domain.encounter import Encounter, LabValue
from core.domain.events import Actor, DomainEvent
from core.domain.paraclinical import LOINCCanonicalResolver
from core.infrastructure.events.store import EventStore
from core.infrastructure.vector.qdrant_store import UnifiedQdrantStore


def test_loinc_resolver_short_key_and_labvalue_object():
    assert LOINCCanonicalResolver.matches("creatine_kinase", "k") is False
    assert LOINCCanonicalResolver.matches("2823-3", "potassium") is True
    lv = LabValue(code="2160-0", name="Creatinine", value=135.0, unit="µmol/L")
    assert LOINCCanonicalResolver.get_value({"2160-0": lv}, "creatinine") == 135.0


def test_turn_engine_platelet_units_and_tier_c_fail_closed(monkeypatch):
    eng = ClinicalTurnEngine()
    enc = Encounter(encounter_id="enc-plt", patient_id="pt-plt", patient_name="NB Test", age=55)

    res_normal = eng.build_paraclinical_bundle(
        enc,
        CLSEvent(event_id="e1", encounter_id="enc-plt", modality="blood_lab", code="777-3", name="Platelets", value=150.0, unit="G/L"),
    )
    assert not any(f["code"] == "THROMBOCYTOPENIA_PANIC" for f in res_normal["layer_2_panic_red_flags"])

    res_low_gl = eng.build_paraclinical_bundle(
        enc,
        CLSEvent(event_id="e2", encounter_id="enc-plt", modality="blood_lab", code="777-3", name="Platelets", value=40.0, unit="G/L"),
    )
    assert any(f["code"] == "THROMBOCYTOPENIA_PANIC" for f in res_low_gl["layer_2_panic_red_flags"])

    res_low_ul = eng.build_paraclinical_bundle(
        enc,
        CLSEvent(event_id="e3", encounter_id="enc-plt", modality="blood_lab", code="777-3", name="Platelets", value=35000.0, unit="/uL"),
    )
    assert any(f["code"] == "THROMBOCYTOPENIA_PANIC" for f in res_low_ul["layer_2_panic_red_flags"])

    def _boom(_):
        raise RuntimeError("switch down")

    monkeypatch.setattr("core.infrastructure.governance.kill_switch.kill_switch.is_enabled", _boom)
    res_tier_c = eng.process_cls_event(
        enc,
        CLSEvent(event_id="e4", encounter_id="enc-plt", tier="TIER_C_AI_MODEL", modality="imaging", code="cxr", name="CXR"),
    )
    assert res_tier_c.status == "IGNORED_BY_KILL_SWITCH"


def test_disposition_no_fabricated_labs_and_hepatic_4g_block():
    engine = DispositionEngine()
    dec = engine.evaluate(condition_icd10="I50.9", vitals={"sbp": 120, "spo2": 97}, labs={}, symptoms=[])
    assert dec.recommendation == "OUTPATIENT"

    hep = check_hepatic_safety(proposed_drug="Paracetamol 4g", comorbidities=["Xơ gan"])
    assert hep["safe"] is False
    assert hep["blocks"][0]["daily_dose_g"] == 4.0


def test_glasgow_blatchford_hb_gdl_normalization():
    gbs = GlasgowBlatchfordStrategy()
    res = gbs.compute(vitals={"sbp": 125, "hr": 75}, labs={"ure": 5.0, "hb": 14.5}, context={"is_male": True})
    assert res.score_value == 0.0


def test_event_store_wildcard_prefix_and_qdrant_empty_hits(tmp_path):
    store = EventStore(db_path=str(tmp_path / "events.db"))
    store.append(DomainEvent(event_type="gate.approved", aggregate_id="c1", aggregate_type="Encounter", actor=Actor(user_id="u1", role="doctor_order"), payload={}))
    store.append(DomainEvent(event_type="order.added", aggregate_id="c1", aggregate_type="Encounter", actor=Actor(user_id="u1", role="doctor_order"), payload={}))

    gate_only = store.query(event_type="gate.*")
    assert len(gate_only) == 1 and gate_only[0].event_type == "gate.approved"

    q = UnifiedQdrantStore(storage_path=tmp_path / "qdrant_missing")
    q._client = SimpleNamespace(query_points=lambda **kwargs: SimpleNamespace(points=[]))
    q._load_models = lambda: SimpleNamespace(
        FieldCondition=lambda **kw: kw,
        MatchValue=lambda **kw: kw,
        MatchAny=lambda **kw: kw,
        Filter=lambda **kw: kw,
        Prefetch=lambda **kw: kw,
        FusionQuery=lambda **kw: kw,
        Fusion=SimpleNamespace(RRF="RRF"),
    )
    q._embed_query = lambda text: [0.1] * 384
    q._embed_query_sparse = lambda text: None
    q.search_chunks("query khong khop gi", domain="doctor", limit=2)
    assert q.last_retrieval_mode == "REAL_HYBRID"

