"""
HL7 FHIR R4 Mapper: Chuyển đổi hai chiều giữa Domain Encounter và FHIR Bundle Resources.
Tuân thủ chuẩn FHIR R4: Patient, Encounter, Condition, MedicationRequest, Observation, DeviceMetric.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    LabValue,
    VitalSigns,
)

LOINC_LAB_MAP = {
    "crp": ("1988-5", "C-reactive protein [Mass/volume] in Serum or Plasma", "mg/L"),
    "wbc": ("6690-2", "Leukocytes [#/volume] in Blood by Automated count", "G/L"),
    "creatinine": ("2160-0", "Creatinine [Mass/volume] in Serum or Plasma", "µmol/L"),
    "egfr": ("33914-3", "Glomerular filtration rate/1.73 sq M.predicted", "mL/min/1.73m2"),
    "platelets": ("777-3", "Platelets [#/volume] in Blood by Automated count", "G/L"),
    "inr": ("6301-6", "INR in Blood by Coagulation assay", ""),
    "procalcitonin": ("33959-8", "Procalcitonin [Mass/volume] in Serum or Plasma", "ng/mL"),
    "lactate": ("2524-7", "Lactate [Moles/volume] in Blood", "mmol/L"),
    "potassium": ("2823-3", "Potassium [Moles/volume] in Serum or Plasma", "mmol/L"),
    "sodium": ("2951-2", "Sodium [Moles/volume] in Serum or Plasma", "mmol/L"),
}

LOINC_VITALS_MAP = {
    "temp": ("8310-5", "Body temperature", "Cel"),
    "hr": ("8867-4", "Heart rate", "/min"),
    "sbp": ("8480-6", "Systolic blood pressure", "mm[Hg]"),
    "dbp": ("8462-4", "Diastolic blood pressure", "mm[Hg]"),
    "rr": ("9279-1", "Respiratory rate", "/min"),
    "spo2": ("2708-6", "Oxygen saturation in Arterial blood by Pulse oximetry", "%"),
}


class FHIRMapper:
    """Chuyển đổi hai chiều giữa CarePulse Domain Models và HL7 FHIR R4 Resources."""

    @staticmethod
    def encounter_to_fhir_bundle(encounter: Encounter) -> Dict[str, Any]:
        """Đóng gói Encounter và các thực thể liên quan thành một FHIR Bundle (type: collection)."""
        entries: List[Dict[str, Any]] = []

        # 1. Patient Resource
        patient_resource: Dict[str, Any] = {
            "resourceType": "Patient",
            "id": encounter.patient_id,
            "identifier": [{"system": "urn:carepulse:patient_id", "value": encounter.patient_id}],
            "name": [{"use": "official", "text": encounter.patient_name}],
            "gender": encounter.gender if encounter.gender in ("male", "female", "other") else "unknown",
            "extension": [
                {"url": "http://hl7.org/fhir/StructureDefinition/patient-age", "valueInteger": encounter.age}
            ],
        }
        if encounter.weight_kg:
            patient_resource["extension"].append(
                {"url": "http://hl7.org/fhir/StructureDefinition/patient-weight", "valueDecimal": float(encounter.weight_kg)}
            )
        entries.append({"resource": patient_resource})

        # 2. Encounter Resource
        encounter_resource: Dict[str, Any] = {
            "resourceType": "Encounter",
            "id": encounter.encounter_id,
            "status": "in-progress" if encounter.stage != "discharged" else "finished",
            "class": {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                "code": "IMP" if encounter.is_inpatient else "AMB",
                "display": "inpatient encounter" if encounter.is_inpatient else "ambulatory",
            },
            "subject": {"reference": f"Patient/{encounter.patient_id}"},
            "period": {"start": datetime.now().isoformat()},
        }
        entries.append({"resource": encounter_resource})

        # 3. Condition Resources (Diagnoses)
        if encounter.primary_diagnosis:
            pd = encounter.primary_diagnosis
            entries.append({
                "resource": {
                    "resourceType": "Condition",
                    "id": f"cond-{encounter.encounter_id}-primary",
                    "clinicalStatus": {
                        "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]
                    },
                    "category": [
                        {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category", "code": "encounter-diagnosis"}]}
                    ],
                    "code": {
                        "coding": [{"system": "http://hl7.org/fhir/sid/icd-10", "code": pd.icd10, "display": pd.title}],
                        "text": pd.title,
                    },
                    "subject": {"reference": f"Patient/{encounter.patient_id}"},
                    "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                }
            })

        for idx, dd in enumerate(encounter.differential_diagnoses):
            entries.append({
                "resource": {
                    "resourceType": "Condition",
                    "id": f"cond-{encounter.encounter_id}-diff-{idx + 1}",
                    "clinicalStatus": {
                        "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]
                    },
                    "category": [
                        {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category", "code": "differential"}]}
                    ],
                    "code": {
                        "coding": [{"system": "http://hl7.org/fhir/sid/icd-10", "code": dd.icd10, "display": dd.title}],
                        "text": dd.title,
                    },
                    "subject": {"reference": f"Patient/{encounter.patient_id}"},
                    "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                }
            })

        # 4. Observation Resources: Vital Signs
        vitals_dict = encounter.vitals if isinstance(encounter.vitals, dict) else (encounter.vitals.to_dict() if hasattr(encounter.vitals, "to_dict") else {})
        for vk, (loinc_code, loinc_disp, unit) in LOINC_VITALS_MAP.items():
            val = vitals_dict.get(vk)
            if val is not None:
                entries.append({
                    "resource": {
                        "resourceType": "Observation",
                        "id": f"obs-vital-{encounter.encounter_id}-{vk}",
                        "status": "final",
                        "category": [
                            {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "vital-signs"}]}
                        ],
                        "code": {
                            "coding": [{"system": "http://loinc.org", "code": loinc_code, "display": loinc_disp}],
                            "text": vk.upper(),
                        },
                        "subject": {"reference": f"Patient/{encounter.patient_id}"},
                        "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                        "valueQuantity": {"value": float(val), "unit": unit},
                    }
                })

        # 5. Observation Resources: Lab Results
        for lk, lval in (encounter.lab_results or {}).items():
            clean_k = lk.lower()
            num_val = None
            text_val = ""
            if isinstance(lval, dict):
                num_val = lval.get("value")
                text_val = lval.get("text_value") or str(lval.get("value", ""))
                unit = lval.get("unit", "")
                loinc_code = lval.get("code") or LOINC_LAB_MAP.get(clean_k, ("unknown", clean_k, ""))[0]
                disp = lval.get("name") or clean_k
            else:
                try:
                    num_val = float(lval)
                except (ValueError, TypeError):
                    text_val = str(lval)
                loinc_info = LOINC_LAB_MAP.get(clean_k, ("unknown", clean_k, ""))
                loinc_code, disp, unit = loinc_info

            obs_res: Dict[str, Any] = {
                "resourceType": "Observation",
                "id": f"obs-lab-{encounter.encounter_id}-{clean_k}",
                "status": "final",
                "category": [
                    {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]}
                ],
                "code": {
                    "coding": [{"system": "http://loinc.org", "code": loinc_code, "display": disp}],
                    "text": disp,
                },
                "subject": {"reference": f"Patient/{encounter.patient_id}"},
                "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
            }
            if num_val is not None:
                obs_res["valueQuantity"] = {"value": float(num_val), "unit": unit}
            else:
                obs_res["valueString"] = text_val
            entries.append({"resource": obs_res})

        # 6. Observation Resource: PKTailWatch (TDM / INR)
        if encounter.pk_tail_watch and isinstance(encounter.pk_tail_watch, dict):
            pk = encounter.pk_tail_watch
            entries.append({
                "resource": {
                    "resourceType": "Observation",
                    "id": f"obs-tdm-{encounter.encounter_id}",
                    "status": "final",
                    "category": [
                        {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]}
                    ],
                    "code": {
                        "coding": [{"system": "http://loinc.org", "code": "49553-1", "display": "Therapeutic drug monitoring"}],
                        "text": f"TDM: {pk.get('drug_name', 'TDM Monitoring')}",
                    },
                    "subject": {"reference": f"Patient/{encounter.patient_id}"},
                    "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                    "valueString": f"Drug: {pk.get('drug_name')}, INR Target: {pk.get('target_inr')}",
                }
            })

        # 7. MedicationRequest Resources (Orders)
        for idx, o in enumerate(encounter.orders):
            oid = getattr(o, "order_id", None) or getattr(o, "id", None) or f"ord-{idx + 1}"
            med_res: Dict[str, Any] = {
                "resourceType": "MedicationRequest",
                "id": f"medreq-{oid}",
                "status": "active" if o.status in ("active", "official", "completed") else "draft",
                "intent": "order",
                "medicationCodeableConcept": {"text": o.item_name},
                "subject": {"reference": f"Patient/{encounter.patient_id}"},
                "encounter": {"reference": f"Encounter/{encounter.encounter_id}"},
                "dosageInstruction": [
                    {
                        "text": f"{o.dose or ''} {o.route or ''} {o.frequency or ''}".strip(),
                        "route": {"text": o.route or "PO"},
                    }
                ],
            }
            entries.append({"resource": med_res})

        # 8. DeviceMetric Resources (Bedside Devices)
        for idx, dev in enumerate(encounter.bedside_devices):
            entries.append({
                "resource": {
                    "resourceType": "DeviceMetric",
                    "id": f"dev-{encounter.encounter_id}-{idx + 1}",
                    "type": {"text": dev.get("device_type", "invasive_device")},
                    "source": {"display": dev.get("device_name", "Bedside Device")},
                    "operationalStatus": "on",
                }
            })

        return {
            "resourceType": "Bundle",
            "type": "collection",
            "id": f"bundle-{encounter.encounter_id}",
            "total": len(entries),
            "entry": entries,
        }

    @staticmethod
    def fhir_bundle_to_encounter(bundle: Dict[str, Any]) -> Encounter:
        """Đọc và trích xuất một FHIR Bundle R4 thành thực thể miền `Encounter`."""
        entries = bundle.get("entry", [])
        patient_id = "pat-unknown"
        patient_name = "Bệnh nhân Chưa rõ"
        age = 50
        gender = "male"
        weight_kg = None

        encounter_id = f"enc-{bundle.get('id', 'default').replace('bundle-', '')}"
        stage = "intake"
        is_inpatient = True

        primary_diagnosis: Optional[ClinicalDiagnosis] = None
        diff_diagnoses: List[ClinicalDiagnosis] = []
        orders: List[ClinicalOrder] = []
        vitals_dict: Dict[str, Any] = {}
        labs_dict: Dict[str, Any] = {}
        pk_tail: Optional[Dict[str, Any]] = None
        devices: List[Dict[str, Any]] = []

        # Reverse lookup for LOINC codes
        inv_vitals = {v[0]: k for k, v in LOINC_VITALS_MAP.items()}
        inv_labs = {v[0]: k for k, v in LOINC_LAB_MAP.items()}

        for item in entries:
            res = item.get("resource", {})
            rtype = res.get("resourceType")

            if rtype == "Patient":
                patient_id = res.get("id", patient_id)
                name_list = res.get("name", [])
                if name_list and "text" in name_list[0]:
                    patient_name = name_list[0]["text"]
                gender = res.get("gender", gender)
                for ext in res.get("extension", []):
                    if "patient-age" in ext.get("url", ""):
                        age = int(ext.get("valueInteger", age))
                    elif "patient-weight" in ext.get("url", ""):
                        weight_kg = float(ext.get("valueDecimal", 0.0))

            elif rtype == "Encounter":
                encounter_id = res.get("id", encounter_id)
                cls_code = res.get("class", {}).get("code")
                is_inpatient = (cls_code == "IMP")

            elif rtype == "Condition":
                code_obj = res.get("code", {})
                coding = code_obj.get("coding", [{}])[0]
                icd = coding.get("code", "R69")
                title = code_obj.get("text") or coding.get("display") or "Chẩn đoán chưa xác định"
                cat_code = ""
                cats = res.get("category", [])
                if cats and cats[0].get("coding"):
                    cat_code = cats[0]["coding"][0].get("code", "")

                diag = ClinicalDiagnosis(icd10=icd, title=title)
                if cat_code == "encounter-diagnosis" or not primary_diagnosis:
                    primary_diagnosis = diag
                else:
                    diff_diagnoses.append(diag)

            elif rtype == "Observation":
                code_obj = res.get("code", {})
                coding = code_obj.get("coding", [{}])[0]
                loinc = coding.get("code", "")
                text_name = code_obj.get("text", "")

                # Check if vital sign
                if loinc in inv_vitals:
                    vk = inv_vitals[loinc]
                    val = res.get("valueQuantity", {}).get("value")
                    if val is not None:
                        vitals_dict[vk] = val
                # Check if TDM
                elif loinc == "49553-1" or "tdm" in text_name.lower():
                    pk_tail = {"drug_name": text_name.replace("TDM: ", ""), "raw": res.get("valueString", "")}
                # Else treat as lab
                else:
                    lk = inv_labs.get(loinc, text_name.lower() or loinc)
                    vq = res.get("valueQuantity", {})
                    if "value" in vq:
                        labs_dict[lk] = vq["value"]
                    elif "valueString" in res:
                        labs_dict[lk] = res["valueString"]

            elif rtype == "MedicationRequest":
                med_name = res.get("medicationCodeableConcept", {}).get("text", "")
                instructions = res.get("dosageInstruction", [{}])
                instr_text = instructions[0].get("text", "") if instructions else ""
                route = instructions[0].get("route", {}).get("text", "PO") if instructions else "PO"
                status_code = res.get("status", "draft")

                # Extract dose and frequency if possible from text
                dose = ""
                freq = ""
                parts = instr_text.split()
                if len(parts) >= 2:
                    dose = parts[0]
                    freq = " ".join(parts[2:]) if len(parts) > 2 else ""

                orders.append(
                    ClinicalOrder(
                        order_id=res.get("id", f"ord-{len(orders)+1}").replace("medreq-", ""),
                        item_name=med_name or instr_text,
                        dose=dose,
                        route=route,
                        frequency=freq,
                        status="active" if status_code == "active" else "draft",
                    )
                )

            elif rtype == "DeviceMetric":
                dev_type = res.get("type", {}).get("text", "device")
                dev_name = res.get("source", {}).get("display", "Device")
                devices.append({"device_type": dev_type, "device_name": dev_name})

        return Encounter(
            encounter_id=encounter_id,
            patient_id=patient_id,
            patient_name=patient_name,
            age=age,
            gender=gender if gender in ("male", "female", "other") else "male",
            weight_kg=weight_kg,
            encounter_type="inpatient" if is_inpatient else "outpatient",
            stage=stage,
            primary_diagnosis=primary_diagnosis or ClinicalDiagnosis(icd10="R69", title="Chưa xác định"),
            differential_diagnoses=diff_diagnoses,
            orders=orders,
            vitals=vitals_dict,
            lab_results=labs_dict,
            pk_tail_watch=pk_tail,
            bedside_devices=devices,
        )


fhir_mapper = FHIRMapper()
