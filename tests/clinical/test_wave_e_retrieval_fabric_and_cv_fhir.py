"""
Wave E Test Suite: UnifiedRetrievalFabric & Medical CV / DICOM SR -> FHIR R4 Adapter.

Kiểm chứng các năng lực kỹ thuật và tương thích quốc tế trong Wave E:
1. MedicalCVAdapter:
   - Chuyển đổi tổn thương hình ảnh AI Vision / DICOM SR sang HL7 FHIR R4 Observation:
     + Ánh xạ chuẩn SNOMED CT và LOINC
     + Cấu trúc Bounding Box Extension chuẩn không gian
     + Cờ cấp cứu ngoại khoa khẩn cấp (CRIT / High Priority)
   - Đóng gói toàn bộ ca chụp thành HL7 FHIR R4 DiagnosticReport với đầy đủ quan hệ tham chiếu.
2. UnifiedRetrievalFabric:
   - Đóng gói CanonicalRetrievedChunk chuẩn hóa đa miền (Doctor, Pharmacist, Nurse, Shared)
   - Thuật toán bồi hoàn trôi dạt thời gian (Temporal Drift Compensation) ưu tiên guideline mới
   - Lọc trùng (Deduplication) và xếp hạng hiệu dụng (Effective Score Ranking).
"""
import pytest

from core.infrastructure.fhir.cv_adapter import (
    BoundingBox,
    DICOMSRFinding,
    MedicalCVAdapter,
)
from core.infrastructure.rag.retrieval_fabric import (
    CanonicalRetrievedChunk,
    UnifiedRetrievalFabric,
    unified_retrieval_fabric,
)


def test_medical_cv_adapter_observation_with_bounding_box():
    """Kiểm tra chuyển đổi tổn thương tràn khí màng phổi áp lực sang FHIR Observation kèm Bounding Box."""
    finding = DICOMSRFinding(
        finding_code="FIND_PNEUMOTHORAX_TENSION",
        finding_name_vi="Tràn khí màng phổi áp lực bên phải",
        finding_name_en="Tension pneumothorax right lung",
        modality="XRAY",
        confidence=0.98,
        severity="CRITICAL",
        is_urgent_surgical=True,
        bounding_box=BoundingBox(
            x_min=0.15,
            y_min=0.20,
            x_max=0.55,
            y_max=0.75,
            label="tension_ptx_right",
            confidence=0.98,
        ),
    )

    obs = MedicalCVAdapter.finding_to_fhir_observation(
        finding=finding,
        patient_id="PAT-CV-01",
        encounter_id="ENC-CV-01",
        observation_id="obs-tension-ptx-01",
        authority_tier="TIER_C_AI_MODEL",
    )

    assert obs["resourceType"] == "Observation"
    assert obs["id"] == "obs-tension-ptx-01"
    assert obs["status"] == "preliminary"

    # Kiểm tra mã SNOMED CT chuẩn hóa
    codings = obs["code"]["coding"]
    snomed_codes = [c["code"] for c in codings if "snomed" in c["system"]]
    assert "233719005" in snomed_codes

    # Kiểm tra cờ nguy kịch cấp cứu ngoại khoa
    interp_codes = [c["code"] for c in obs["interpretation"][0]["coding"]]
    assert "CRIT" in interp_codes

    # Kiểm tra Bounding Box extension
    bbox_ext = next((e for e in obs["extension"] if "bounding-box" in e["url"]), None)
    assert bbox_ext is not None
    coord_dict = {sub["url"]: sub["valueDecimal"] for sub in bbox_ext["extension"]}
    assert coord_dict["x_min"] == 0.15
    assert coord_dict["y_max"] == 0.75


def test_medical_cv_adapter_diagnostic_report_bundle():
    """Kiểm tra đóng gói toàn bộ nghiên cứu hình ảnh DICOM SR sang FHIR DiagnosticReport."""
    findings = [
        DICOMSRFinding(
            finding_code="FIND_LUNG_CONSOLIDATION_RIGHT",
            finding_name_vi="Đông đặc thùy dưới phổi phải",
            modality="XRAY",
            confidence=0.92,
        ),
        DICOMSRFinding(
            finding_code="FIND_PLEURAL_EFFUSION",
            finding_name_vi="Tràn dịch màng phổi lượng ít",
            modality="XRAY",
            confidence=0.85,
        ),
    ]

    bundle_res = MedicalCVAdapter.dicom_sr_to_fhir_diagnostic_report(
        study_instance_uid="1.2.840.113619.2.55.12345678",
        patient_id="PAT-CV-02",
        encounter_id="ENC-CV-02",
        modality="XRAY",
        findings=findings,
        conclusion_vi="Hình ảnh tổn thương đông đặc nhu mô phổi phải kèm phản ứng màng phổi, phù hợp Viêm phổi thùy.",
        authority_tier="TIER_A_CERTIFIED",
    )

    report = bundle_res["diagnostic_report"]
    observations = bundle_res["observations"]

    assert report["resourceType"] == "DiagnosticReport"
    assert report["status"] == "final"
    assert len(observations) == 2
    assert len(report["result"]) == 2
    assert "DiagnosticReport" in report["code"]["text"] or "XRAY" in report["code"]["text"]
    assert "Viêm phổi thùy" in report["conclusion"]


def test_unified_retrieval_fabric_temporal_drift_compensation():
    """Kiểm tra cơ chế Temporal Drift Compensation ưu tiên tài liệu mới nhất."""
    fabric = UnifiedRetrievalFabric()

    # Guideline mới (2026): Hệ số 1.0
    weight_2026 = fabric.compute_temporal_weight(2026)
    assert weight_2026 == 1.0

    # Guideline trung bình (2020): Hệ số 0.90
    weight_2020 = fabric.compute_temporal_weight(2020)
    assert weight_2020 == 0.90

    # Guideline cũ (2017): Hệ số 0.80
    weight_2017 = fabric.compute_temporal_weight(2017)
    assert weight_2017 == 0.80

    # Hai chunk có cùng raw score 0.85 nhưng khác năm ban hành
    chunk_new = fabric.wrap_chunk(
        chunk_id="chunk-new",
        content="Phác đồ mới nhất QĐ-BYT 2026",
        source_id="src-byt-inpatient-pathways-2026",
        domain="doctor",
        score=0.85,
    )
    chunk_old = fabric.wrap_chunk(
        chunk_id="chunk-old",
        content="Hướng dẫn cũ năm 2017",
        source_id="src-rcp-news2-2017",
        domain="shared",
        score=0.85,
    )

    assert chunk_new.effective_score > chunk_old.effective_score
    ranked = fabric.rank_and_deduplicate([chunk_old, chunk_new])
    # Chunk mới phải được xếp hạng cao hơn
    assert ranked[0].chunk_id == "chunk-new"


def test_unified_retrieval_fabric_deduplication():
    """Kiểm tra khả năng lọc trùng chunk_id và ngưỡng điểm hiệu dụng tối thiểu."""
    fabric = UnifiedRetrievalFabric()

    c1 = fabric.wrap_chunk("c1", "Nội dung 1", "src-by-cap-2020", "doctor", score=0.90)
    c1_dup = fabric.wrap_chunk("c1", "Nội dung 1 trùng", "src-by-cap-2020", "doctor", score=0.95)
    c2 = fabric.wrap_chunk("c2", "Nội dung 2", "src-by-ams-2020", "pharmacist", score=0.70)
    c3_low = fabric.wrap_chunk("c3", "Nội dung rác", "src-rcp-news2-2017", "shared", score=0.10)

    ranked = fabric.rank_and_deduplicate([c1, c1_dup, c2, c3_low], top_k=5, min_effective_score=0.20)

    # c1_dup bị loại bỏ vì trùng chunk_id
    assert len(ranked) == 2
    assert [c.chunk_id for c in ranked] == ["c1", "c2"]
    # c3_low bị loại bỏ vì effective_score < 0.20
    assert not any(c.chunk_id == "c3" for c in ranked)

