"""Kiem thu tich hop CP03 Hybrid RAG & CareNoteDrafterAgent trong CarePulse."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.blackboard import EncounterBlackboard
from core.agents.clinical.care_note_drafter import CareNoteDrafterAgent
from core.agents.pipeline import default_pipeline
from core.clinical_domains.nursing.care_plan_kb import CarePlanKnowledgeBase
from core.clinical_domains.nursing.rag.bm25_index import BM25Index
from core.clinical_domains.nursing.rag import (
    CP03KnowledgeRepository,
    FaissVectorStore,
    HybridRRFStrategy,
    NursingCareService,
    NursingLLMConfig,
    NursingLLMGateway,
    NursingLLMResponse,
    NursingPromptBuilder,
    RetrievalConfig,
    classify_intervention_authority,
    reorder_lost_in_middle,
)
from core.clinical_domains.nursing.rag.text_utils import (
    expand_medical_query,
    load_clinical_dictionary,
    normalize_vi,
)


class _DeterministicEmbedder:
    """Embedder gia lap xac dinh (khong can tai model khi chay CI/unit test)."""

    model_name = "deterministic-test"

    def __init__(self, dim: int = 32):
        self.dim = dim

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        for tok in text.lower().split():
            h = sum(ord(ch) for ch in tok) % self.dim
            v[h] += 1.0
        norm = float(np.linalg.norm(v))
        return v / norm if norm > 0 else v

    def encode(self, texts: list[str], show_progress: bool = False) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts], axis=0)

    def encode_query(self, query: str) -> np.ndarray:
        return self._vec(query)


def test_order_for_llm_exact_1_3_5_4_2():
    items = ["c1", "c2", "c3", "c4", "c5"]
    assert reorder_lost_in_middle(items) == ["c1", "c3", "c5", "c4", "c2"]
    assert reorder_lost_in_middle(["a", "b"]) == ["a", "b"]
    assert reorder_lost_in_middle(["a", "b", "c"]) == ["a", "c", "b"]
    assert reorder_lost_in_middle(["a", "b", "c", "d"]) == ["a", "c", "d", "b"]

    # Kiem tra mo rong dong voi top-k lon (top-7, top-10 khong bi gioi han hardcode)
    top7 = [f"doc_{i}" for i in range(1, 8)]
    assert reorder_lost_in_middle(top7) == ["doc_1", "doc_3", "doc_5", "doc_7", "doc_6", "doc_4", "doc_2"]

    top10 = [f"d{i}" for i in range(1, 11)]
    assert reorder_lost_in_middle(top10) == ["d1", "d3", "d5", "d7", "d9", "d10", "d8", "d6", "d4", "d2"]


def test_repository_and_care_plan_kb_nic_noc_codes():
    repo = CP03KnowledgeRepository()
    stats = repo.stats()
    assert stats["total_chunks"] > 100
    assert "qt01" in stats["structured_procedures"]
    assert "qt03" in stats["structured_procedures"]
    assert "qt04" in stats["structured_procedures"]

    # Kiem tra ban sua cot ma / ten_en trong CarePlanKnowledgeBase
    kb = CarePlanKnowledgeBase()
    plan = kb.load_procedure("qt01")
    assert plan is not None
    nic_codes = [
        nh["ma_nic"]
        for cd in plan["chan_doan"]
        for mt in cd["muc_tieu"]
        for nh in mt["nhom_can_thiep"]
        if nh.get("ma_nic")
    ]
    assert len(nic_codes) > 0, "Phai doc duoc ma_nic tu cot `ma` cua chu_thich.csv"


def test_out_of_domain_guard_prevents_cardiology_mismatch():
    repo = CP03KnowledgeRepository()

    # Ca tieu chay nhiem trung (A09.0) -> ngoai pham vi qt01/qt03/qt04
    ood = repo.lookup_structured_candidates("tieu chay phan long sot nhe", icd10="A09.0")
    assert ood["in_domain"] is False
    assert ood["quy_trinh"] == ""
    assert ood["chan_doan_ung_vien"] == []

    # Ca COPD dot cap (J44.1) -> trong pham vi qt01
    in_dom = repo.lookup_structured_candidates("kho tho tang tiet dom spo2 giam", icd10="J44.1")
    assert in_dom["in_domain"] is True
    assert in_dom["quy_trinh"].startswith("qt01")
    assert len(in_dom["chan_doan_ung_vien"]) >= 1


def test_hybrid_retriever_with_faiss_and_13542_order(tmp_path: Path):
    repo = CP03KnowledgeRepository()
    embedder = _DeterministicEmbedder(dim=32)

    # Retriever chi nhan chi muc phu du toan kho CP03 (ca chunk OCR nhap); BM25 dung san vao thu muc tam
    store = FaissVectorStore(tmp_path / "faiss_idx")
    build_info = store.build_or_update(repo.chunks, embedder=embedder, model_name=embedder.model_name)
    assert build_info["total_vectors"] == len(repo.chunks)
    BM25Index.build(repo.chunks, qt_titles=repo.qt_titles).save(tmp_path / "bm25_idx")

    retriever = HybridRRFStrategy(
        repo,
        index_dir=tmp_path / "faiss_idx",
        bm25_dir=tmp_path / "bm25_idx",
        embedder=embedder,  # type: ignore[arg-type]
        config=RetrievalConfig(rapidfuzz_top_n=50, rrf_k=40, rrf_top_k=5, include_ocr_draft=False),
    )
    res = retriever.retrieve("kho tho tang tiet dom benh phoi tac nghen man tinh", quy_trinh="qt01")

    assert res["mode"] == "hybrid_faiss_bm25_rrf"
    assert res["rrf_k"] == 40
    assert len(res["ranked"]) == 5
    assert res["order_pattern"] == [1, 3, 5, 4, 2]
    assert [c["rank"] for c in res["llm_ordered"]] == [1, 3, 5, 4, 2]
    assert all(c["trang_thai"] != "nhap_ocr_chua_kiem" for c in res["ranked"])
    assert all(c["carepulse_source_id"] for c in res["ranked"])


def test_prompt_builder_sliding_window_and_order():
    builder = NursingPromptBuilder()
    history = [
        {"timestamp": "2026-11-05T07:00:00+07:00", "note": "Ca 1"},
        {"timestamp": "2026-11-05T14:00:00+07:00", "note": "Ca 2"},
        {"timestamp": "2026-11-05T21:00:00+07:00", "note": "Ca 3"},
        {"timestamp": "2026-11-06T07:00:00+07:00", "note": "Hien tai (phai bi loc)"},
        {"timestamp": "2026-11-06T15:00:00+07:00", "note": "Tuong lai (phai bi loc)"},
    ]
    filtered = builder.filter_history_before(history, as_of="2026-11-06T07:00:00+07:00", max_entries=4)
    assert [h["note"] for h in filtered] == ["Ca 1", "Ca 2", "Ca 3"]

    chunks_ranked = [
        {"id": f"c{i}", "rank": i, "module": "m2", "tieu_de": f"T{i}", "noi_dung": f"Body {i}", "nguon": {}}
        for i in range(1, 6)
    ]
    _, user_prompt = builder.build_messages(
        mode="phieu_cham_soc",
        user_query="Soan phieu cham soc",
        llm_ordered_chunks=chunks_ranked,
        as_of="2026-11-06T07:00:00+07:00",
        history_entries=history,
    )
    pos_c1 = user_prompt.index("ID=c1")
    pos_c3 = user_prompt.index("ID=c3")
    pos_c5 = user_prompt.index("ID=c5")
    pos_c4 = user_prompt.index("ID=c4")
    pos_c2 = user_prompt.index("ID=c2")
    assert pos_c1 < pos_c3 < pos_c5 < pos_c4 < pos_c2


def test_nursing_llm_gateway_airlock_scrubs_pii():
    captured: dict[str, str] = {}

    class _CapturingGateway(NursingLLMGateway):
        def is_available(self) -> bool:
            return True

        def _call_chat_completion(self, *, clean_prompt, clean_system, json_mode, temperature=None, max_output_tokens=None):
            captured["prompt"] = clean_prompt
            captured["system"] = clean_system
            return NursingLLMResponse(content='{"ok": true}', model="mock", usage={})

    gw = _CapturingGateway(NursingLLMConfig(api_key="dummy", model="mock"))
    gw.generate_structured("Bệnh nhân Nguyễn Văn An, SĐT 0912345678, CCCD 079090012345 bị khó thở.")
    assert "0912345678" not in captured["prompt"]
    assert "079090012345" not in captured["prompt"]
    assert "Nguyễn Văn An" not in captured["prompt"]


def test_care_note_clinical_context_keeps_only_schema_fields():
    """Khóa định danh trong clinical_context (họ tên, SĐT, địa chỉ) không bao giờ vào prompt LLM."""
    captured: dict[str, str] = {}

    class _CapturingGateway(NursingLLMGateway):
        def is_available(self) -> bool:
            return True

        def _call_chat_completion(self, *, clean_prompt, clean_system, json_mode, temperature=None, max_output_tokens=None):
            captured["prompt"] = clean_prompt
            return NursingLLMResponse(content="", model="mock", usage={}, degraded=True)

    service = NursingCareService(llm_gateway=_CapturingGateway(NursingLLMConfig(api_key="dummy", model="mock")))
    service.draft_care_note(
        user_query="Theo dõi người bệnh viêm phổi",
        mode="qa",
        clinical_context={
            "patient_name": "Tran Thi Lan", "phone": "0912 345 678", "address": "12 Duong So 1",
            "age": 72, "gender": "female", "icd10": "J18.9", "vitals": {"spo2": 93, "ghi_chu": "Tran Thi Lan"},
        },
    )
    prompt = captured["prompt"]
    assert "Tran Thi Lan" not in prompt and "0912 345 678" not in prompt and "12 Duong So 1" not in prompt
    assert "J18.9" in prompt and '"spo2": 93' in prompt


def test_care_note_service_safe_mode_authority_and_iv_guard():
    class _StubGateway(NursingLLMGateway):
        def __init__(self, payload: dict):
            super().__init__(NursingLLMConfig(api_key="dummy", model="stub-model"))
            self._payload = payload

        def is_available(self) -> bool:
            return True

        def _call_chat_completion(self, *, clean_prompt, clean_system, json_mode, temperature=None, max_output_tokens=None):
            return NursingLLMResponse(
                content=json.dumps(self._payload, ensure_ascii=False),
                model="stub-model",
                usage={"total_tokens": 120},
            )

    # 1. Kiem tra Out-of-Domain stripping + IV cannula warning + ORDER_REQUIRED detection
    bad_llm_output = {
        "phieu": {
            "ten_phieu": "PHIẾU CHĂM SÓC",
            "nguoi_ghi": "Điều dưỡng",
            "mau_so": "MS: 09/BV-01",
            "phieu_so": "[MASKED]",
            "so_vao_vien": "[MASKED]",
        },
        "nguoi_benh": {
            "ho_ten": "[MASKED]",
            "tuoi": "[MASKED]",
            "gioi": "Nữ",
            "so_giuong": "[MASKED]",
            "buong": "[MASKED]",
            "chan_doan": "Tiêu chảy nhiễm trùng (A09.0)",
        },
        "quy_trinh_tham_chieu": "qt04_can_thiep_mach_vanh",  # LLM gan ep sai -> phai bi tu dong go
        "dong": [
            {
                "ngay": "06/11/2026",
                "gio": "07:00",
                "loai": "ban_giao_tua",
                "theo_doi_dien_bien": ["Người bệnh tỉnh, không sốt, hết tiêu chảy."],
                "thuc_hien_y_lenh_cham_soc": [
                    "Bàn giao tình trạng người bệnh và dấu hiệu sinh tồn.",
                    "Chăm sóc kim luồn đang lưu và duy trì tốc độ truyền dịch.",
                    "Cho người bệnh uống thuốc kháng sinh 500mg.",
                ],
                "ky_ten": "[MASKED]",
                "lien_ket": {"chan_doan": ["qt04.cd2"], "hanh_dong": [], "luong_gia": []},
            }
        ],
    }
    service = NursingCareService(llm_gateway=_StubGateway(bad_llm_output))
    res = service.draft_care_note(
        user_query="Bàn giao ca sáng",
        mode="phieu_cham_soc",
        current_note="Tỉnh, tiếp xúc tốt, không sốt.",
        history_entries=[{"timestamp": "2026-11-05T20:00:00+07:00", "note": "Đã rút kim luồn tĩnh mạch ngoại vi."}],
        icd10="A09.0",
        as_of="2026-11-06T07:00:00+07:00",
        loai_ghi="ban_giao_tua",
    )

    assert res["in_domain"] is False
    assert res["phieu_cham_soc"]["quy_trinh_tham_chieu"] == ""
    assert res["phieu_cham_soc"]["dong"][0]["lien_ket"]["chan_doan"] == []
    assert res["schema_errors"] == []
    assert any("duong truyen" in normalize_vi(w) or "đường truyền" in w.lower() for w in res["warnings"])
    assert any(f["authority"] == "ORDER_REQUIRED" for f in res["authority_flags"])
    assert classify_intervention_authority("Theo dõi mạch, nhiệt độ, huyết áp mỗi 4 giờ")["authority"] == "AUTONOMOUS"
    assert classify_intervention_authority("Truyền dịch NaCl 0.9% 500ml")["authority"] == "ORDER_REQUIRED"


def test_clinical_dictionary_no_numeric_or_false_acronym_expansion():
    """Đảm bảo từ điển RAG lâm sàng không chứa số thuần túy hoặc làm méo mó truy vấn tìm kiếm."""
    dictionary = load_clinical_dictionary()
    # 1. Tuyệt đối không chứa số thuần túy (như 65, 10, 2017)
    numeric_keys = [k for k in dictionary.keys() if k.isdigit()]
    assert numeric_keys == [], f"Phát hiện số thuần túy trong từ điển RAG: {numeric_keys}"

    # 2. Không mở rộng sai tuổi người bệnh sang bệnh học
    q_age = expand_medical_query("Người bệnh 65 tuổi khó thở")
    assert "65" in q_age
    assert "viem phoi mac phai cong dong" not in q_age

    # 3. Không mở rộng sai liều lượng/đơn vị thuốc
    q_dose = expand_medical_query("Tiêm 10 U insulin theo y lệnh")
    assert "10" in q_dose
    assert "ngo doc histamine" not in q_dose

    # 4. Mở rộng chính xác các từ viết tắt y khoa thực thụ
    q_copd = expand_medical_query("Người bệnh COPD vào viện")
    assert "copd benh phoi tac nghen man tinh" in q_copd

    q_icd = expand_medical_query("chẩn đoán j18.9")
    assert "j18.9 viem phoi mac phai cong dong khong dac hieu" in q_icd


def test_care_note_drafter_agent_through_default_pipeline():
    agent = CareNoteDrafterAgent(use_llm=False)
    blackboard = EncounterBlackboard(
        confirmed_diagnosis="J44.1",
        diagnosis_title="Đợt cấp COPD",
        chief_complaint="Khó thở tăng, ho khạc đờm đục",
        vitals={"spo2": 91, "rr": 26, "temp": 37.8},
        metadata={
            "current_nursing_note": "Người bệnh khó thở nhẹ, SpO2 91% khí phòng, ho đờm đặc.",
            "as_of": "2026-11-06T07:00:00+07:00",
            "loai_ghi": "nhan_ca",
        },
    )
    result = default_pipeline.execute_agent(agent, blackboard)
    assert result.agent_id == "nurse.care_note_drafter"
    assert result.human_review_required is True
    assert result.data["in_domain"] is True
    assert result.data["phieu_cham_soc"]["phieu"]["mau_so"] == "MS: 09/BV-01"
    assert result.data["schema_errors"] == []
    assert result.provenance["order_pattern"] == [1, 3, 5, 4, 2]
    assert blackboard.get_result("nurse.care_note_drafter") is not None


def test_care_plans_router_new_and_legacy_endpoints():
    client = TestClient(app)

    # Legacy endpoints van hoat dong binh thuong
    r_list = client.get("/api/v1/care-plans")
    assert r_list.status_code == 200
    assert len(r_list.json()["procedures"]) >= 3

    r_qt01 = client.get("/api/v1/care-plans/qt01")
    assert r_qt01.status_code == 200
    assert r_qt01.json()["quy_trinh"]["id"] == "qt01"

    # New additive endpoints (khong bi xung dot voi /{qt_id})
    r_status = client.get("/api/v1/care-plans/retrieval-status")
    assert r_status.status_code == 200
    assert "retriever" in r_status.json()

    r_hybrid = client.get("/api/v1/care-plans/hybrid-search", params={"q": "phù phổi cấp", "limit": 5})
    assert r_hybrid.status_code == 200
    body = r_hybrid.json()
    assert len(body["ranked"]) == 5
    assert body["order_pattern"] == [1, 3, 5, 4, 2]

    r_draft = client.post(
        "/api/v1/care-plans/draft-note",
        json={
            "user_query": "Soạn ghi nhận nhận ca sáng",
            "mode": "phieu_cham_soc",
            "current_note": "Người bệnh tỉnh, khó thở nhẹ, SpO2 92%.",
            "icd10": "J44.1",
            "as_of": "2026-11-06T07:00:00+07:00",
            "loai_ghi": "nhan_ca",
            "use_llm": False,
        },
    )
    assert r_draft.status_code == 200
    draft = r_draft.json()
    assert draft["phieu_cham_soc"]["phieu"]["mau_so"] == "MS: 09/BV-01"
    assert draft["schema_errors"] == []
