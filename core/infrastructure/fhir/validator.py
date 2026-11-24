"""
FHIR Resource Validation Helpers (HL7 FHIR R4).
"""
from typing import Any, Dict, List


def validate_fhir_resource(resource: Dict[str, Any]) -> List[str]:
    """Kiểm tra tính hợp lệ cơ bản của FHIR Resource R4."""
    errors = []
    if "resourceType" not in resource:
        return ["Missing required field: 'resourceType'"]

    res_type = resource.get("resourceType")
    if res_type == "Bundle":
        if "type" not in resource:
            errors.append("Bundle missing required field: 'type'")
        if "entry" not in resource or not isinstance(resource.get("entry"), list):
            errors.append("Bundle missing required field: 'entry'")
        else:
            for idx, entry in enumerate(resource["entry"]):
                if "resource" not in entry:
                    errors.append(f"Bundle entry[{idx}] missing 'resource'")
                else:
                    inner_errs = validate_fhir_resource(entry["resource"])
                    errors.extend([f"entry[{idx}].{e}" for e in inner_errs])

    elif res_type == "Patient":
        if "id" not in resource:
            errors.append("Patient missing required field: 'id'")

    elif res_type == "Encounter":
        if "status" not in resource:
            errors.append("Encounter missing required field: 'status'")
        if "class" not in resource:
            errors.append("Encounter missing required field: 'class'")

    elif res_type == "Observation":
        if "status" not in resource:
            errors.append("Observation missing required field: 'status'")
        if "code" not in resource:
            errors.append("Observation missing required field: 'code'")

    elif res_type == "Condition":
        if "clinicalStatus" not in resource:
            errors.append("Condition missing required field: 'clinicalStatus'")
        if "subject" not in resource:
            errors.append("Condition missing required field: 'subject'")

    elif res_type == "MedicationRequest":
        if "status" not in resource:
            errors.append("MedicationRequest missing required field: 'status'")
        if "intent" not in resource:
            errors.append("MedicationRequest missing required field: 'intent'")
        if "subject" not in resource:
            errors.append("MedicationRequest missing required field: 'subject'")

    elif res_type == "DeviceMetric":
        if "type" not in resource:
            errors.append("DeviceMetric missing required field: 'type'")
        if "operationalStatus" not in resource:
            errors.append("DeviceMetric missing required field: 'operationalStatus'")

    return errors
