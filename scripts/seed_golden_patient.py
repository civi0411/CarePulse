"""
Seed Script: Golden Patient V2611-0042 (FHIR R4 Resources).
Chuẩn bị sẵn dữ liệu bệnh nhân mẫu để demo và chạy integration tests.
"""
import json
import logging
from core.infrastructure.fhir.client import fhir_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("SeedGoldenPatient")

GOLDEN_PATIENT_ID = "V2611-0042"
ENCOUNTER_ID = "enc-V2611-0042-01"

def seed_golden_patient():
    logger.info("Starting to seed Golden Patient V2611-0042...")

    # 1. Resource: Patient
    patient = fhir_client.create("Patient", {
        "id": GOLDEN_PATIENT_ID,
        "identifier": [{"system": "hospital-patient-id", "value": GOLDEN_PATIENT_ID}],
        "active": True,
        "name": [{"use": "official", "family": "Nguyễn", "given": ["Văn", "An"]}],
        "gender": "male",
        "birthDate": "1959-04-12"  # 67 tuổi
    })

    # 2. Resource: Encounter
    encounter = fhir_client.create("Encounter", {
        "id": ENCOUNTER_ID,
        "status": "in-progress",
        "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "IMP", "display": "inpatient encounter"},
        "subject": {"reference": f"Patient/{GOLDEN_PATIENT_ID}", "display": "Nguyễn Văn An"},
        "period": {"start": "2026-11-16T08:00:00Z"}
    })

    # 3. Resource: AllergyIntolerance (Penicillin - Type IV mild rash)
    allergy = fhir_client.create("AllergyIntolerance", {
        "id": "allergy-penicillin",
        "clinicalStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical", "code": "active"}]},
        "verificationStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification", "code": "confirmed"}]},
        "type": "allergy",
        "category": ["medication"],
        "criticality": "low",
        "code": {"text": "Penicillin (Type IV - mild rash)"},
        "patient": {"reference": f"Patient/{GOLDEN_PATIENT_ID}"}
    })

    # 4. Resource: Active Medication (Warfarin 3mg)
    warfarin = fhir_client.create("MedicationStatement", {
        "id": "med-warfarin-active",
        "status": "active",
        "medicationCodeableConcept": {"text": "Warfarin 3mg"},
        "subject": {"reference": f"Patient/{GOLDEN_PATIENT_ID}"},
        "dosage": [{"text": "Uống 1 viên (3mg) vào 20:00 hàng ngày"}]
    })

    # 5. Resource: Admission Lab Observations (CRP, WBC, eGFR, SpO2)
    labs = [
        {"code": "1988-5", "display": "CRP", "value": 86.0, "unit": "mg/L"},
        {"code": "6690-2", "display": "WBC", "value": 14.2, "unit": "10^9/L"},
        {"code": "33914-3", "display": "eGFR", "value": 48.0, "unit": "mL/min/1.73m2"},
        {"code": "2708-6", "display": "Oxygen saturation (SpO2)", "value": 93.0, "unit": "%"}
    ]
    for lab in labs:
        fhir_client.create("Observation", {
            "status": "final",
            "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]}],
            "code": {"coding": [{"system": "http://loinc.org", "code": lab["code"], "display": lab["display"]}], "text": lab["display"]},
            "subject": {"reference": f"Patient/{GOLDEN_PATIENT_ID}"},
            "encounter": {"reference": f"Encounter/{ENCOUNTER_ID}"},
            "valueQuantity": {"value": lab["value"], "unit": lab["unit"]}
        })

    logger.info("✓ Golden Patient V2611-0042 successfully seeded!")

if __name__ == "__main__":
    seed_golden_patient()

