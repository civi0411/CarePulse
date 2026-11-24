"""
Medical Computer Vision & DICOM Structured Report (SR) -> HL7 FHIR R4 Adapter.

Chuyển đổi các kết quả phân tích hình ảnh y khoa (AI Computer Vision / DICOM SR):
- X-quang lồng ngực (CXR), Cắt lớp vi tính (CT), Siêu âm (US), Điện tim (ECG)
- Mã hóa sang HL7 FHIR R4 DiagnosticReport và Observation chuẩn quốc tế:
  + SNOMED CT & LOINC terminology
  + Cấu trúc Bounding Box / Bùng phát tổn thương (FHIR Coordinates Extension)
  + Phân tầng thẩm quyền TIER_C (AI Model) vs TIER_A (Bác sĩ CĐHA xác nhận).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    """Tọa độ vùng tổn thương chuẩn hóa (0.0 - 1.0)."""
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    label: str = ""
    confidence: float = 1.0


class DICOMSRFinding(BaseModel):
    """Một tổn thương phát hiện từ DICOM SR hoặc mô hình AI Vision."""
    finding_code: str  # FIND_LUNG_CONSOLIDATION_RIGHT, FIND_PNEUMOTHORAX_SIMPLE, etc.
    finding_name_vi: str
    finding_name_en: str = ""
    modality: str = "XRAY"  # XRAY, CT, US, MRI, ECG
    confidence: float = 0.95
    severity: str = "MODERATE"  # MILD, MODERATE, SEVERE, CRITICAL
    bounding_box: Optional[BoundingBox] = None
    snomed_concept_id: Optional[str] = None
    loinc_code: Optional[str] = None
    is_urgent_surgical: bool = False


class MedicalCVAdapter:
    """Adapter chuyển đổi hai chiều giữa DICOM SR AI Vision và HL7 FHIR R4."""

    SNOMED_MAPPING: Dict[str, str] = {
        "FIND_PNEUMOTHORAX_SIMPLE": "36118008",       # Pneumothorax
        "FIND_PNEUMOTHORAX_TENSION": "233719005",     # Tension pneumothorax
        "FIND_PNEUMOPERITONEUM_FREE_AIR": "235848007",# Pneumoperitoneum
        "FIND_LUNG_CONSOLIDATION_RIGHT": "233703007",  # Consolidation of right lung
        "FIND_LUNG_CONSOLIDATION_LEFT": "233704001",   # Consolidation of left lung
        "FIND_PULMONARY_EDEMA": "19242006",           # Pulmonary edema
        "FIND_PLEURAL_EFFUSION": "60046008",          # Pleural effusion
        "FIND_ECG_ST_ELEVATION_STEMI": "401303003",   # ST elevation myocardial infarction
        "FIND_BRAIN_HEMORRHAGE_INTRACRANIAL": "230690007", # Intracranial hemorrhage
    }

    LOINC_MODALITY_MAPPING: Dict[str, str] = {
        "XRAY": "18748-4",       # Diagnostic imaging study
        "CT": "24725-4",         # CT scan head/chest/abdomen
        "ULTRASOUND": "18748-4", # Diagnostic ultrasound
        "ECG": "11524-6",        # EKG study
    }

    @classmethod
    def finding_to_fhir_observation(
        cls,
        finding: DICOMSRFinding,
        patient_id: str,
        encounter_id: str,
        observation_id: Optional[str] = None,
        authority_tier: str = "TIER_C_AI_MODEL",
    ) -> Dict[str, Any]:
        """Chuyển đổi một phát hiện hình ảnh thành FHIR R4 Observation Resource."""
        now_iso = datetime.now(timezone.utc).isoformat()
        obs_id = observation_id or f"obs-cv-{abs(hash(finding.finding_code + now_iso)) % 100000}"
        snomed_id = finding.snomed_concept_id or cls.SNOMED_MAPPING.get(finding.finding_code, "260753009")

        resource: Dict[str, Any] = {
            "resourceType": "Observation",
            "id": obs_id,
            "status": "preliminary" if "AI" in authority_tier else "final",
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                            "code": "imaging",
                            "display": "Imaging",
                        }
                    ]
                }
            ],
            "code": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": snomed_id,
                        "display": finding.finding_name_en or finding.finding_name_vi,
                    },
                    {
                        "system": "urn:carepulse:imaging:findings",
                        "code": finding.finding_code,
                        "display": finding.finding_name_vi,
                    }
                ],
                "text": finding.finding_name_vi,
            },
            "subject": {"reference": f"Patient/{patient_id}"},
            "encounter": {"reference": f"Encounter/{encounter_id}"},
            "effectiveDateTime": now_iso,
            "valueCodeableConcept": {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/v2-0078",
                        "code": "ABNORMAL" if finding.severity != "NORMAL" else "NORMAL",
                        "display": finding.severity,
                    }
                ]
            },
            "interpretation": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                            "code": "CRIT" if finding.is_urgent_surgical else "A",
                            "display": "Critical abnormal" if finding.is_urgent_surgical else "Abnormal",
                        }
                    ]
                }
            ],
            "extension": [
                {
                    "url": "http://carepulse.vn/fhir/StructureDefinition/ai-confidence",
                    "valueDecimal": round(float(finding.confidence), 3),
                },
                {
                    "url": "http://carepulse.vn/fhir/StructureDefinition/authority-tier",
                    "valueString": authority_tier,
                }
            ]
        }

        # Nếu có tọa độ Bounding Box, gắn thêm extension không gian
        if finding.bounding_box:
            resource["extension"].append({
                "url": "http://carepulse.vn/fhir/StructureDefinition/bounding-box",
                "extension": [
                    {"url": "x_min", "valueDecimal": finding.bounding_box.x_min},
                    {"url": "y_min", "valueDecimal": finding.bounding_box.y_min},
                    {"url": "x_max", "valueDecimal": finding.bounding_box.x_max},
                    {"url": "y_max", "valueDecimal": finding.bounding_box.y_max},
                ]
            })

        return resource

    @classmethod
    def dicom_sr_to_fhir_diagnostic_report(
        cls,
        study_instance_uid: str,
        patient_id: str,
        encounter_id: str,
        modality: str,
        findings: List[DICOMSRFinding],
        conclusion_vi: str,
        report_id: Optional[str] = None,
        authority_tier: str = "TIER_C_AI_MODEL",
    ) -> Dict[str, Any]:
        """Đóng gói toàn bộ báo cáo DICOM SR thành FHIR R4 DiagnosticReport Resource."""
        now_iso = datetime.now(timezone.utc).isoformat()
        rep_id = report_id or f"diagrep-{abs(hash(study_instance_uid)) % 100000}"
        loinc_code = cls.LOINC_MODALITY_MAPPING.get(modality.upper(), "18748-4")

        # Tạo danh sách Observation con
        result_observations = []
        result_references = []
        for idx, f in enumerate(findings):
            obs = cls.finding_to_fhir_observation(
                finding=f,
                patient_id=patient_id,
                encounter_id=encounter_id,
                observation_id=f"obs-{rep_id}-{idx+1}",
                authority_tier=authority_tier,
            )
            result_observations.append(obs)
            result_references.append({"reference": f"Observation/{obs['id']}"})

        diagnostic_report: Dict[str, Any] = {
            "resourceType": "DiagnosticReport",
            "id": rep_id,
            "identifier": [
                {
                    "system": "urn:dicom:study_instance_uid",
                    "value": study_instance_uid,
                }
            ],
            "status": "preliminary" if "AI" in authority_tier else "final",
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                            "code": "RAD",
                            "display": "Radiology",
                        }
                    ]
                }
            ],
            "code": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": loinc_code,
                        "display": f"{modality.upper()} Diagnostic Imaging Study",
                    }
                ],
                "text": f"Báo cáo chẩn đoán hình ảnh {modality.upper()}",
            },
            "subject": {"reference": f"Patient/{patient_id}"},
            "encounter": {"reference": f"Encounter/{encounter_id}"},
            "effectiveDateTime": now_iso,
            "issued": now_iso,
            "result": result_references,
            "conclusion": conclusion_vi,
            "extension": [
                {
                    "url": "http://carepulse.vn/fhir/StructureDefinition/authority-tier",
                    "valueString": authority_tier,
                }
            ]
        }

        return {
            "diagnostic_report": diagnostic_report,
            "observations": result_observations,
        }

