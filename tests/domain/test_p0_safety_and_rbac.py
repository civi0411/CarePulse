"""
Unit and Integration Tests for P0 Safety, RBAC Hard Invariants & Encounter Isolation.
Bảo vệ 7 Bất biến An toàn:
- Bất biến 1: 100% Deterministic Safety Grid
- Bất biến 2 & 6: Chặn đứng phê duyệt sai thẩm quyền (RBAC) & Sai thứ tự Human Gates
- Bất biến 5: Append-Only Event Store
"""
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.orchestrator import ClinicalOrchestrator
from core.domain.gates import GATE_ORDER
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid

client = TestClient(app)

@pytest.fixture
def fresh_orchestrator():
    return ClinicalOrchestrator()

# =========================================================================
# 1. RBAC & HUMAN GATE ORDER TESTS (BẤT BIẾN 2 & 6)
# =========================================================================

def test_pharmacist_role_code_is_not_normalized_to_physician(fresh_orchestrator):
    """Hồi quy: "doctor_drug" (ClinicalRole.PHARMACIST) chứa chuỗi "doc" nhưng là Dược sĩ, không được duyệt GATE_3."""
    assert ClinicalOrchestrator._normalize_role("doctor_drug") == "clinical_pharmacist"
    assert ClinicalOrchestrator._normalize_role("doctor_order") == "attending_physician"
    assert ClinicalOrchestrator._normalize_role("nurse") == "charge_nurse"
    assert ClinicalOrchestrator._normalize_role("doctor_unknown") == "doctor_unknown"
    with pytest.raises(PermissionError, match="không có thẩm quyền"):
        fresh_orchestrator.approve_gate(
            gate_id="GATE_3", actor_role="doctor_drug", actor_id="pharm_01", encounter_id="enc-test-rbac-pharm"
        )


def test_unauthorized_role_approval_rejected(fresh_orchestrator):
    """Bác sĩ duyệt GATE_6 (quyền Điều dưỡng) hoặc Điều dưỡng duyệt GATE_3 (quyền Bác sĩ) -> Phải ném ngoại lệ PermissionError."""
    # 1. Điều dưỡng cố ý duyệt GATE_3 (chẩn đoán)
    with pytest.raises(PermissionError, match="không có thẩm quyền"):
        fresh_orchestrator.approve_gate(
            gate_id="GATE_3",
            actor_role="charge_nurse",
            actor_id="nurse_lan_01",
            encounter_id="enc-test-rbac-1"
        )

    # 2. Bác sĩ cố ý duyệt GATE_6 (đi buồng sáng - thẩm quyền của Điều dưỡng)
    # Trước tiên phải duyệt GATE_3 và GATE_4 hợp lệ để không bị chặn bởi lỗi thứ tự
    fresh_orchestrator.approve_gate(
        gate_id="GATE_3",
        actor_role="attending_physician",
        actor_id="dr_minh",
        encounter_id="enc-test-rbac-1"
    )
    fresh_orchestrator.approve_gate(
        gate_id="GATE_4",
        actor_role="attending_physician",
        actor_id="dr_minh",
        encounter_id="enc-test-rbac-1"
    )
    with pytest.raises(PermissionError, match="không có thẩm quyền"):
        fresh_orchestrator.approve_gate(
            gate_id="GATE_6",
            actor_role="attending_physician",
            actor_id="dr_minh",
            encounter_id="enc-test-rbac-1"
        )

def test_out_of_order_gate_approval_rejected(fresh_orchestrator):
    """Cố ý phê duyệt GATE_5 (xuất viện) khi GATE_3/4/6 chưa duyệt -> Phải ném ngoại lệ ValueError."""
    with pytest.raises(ValueError, match="cổng tiên quyết.*chưa được duyệt"):
        fresh_orchestrator.approve_gate(
            gate_id="GATE_5",
            actor_role="attending_physician",
            actor_id="dr_minh",
            encounter_id="enc-order-001"
        )

def test_per_encounter_gate_isolation(fresh_orchestrator):
    """Encounter A duyệt GATE_3 KHÔNG ĐƯỢC làm thay đổi trạng thái GATE_3 của Encounter B."""
    enc_a = "enc-patient-alpha"
    enc_b = "enc-patient-beta"

    # Duyệt GATE_3 trên Encounter A
    res_a = fresh_orchestrator.approve_gate(
        gate_id="GATE_3",
        actor_role="attending_physician",
        actor_id="dr_alpha",
        encounter_id=enc_a
    )
    assert res_a.status == "APPROVED"

    # Kiểm tra Encounter B: GATE_3 vẫn phải là PENDING
    gates_b = fresh_orchestrator.get_gate_states(enc_b)
    assert gates_b["GATE_3"].status == "PENDING"
    assert len(gates_b["GATE_3"].approved_by) == 0

# =========================================================================
# 2. FASTAPI API HTTP STATUS CODE TESTS
# =========================================================================

def test_api_unauthenticated_gate_approval_returns_401():
    """Gọi API duyệt GATE_3 không có HMAC token -> Trả về HTTP 401 Unauthorized."""
    response = client.post("/api/v1/gates/GATE_3/approve", json={"payload": {"encounter_id": "enc-unauth"}})
    assert response.status_code == 401


def test_api_unauthorized_gate_approval_returns_403(bearer_headers):
    """Gọi API duyệt GATE_3 với vai trò NURSE -> Trả về HTTP 403 Forbidden."""
    payload = {"payload": {"encounter_id": "enc-api-rbac"}}
    response = client.post("/api/v1/gates/GATE_3/approve", json=payload, headers=bearer_headers("nurse", "nurse_01"))
    assert response.status_code == 403
    assert "thẩm quyền" in response.json()["detail"]


def test_api_out_of_order_gate_approval_returns_409(bearer_headers):
    """Gọi API duyệt GATE_5 khi GATE_3 chưa duyệt -> Trả về HTTP 409 Conflict."""
    payload = {"payload": {"encounter_id": "enc-api-order"}}
    response = client.post(
        "/api/v1/gates/GATE_5/approve",
        json=payload,
        headers=bearer_headers("attending_physician", "dr_01"),
    )
    assert response.status_code == 409
    assert "cổng tiên quyết" in response.json()["detail"].lower()

def test_api_clinical_nlp_endpoint():
    """Test endpoint bóc tách NLP triệu chứng và phủ định Medical NegEx."""
    payload = {
        "text": "Bệnh nhân sốt cao rét run, ho khạc đờm mủ đục, nhưng không đau ngực và chưa bao giờ khó thở."
    }
    response = client.post("/api/v1/clinical/nlp/extract", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "E_91" in data["positive_symptoms"]
    assert "E_77" in data["positive_symptoms"]
    assert "E_53" in data["negated_symptoms"]

# =========================================================================
# 3. EXTENDED DDI SAFETY GRID TESTS (DATA-DRIVEN RULES)
# =========================================================================

def test_metformin_iodinated_contrast_critical_ddi():
    """Test Metformin + Thuốc cản quang tiêm mạch -> CRITICAL HARD BLOCK (nguy cơ toan lactic)."""
    grid = DeterministicSafetyGrid()
    res = grid.check_drug_safety(proposed_drug="Iodinated_Contrast", active_meds=["Metformin"])
    assert res["safe"] is False
    assert len(res["hard_blocks"]) >= 1
    assert any("Metformin" in hb["drug_pair"] for hb in res["hard_blocks"])

def test_theophylline_ciprofloxacin_critical_ddi():
    """Test Ciprofloxacin + Theophylline -> CRITICAL HARD BLOCK (nguy cơ co giật và độc tính)."""
    grid = DeterministicSafetyGrid()
    res = grid.check_drug_safety(proposed_drug="Ciprofloxacin", active_meds=["Theophylline"])
    assert res["safe"] is False
    assert len(res["hard_blocks"]) >= 1
    assert "CYP1A2" in res["hard_blocks"][0]["mechanism"] or "Theophylline" in str(res["hard_blocks"])

def test_spironolactone_enalapril_major_warning():
    """Test Spironolactone + Enalapril -> MAJOR WARNING (tăng kali máu nặng)."""
    grid = DeterministicSafetyGrid()
    res = grid.check_drug_safety(proposed_drug="Enalapril", active_meds=["Spironolactone"])
    assert res["safe"] is True  # Không hard block
    assert len(res["warnings"]) >= 1
    assert any("Kali" in w.get("clinical_effect", "") or "Kali" in w.get("mechanism", "") for w in res["warnings"])
