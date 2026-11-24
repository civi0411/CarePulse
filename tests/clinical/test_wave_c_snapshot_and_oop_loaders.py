"""
Wave C Test Suite: ClinicalSnapshot (Frozen Read-Model) & OOP KG Block Loaders.

Kiểm chứng các cải tiến kiến trúc OOP trong Wave C:
1. ClinicalSnapshot:
   - Bản chụp trạng thái lâm sàng bất biến (Immutable Frozen Read-Model).
   - Bảo vệ chống side-effects và race conditions giữa các Clinical Agents.
   - Kiểm tra validation error khi cố ý thay đổi trạng thái sau khi đã snapshot.
2. IKGBlockLoader:
   - Kiểm tra các loader hướng đối tượng nạp tri thức độc lập vào MultiDiGraph:
     + PharmacyKGLoader (DDI, Renal, Classes, Pregnancy, BHYT)
     + NursingKGLoader (NANDA, NIC hourly tasks)
     + OrderSetKGLoader (Clinical Order Sets 11b)
"""
from pathlib import Path
import networkx as nx
import pytest
from pydantic import ValidationError

from core.domain.encounter import Encounter, ClinicalSnapshot, ClinicalDiagnosis, ClinicalOrder
from core.infrastructure.kg.loaders import (
    PharmacyKGLoader,
    NursingKGLoader,
    OrderSetKGLoader,
)


def test_clinical_snapshot_immutability_and_fidelity():
    """Kiểm tra ClinicalSnapshot phản ánh trung thực trạng thái ca bệnh và bất biến."""
    enc = Encounter(
        encounter_id="ENC-SNAP-01",
        patient_id="PAT-SNAP-01",
        patient_name="Phạm Văn C",
        age=58,
        gender="male",
        vitals={"sbp": 140, "dbp": 90, "hr": 84, "spo2": 95, "rr": 20, "temp": 37.5},
        lab_results={"creatinine": 115.0, "egfr": 58.0, "crp": 25.0},
        symptoms=["symp-fever", "symp-cough"],
        active_medications=["Amlodipine 5mg", "Metformin 500mg"],
        allergies=["Penicillin"],
        comorbidities=["Tăng huyết áp", "Đái tháo đường type 2"],
    )
    enc.primary_diagnosis = ClinicalDiagnosis(
        icd10="J18.9",
        title="Viêm phổi",
        condition_name_vi="Viêm phổi mắc phải cộng đồng",
        status="active",
        confidence=0.88,
    )

    snapshot = enc.to_snapshot()

    assert isinstance(snapshot, ClinicalSnapshot)
    assert snapshot.encounter_id == "ENC-SNAP-01"
    assert snapshot.patient_id == "PAT-SNAP-01"
    assert snapshot.age == 58
    assert snapshot.vitals["sbp"] == 140
    assert snapshot.labs["creatinine"] == 115.0
    assert "Amlodipine 5mg" in snapshot.active_medications
    assert snapshot.primary_diagnosis.icd10 == "J18.9"
    assert len(snapshot.timestamp) > 0

    # Kiểm tra tính bất biến (Frozen Read-Model): Không cho phép gán thuộc tính mới
    with pytest.raises(ValidationError):
        snapshot.age = 60  # Frozen instance không thể sửa


def test_pharmacy_kg_loader_execution():
    """Kiểm tra PharmacyKGLoader nạp đúng các edges DDI, Renal, Pregnancy vào đồ thị."""
    loader = PharmacyKGLoader()
    assert loader.block_name == "pharmacy"

    G = nx.MultiDiGraph()
    base_path = Path("knowledge")
    loader.load(G, base_path)

    # Đồ thị phải có node thuốc và các edges tương tác
    assert G.number_of_nodes() >= 30
    assert G.number_of_edges() >= 30

    # Kiểm tra có quan hệ INTERACTS_WITH và DOSE_ADJUSTED_FOR
    edge_relations = {d.get("relation") for _, _, d in G.edges(data=True)}
    assert "INTERACTS_WITH" in edge_relations
    assert "DOSE_ADJUSTED_FOR" in edge_relations
    assert "BYT_5948_CONTRAINDICATED" in edge_relations


def test_nursing_kg_loader_execution():
    """Kiểm tra NursingKGLoader nạp đúng quy trình điều dưỡng và lịch chăm sóc."""
    loader = NursingKGLoader()
    assert loader.block_name == "nursing"

    G = nx.MultiDiGraph()
    base_path = Path("knowledge")
    loader.load(G, base_path)

    assert G.number_of_nodes() > 10
    edge_relations = {d.get("relation") for _, _, d in G.edges(data=True)}
    assert "TRIGGERS" in edge_relations
    assert "SCHEDULES" in edge_relations


def test_order_set_kg_loader_execution():
    """Kiểm tra OrderSetKGLoader nạp đúng các y lệnh chuẩn 11b."""
    loader = OrderSetKGLoader()
    assert loader.block_name == "order_sets"

    G = nx.MultiDiGraph()
    base_path = Path("knowledge")
    loader.load(G, base_path)

    assert G.number_of_nodes() > 10
    edge_relations = {d.get("relation") for _, _, d in G.edges(data=True)}
    assert "INCLUDES_ORDER" in edge_relations
