"""
FHIR Resource Validation Helpers.
"""
from typing import Dict, Any, List

def validate_fhir_resource(resource: Dict[str, Any]) -> List[str]:
    """Kiểm tra tính hợp lệ cơ bản của FHIR Resource R4."""
    errors = []
    if "resourceType" not in resource:
        errors.append("Missing required field: 'resourceType'")
    
    res_type = resource.get("resourceType")
    if res_type == "Observation":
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

    return errors

