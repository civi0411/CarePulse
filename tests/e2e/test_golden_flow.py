"""
Golden Characterization Tests for CarePulse (Phase 0 Baseline Freeze).
Khóa cứng hành vi chuẩn của toàn bộ hệ thống (Doctor Orchestrator, Nurse Assistant,
Pharmacist Safety / Chat, và Knowledge Graph) trước khi thực hiện tái cấu trúc.
"""
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.context import ClinicalContext
from core.agents.orchestrator import ClinicalOrchestrator
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.kg.service import kg_service
from core.clinical_domains.nursing.assistant.agent import NurseAssistant
from core.clinical_domains.nursing.routing import GENERAL, Prediction, TaskClassifier, TaskRouter, load_routing_config
from core.clinical_domains.pharmacy.safety_grid import safety_grid

client = TestClient(app)


@pytest.fixture
def golden_pneumonia_context() -> ClinicalContext:
    """Bệnh nhân mẫu Viêm phổi mắc phải cộng đồng (CAP) - Nguyễn Văn An (67t)."""
    return ClinicalContext(
        patient_id="V2611-0042",
        encounter_id="enc-V2611-0042-01",
        patient_name="Nguyễn Văn An",
        age=67,
        gender="male",
        chief_complaint="Sốt 3 ngày, ho khạc đờm mủ đục, khó thở tăng dần",
        symptoms=["Sốt cao", "Ho đờm", "Khó thở"],
        vitals={"temp": 38.8, "hr": 102, "sbp": 118, "dbp": 72, "rr": 26, "spo2": 93},
        active_medications=["Warfarin 3mg"],
        allergies=["Penicillin"],
        lab_results={"crp": 86.0, "wbc": 14.2, "egfr": 48.0, "inr": 2.45, "bun": 6.8},
        confirmed_diagnosis="J18.9",
        treatment_day=1,
    )


def test_golden_doctor_admission_and_treatment_flow(golden_pneumonia_context):
    """
    Kịch bản Vàng 1 (Bác sĩ):
    - Khởi chạy Stage chẩn đoán -> Trả về kết quả CURB-65 và đề xuất mã ICD-10 J18.9 tại GATE_3.
    - Bác sĩ phê duyệt GATE_3.
    - Khởi chạy Stage điều trị -> Sinh y lệnh thuốc và kế hoạch chăm sóc điều dưỡng tại GATE_4.
    """
    orch = ClinicalOrchestrator()

    # 1. Chẩn đoán (Stage 2: Diagnosis)
    step_diag = orch.step_stage("diagnosis", golden_pneumonia_context)
    assert step_diag["gate_id"] == "GATE_3"
    assert step_diag["gate_status"]["status"] == "PENDING"
    diag_res = step_diag["agent_result"]
    assert diag_res["data"]["curb65"]["score"] == 1
    assert diag_res["data"]["primary_diagnosis"]["icd10"] == "J18.9"
    assert len(diag_res["provenance"]["source_ids"]) > 0

    # 2. Bác sĩ duyệt GATE_3
    gate_3_approval = orch.approve_gate(
        gate_id="GATE_3",
        actor_role="attending_physician",
        actor_id="bs_minh_01"
    )
    assert gate_3_approval.status == "APPROVED"
    assert "bs_minh_01" in gate_3_approval.approved_by

    # 3. Y lệnh điều trị (Stage 3: Treatment)
    step_treat = orch.step_stage("treatment", golden_pneumonia_context)
    assert step_treat["gate_id"] == "GATE_4"
    assert "doctor_order_agent" in step_treat
    assert "nurse_planner_agent" in step_treat
    order_data = step_treat["doctor_order_agent"]["data"]
    assert len(order_data["recommended_orders"]) > 0


def test_golden_nurse_lookup_and_phi_scrub_flow():
    """
    Kịch bản Vàng 2 (Điều dưỡng):
    - Khử định danh dữ liệu người bệnh (Bất biến số 4).
    - Phân loại intent và tra cứu quy trình điều dưỡng chuẩn có trích dẫn nguồn.
    """
    raw_query = "Bệnh nhân Lê Văn Nam, SĐT 0987654321, hỏi năm thời điểm vệ sinh tay là gì?"
    redacted = pii_redactor.scrub(raw_query)

    # Đảm bảo PHI bị che giấu
    assert "Lê Văn Nam" not in redacted.text
    assert "0987654321" not in redacted.text
    assert len(redacted.found) >= 2

    # Tra cứu trợ lý điều dưỡng
    seen: list[str] = []

    class _Capture(TaskClassifier):
        def predict(self, text, tasks):
            seen.append(text)
            return Prediction("lookup", 1.0, {t.id: float(t.id == "lookup") for t in tasks}, 1.0)

    nurse = NurseAssistant(router=TaskRouter(load_routing_config(), _Capture()))
    assert nurse.router.route(redacted.text, GENERAL).task.id == "lookup"
    assert seen and all("Lê Văn Nam" not in s and "0987654321" not in s for s in seen), "chỉ câu đã lọc tới bộ phân loại"

    lookup_res = nurse.lookup("Năm thời điểm vệ sinh tay là gì?")
    assert lookup_res["found"] is True
    assert len(lookup_res["citations"]) > 0
    assert any("vb003" in c["sourceId"].lower() for c in lookup_res["citations"])


def test_golden_pharmacist_safety_grid_and_status(monkeypatch):
    """
    Kịch bản Vàng 3 (Dược sĩ & An toàn thuốc):
    - Bất biến số 1: Deterministic safety grid phát hiện tương tác nguy hiểm và dị ứng chéo.
    - Endpoint dược sĩ kiểm tra trạng thái hoạt động an toàn (hỗ trợ Graceful Degradation / Safe Mode).
    """
    # 1. Tương tác Levofloxacin + Warfarin -> Hard Block
    ddi_check = safety_grid.check_drug_safety(
        proposed_drug="Levofloxacin",
        active_meds=["Warfarin 3mg"],
        egfr=48.0
    )
    assert ddi_check["safe"] is False
    assert len(ddi_check["hard_blocks"]) > 0
    assert any("Warfarin" in b["mechanism"] or "warfarin" in str(b["drug_pair"]).lower() for b in ddi_check["hard_blocks"])

    # 2. Dị ứng chéo Ceftriaxone với Penicillin -> Cảnh báo
    allergy_check = safety_grid.check_allergy(
        drug="Ceftriaxone",
        allergies=["Penicillin"]
    )
    assert allergy_check["safe"] is True
    assert len(allergy_check["warnings"]) > 0
    assert any("penicillin" in w["allergy"].lower() for w in allergy_check["warnings"])

    # 3. Status endpoint của Dược sĩ (Safe Mode: ok hoặc degraded khi thiếu dependency Qdrant/BGE)
    # Giả lập kho tri thức chưa sẵn sàng: máy có data/pharmacist và .env sẽ nạp BGE-M3 thật và gửi câu hỏi ra LLM.
    from core.clinical_domains.pharmacy.rag import engine

    def unavailable():
        raise RuntimeError("kho tri thức chưa sẵn sàng")
    monkeypatch.setattr(engine, "get_engine", unavailable)

    res = client.get("/api/v1/pharmacist/chat/status")
    assert res.status_code == 200
    status_data = res.json()
    assert status_data["status"] in ["ok", "degraded"]

    # 4. Ask endpoint xử lý an toàn (Safe Mode: trả kết quả hoặc degraded hợp lệ)
    ask_res = client.post("/api/v1/pharmacist/chat/ask", json={
        "question": "Levofloxacin dùng chung Warfarin có an toàn không?",
        "order": ""
    })
    assert ask_res.status_code in [200, 503]
    if ask_res.status_code == 200:
        data = ask_res.json()
        assert "answer" in data or data.get("status") == "degraded"


def test_golden_knowledge_graph_traversal():
    """
    Kịch bản Vàng 4 (Knowledge Graph):
    - Đồ thị tri thức trả về thống kê node/edge đầy đủ.
    - Trích xuất subgraph tập trung vào bệnh lý Viêm phổi J18.9 có các liên kết lâm sàng.
    """
    stats = kg_service.get_stats()
    assert stats["total_nodes"] > 400
    assert stats["total_edges"] > 450

    subgraph = kg_service.get_subgraph(focus_node="J18.9", depth=1, max_nodes=20)
    assert subgraph["total_nodes"] >= 5
    assert subgraph["total_edges"] >= 5
    node_ids = {n["id"] for n in subgraph["nodes"]}
    assert "J18.9" in node_ids
