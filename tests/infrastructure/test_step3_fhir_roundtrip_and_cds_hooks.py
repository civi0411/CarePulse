"""
Tests for Step 3: HL7 FHIR R4 Bi-directional Mapper, Repository & CDS Hooks 2.0.
"""
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.domain.encounter import Encounter, ClinicalDiagnosis, ClinicalOrder
from core.infrastructure.fhir.mapper import FHIRMapper, fhir_mapper
from core.infrastructure.fhir.validator import validate_fhir_resource
from core.infrastructure.fhir.client import FHIREncounterRepository
from core.infrastructure.fhir.cds_hooks import CDSHooksService, cds_hooks_service


def test_fhir_mapper_bi_directional_roundtrip():
    """Verify Encounter -> FHIR Bundle -> Encounter preserves all clinical entities."""
    original_enc = Encounter(
        encounter_id="enc-fhir-test-01",
        patient_id="pat-fhir-test-01",
        patient_name="Bệnh nhân FHIR Test",
        age=68,
        gender="male",
        weight_kg=62.0,
        encounter_type="inpatient",
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi thùy phải"),
        differential_diagnoses=[ClinicalDiagnosis(icd10="I50.9", title="Suy tim sung huyết")],
        orders=[
            ClinicalOrder(order_id="ord-01", item_name="Ceftriaxone", dose="1g", route="IV", frequency="q24h", status="active"),
            ClinicalOrder(order_id="ord-02", item_name="Paracetamol", dose="500mg", route="PO", frequency="q8h", status="active"),
        ],
        vitals={"temp": 38.6, "hr": 96, "sbp": 125, "dbp": 78, "rr": 22, "spo2": 94},
        lab_results={"crp": 85.4, "wbc": 14.2, "egfr": 55.0},
        pk_tail_watch={"drug_name": "Warfarin", "target_inr": [2.0, 3.0]},
        bedside_devices=[{"device_type": "cvc", "device_name": "Catheter tĩnh mạch trung tâm"}],
    )

    # 1. Map to FHIR Bundle
    bundle = fhir_mapper.encounter_to_fhir_bundle(original_enc)
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"
    assert len(bundle["entry"]) >= 8

    # 2. Validate FHIR Bundle structure
    errs = validate_fhir_resource(bundle)
    assert len(errs) == 0, f"FHIR validation errors: {errs}"

    # 3. Map back to Encounter
    reconstructed = fhir_mapper.fhir_bundle_to_encounter(bundle)
    assert reconstructed.encounter_id == "enc-fhir-test-01"
    assert reconstructed.patient_id == "pat-fhir-test-01"
    assert reconstructed.patient_name == "Bệnh nhân FHIR Test"
    assert reconstructed.age == 68
    assert reconstructed.gender == "male"
    assert reconstructed.primary_diagnosis.icd10 == "J18.9"
    assert reconstructed.primary_diagnosis.title == "Viêm phổi thùy phải"
    assert len(reconstructed.differential_diagnoses) == 1
    assert reconstructed.differential_diagnoses[0].icd10 == "I50.9"
    assert len(reconstructed.orders) == 2
    assert reconstructed.orders[0].item_name == "Ceftriaxone"
    assert reconstructed.vitals.get("temp") == 38.6
    assert reconstructed.lab_results.get("crp") == 85.4
    assert reconstructed.pk_tail_watch is not None
    assert reconstructed.pk_tail_watch["drug_name"] == "Warfarin"
    assert len(reconstructed.bedside_devices) == 1


def test_fhir_encounter_repository():
    """Verify FHIREncounterRepository save and retrieval."""
    repo = FHIREncounterRepository()
    enc = Encounter(
        encounter_id="enc-repo-01",
        patient_id="pat-repo-01",
        patient_name="Bệnh nhân Repo",
        age=55,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
    )
    repo.save(enc)
    fetched = repo.get_by_id("enc-repo-01")
    assert fetched is not None
    assert fetched.patient_id == "pat-repo-01"
    by_pat = repo.get_by_patient_id("pat-repo-01")
    assert len(by_pat) == 1


def test_cds_hooks_service_discovery_and_order_select():
    """Verify CDS Hooks 2.0 discovery and order-select interception with DeterministicSafetyGrid."""
    svc = CDSHooksService()

    # 1. Discovery
    disc = svc.discovery()
    assert "services" in disc
    assert len(disc["services"]) == 1
    assert disc["services"][0]["id"] == "carepulse-order-select"
    assert disc["services"][0]["hook"] == "order-select"

    # 2. Hard block order-select: Meloxicam on renal failure (eGFR = 28)
    req_hard_block = {
        "hook": "order-select",
        "hookInstance": "hook-001",
        "context": {
            "patientId": "pat-01",
            "selections": ["MedicationRequest/draft-meloxicam"],
        },
        "prefetch": {
            "eGFR": 28.0,
            "activeMedications": ["Lisinopril"],
        },
    }
    resp_hb = svc.handle_order_select(req_hard_block)
    assert len(resp_hb["cards"]) >= 1
    card = resp_hb["cards"][0]
    assert card["indicator"] == "critical"
    assert "CHỐNG CHỈ ĐỊNH AN TOÀN" in card["summary"]
    assert any("Paracetamol" in sug["label"] for sug in card.get("suggestions", []))

    # 3. Safe order-select: Paracetamol
    req_safe = {
        "hook": "order-select",
        "hookInstance": "hook-002",
        "context": {
            "patientId": "pat-01",
            "selections": ["MedicationRequest/draft-paracetamol"],
        },
        "prefetch": {
            "eGFR": 65.0,
            "activeMedications": [],
        },
    }
    resp_safe = svc.handle_order_select(req_safe)
    assert len(resp_safe["cards"]) == 0


def test_safety_router_cds_hooks_api():
    """Verify FastAPI endpoints for CDS Hooks 2.0."""
    client = TestClient(app)

    # GET /cds-services
    r_disc = client.get("/api/v1/safety/cds-services")
    assert r_disc.status_code == 200
    assert "services" in r_disc.json()

    # POST /cds-services/carepulse-order-select
    r_hook = client.post(
        "/api/v1/safety/cds-services/carepulse-order-select",
        json={
            "hook": "order-select",
            "context": {"patientId": "pat-01", "selections": ["MedicationRequest/meloxicam"]},
            "prefetch": {"eGFR": 25.0},
        },
    )
    assert r_hook.status_code == 200
    cards = r_hook.json().get("cards", [])
    assert len(cards) >= 1
    assert cards[0]["indicator"] == "critical"


def test_encounters_router_ingest_and_export_fhir():
    """Verify ingest-fhir and export-fhir endpoints."""
    client = TestClient(app)

    # 1. Create a minimal valid FHIR bundle
    bundle = {
        "resourceType": "Bundle",
        "type": "collection",
        "id": "bundle-vinmec-test-01",
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "pat-vinmec-01",
                    "name": [{"text": "Bệnh nhân Vinmec"}],
                    "gender": "female",
                    "extension": [{"url": "http://hl7.org/fhir/StructureDefinition/patient-age", "valueInteger": 60}],
                }
            },
            {
                "resource": {
                    "resourceType": "Encounter",
                    "id": "enc-vinmec-01",
                    "status": "in-progress",
                    "class": {"code": "IMP"},
                }
            },
            {
                "resource": {
                    "resourceType": "Condition",
                    "clinicalStatus": {"coding": [{"code": "active"}]},
                    "subject": {"reference": "Patient/pat-vinmec-01"},
                    "code": {"coding": [{"code": "J18.9", "display": "Viêm phổi"}], "text": "Viêm phổi"},
                }
            },
        ],
    }

    # Ingest
    r_ingest = client.post("/api/v1/encounters/ingest-fhir", json=bundle)
    assert r_ingest.status_code == 200
    data = r_ingest.json()
    assert data["status"] == "ingested"
    assert data["encounter_id"] == "enc-vinmec-01"

    # Export
    r_export = client.get("/api/v1/encounters/enc-vinmec-01/export-fhir")
    assert r_export.status_code == 200
    exported_bundle = r_export.json()
    assert exported_bundle["resourceType"] == "Bundle"
    assert exported_bundle["type"] == "collection"
