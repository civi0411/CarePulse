"""
Unit tests for Knowledge Graph extensions:
- ImagingFinding nodes
- CLS_TRIGGERS_ACTION edges
- CONFLICT_RESOLUTION edges (Pharmacology-accurate DAPT vs Warfarin vs DOAC vs Heparin)
- Service query methods in ClinicalKnowledgeGraphService
"""
import pytest
from core.infrastructure.kg.service import ClinicalKnowledgeGraphService


@pytest.fixture(scope="module")
def kg_svc():
    return ClinicalKnowledgeGraphService()


def test_kg_has_imaging_finding_nodes(kg_svc):
    """Xác thực KG nạp đầy đủ các mã FIND_* chuẩn hóa."""
    g = kg_svc.graph
    assert g.has_node("FIND_PNEUMOPERITONEUM_FREE_AIR")
    assert g.has_node("FIND_ECG_PROLONGED_QT")
    assert g.has_node("FIND_LUNG_CONSOLIDATION_RIGHT")

    node_data = g.nodes["FIND_PNEUMOPERITONEUM_FREE_AIR"]
    assert node_data.get("node_type") == "ImagingFinding"
    assert node_data.get("surgical_urgency") is True
    assert "liềm hơi dưới hoành" in node_data.get("vi_aliases", [])


def test_kg_cls_triggers_edges(kg_svc):
    """Xác thực cạnh CLS_TRIGGERS_ACTION và logic phanh an toàn."""
    triggers = kg_svc.get_cls_triggers("FIND_ECG_PROLONGED_QT")
    assert len(triggers) == 1
    tr = triggers[0]
    assert tr["action"] == "BLOCK"
    assert "J01MA12" in tr["blocked_atc_codes"]  # Levofloxacin
    assert tr["min_authority_tier"] == "TIER_A"
    assert tr["tier_c_action"] == "PENDING_CLINICIAN_CONFIRM"


def test_surgery_pharmacology_conflict_resolutions(kg_svc):
    """Xác thực độ chuẩn xác dược lý trong giải quyết xung đột Ngoại khoa:
    DAPT tách biệt tuyệt đối với DOAC và Warfarin."""
    conflicts = kg_svc.get_conflict_resolutions("surgery")
    assert len(conflicts) >= 5

    conf_by_id = {c["conflict_id"]: c for c in conflicts}

    # 1. Warfarin -> Vitamin K1 / 4F-PCC
    warfarin = conf_by_id["CONF-SURG-WARFARIN"]
    assert "Phytomenadione (Vitamin K1)" in warfarin["reversal_protocol"]["antidotes"]
    assert "Idarucizumab" in warfarin["reversal_protocol"]["contraindicated_antidotes"]

    # 2. Dabigatran -> Idarucizumab
    dabigatran = conf_by_id["CONF-SURG-DABIGATRAN"]
    assert "Idarucizumab (Praxbind)" in dabigatran["reversal_protocol"]["antidotes"]

    # 3. Factor Xa -> Andexanet / 4F-PCC
    factor_xa = conf_by_id["CONF-SURG-FACTOR-XA"]
    assert "Andexanet alfa" in factor_xa["reversal_protocol"]["antidotes"]

    # 4. Heparin -> Protamine
    heparin = conf_by_id["CONF-SURG-HEPARIN"]
    assert "Protamine sulfate" in heparin["reversal_protocol"]["antidotes"]

    # 5. DAPT -> Platelet transfusion & MDT Hemostasis (NO antidote)
    dapt = conf_by_id["CONF-SURG-DAPT"]
    assert dapt["priority"] == "SURGICAL_HEMOSTASIS_PLATELET"
    assert "Truyền khối tiểu cầu (Platelet transfusion)" in dapt["reversal_protocol"]["antidotes"]
    assert "KHÔNG có chất giải độc đặc hiệu" in dapt["reversal_protocol"]["clinical_warning"]

