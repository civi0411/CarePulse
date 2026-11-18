"""
HL7 FHIR R4 Mapper: Chuyển đổi giữa Domain Encounter và FHIR Bundle Resources.
Tuân thủ chuẩn FHIR R4: Patient, Encounter, Condition, MedicationRequest, Observation.
"""
from typing import Dict, Any, List
from core.domain.encounter import Encounter, LabValue, ClinicalOrder, VitalSigns


class FHIRMapper:
    """Chuyển đổi hai chiều giữa CarePulse Domain Models và HL7 FHIR R4 Resources."""

    @staticmethod
    def encounter_to_fhir_bundle(encounter: Encounter) -> Dict[str, Any]:
        """Đóng gói Encounter và các thực thể liên quan thành một FHIR Bundle (type: collection)."""
        entries: List[Dict[str, Any]] = []

        # 1. Patient Resource
        patient_resource = {
            "resourceType": "Patient",
            "id": encounter.patient_id,
            "identifier": [{"system": "urn:carepulse:patient_id", "value": encounter.patient_id}],
            "name": [{"use": "official", "text": f"Bệnh nhân {encounter.patient_id}"}],
            "gender": "unknown" if encounter.patient_info is None else getattr(encounter.patient_info, "gender", "unknown"),
        }
        if encounter.patient_info and getattr(encounter.patient_info, "age", None):
            patient_resource["extension"] = [
                {"url": "http://hl7.org/fhir/StructureDefinition/patient-age", "valueInteger": encounter.patient_info.age}
            ]
        entries.append({"resource": patient_resource})

        # 2. Encounter Resource
        encounter_resource = {
            "resourceType": "Encounter",
            "id": encounter.encounter_id,
            "status": "in-progress" if encounter.current_stage != "discharge" else "finished",
            "class": {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                "code": "IMP",
                "display": "inpatient encounter"
            },
            "subject": {"reference": f"Patient/{encounter.patient_id}"},
            "period": {"start": encounter.created_at.isoformat()}
        }
        entries.append({"resource": encounter_resource})

        # 3. Condition Resources (Diagnoses)
        for idx, diag in enumerate(encounter.diagnoses):
            condition_resource = {
                "resourceType": "Condition",
                "id": f"cond-{encounter.encounter_id}-{idx + 1}",
                "clinicalStatus": {
                    "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]
                },
                "code": {
                    "coding": [
                        {
                            "system": "http://hl7.org/fhir/sid/icd-10",
                            "code": getattr(diag, "icd_code", "J18.9"),
                            "display": getattr(diag, "disease_name", "Viêm phổi")
                        }
                    ],
                    "text": getattr(diag, "disease_name", "Viêm phổi")
                },
                "subject": {"reference": f"Patient/{encounter.patient_id}"},
                "encounter": {"reference": f"Encounter/{encounter.encounter_id}"}
            }
            entries.append({"resource": condition_resource})

        # 4. MedicationRequest Resources
        for idx, med in enumerate(encounter.orders):
            med_resource = {
                "resourceType": "MedicationRequest",
                "id": f"medreq-{encounter.encounter_id}-{idx + 1}",
                "status": "active" if med.status == "approved" else "draft",
                "intent": "order",
                "medicationCodeableConcept": {
                    "text": med.order_name
                },
                "subject": {"reference": f"Patient/{encounter.patient_id}"},
                "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                "dosageInstruction": [
                    {
                        "text": f"{med.dosage} {med.route} {med.frequency}".strip(),
                        "route": {"text": med.route}
                    }
                ]
            }
            entries.append({"resource": med_resource})

        # 5. Observation Resources (Lab Results)
        for idx, lab in enumerate(encounter.labs):
            obs_resource = {
                "resourceType": "Observation",
                "id": f"obs-{encounter.encounter_id}-{idx + 1}",
                "status": "final",
                "code": {
                    "coding": [
                        {
                            "system": "http://loinc.org",
                            "code": lab.loinc or "unknown",
                            "display": lab.test_name
                        }
                    ],
                    "text": lab.test_name
                },
                "subject": {"reference": f"Patient/{encounter.patient_id}"},
                "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                "valueQuantity": {
                    "value": lab.value,
                    "unit": lab.unit
                },
                "interpretation": [
                    {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                                "code": "A" if lab.is_critical else "N"
                            }
                        ]
                    }
                ]
            }
            entries.append({"resource": obs_resource})

        return {
            "resourceType": "Bundle",
            "type": "collection",
            "id": f"bundle-{encounter.encounter_id}",
            "total": len(entries),
            "entry": entries
        }


# Singleton instance
fhir_mapper = FHIRMapper()

