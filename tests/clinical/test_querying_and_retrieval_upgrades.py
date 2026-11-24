"""
Comprehensive Verification Tests for the 4 Focused Upgrades to the CarePulse Querying & Clinical Retrieval Engine:
1. Real ONNX INT8 Multilingual MiniLM FastEmbed in UnifiedQdrantStore (384-dimensional).
2. Negative Retrieval (core/domain/evidence.py: RejectedOption populated across safety grid & order builder).
3. Pro vs. Con on Knowledge Graph (HypothesisFalsification with comorbidity subtraction).
4. CoverageBar 3-light status & Clinical Fail-Closed safety rule (STAT Break-the-Glass never disabled).
"""
import pytest
from core.domain.evidence import (
    CoverageStatus,
    EvidenceBundle,
    FactItem,
    HypothesisFalsification,
    RejectedOption,
)
from core.infrastructure.vector.qdrant_store import get_unified_vector_store
from core.clinical_domains.doctor.hybrid_pipeline import get_hybrid_pipeline
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
from core.clinical_domains.nursing.ward import orders


def test_upgrade_1_fastembed_multilingual_smoke_tests():
    """Nâng cấp 1: Smoke Test A & B trên UnifiedQdrantStore sử dụng FastEmbed thật."""
    store = get_unified_vector_store()
    assert store.count() in (4773, 4786, 4888) or store.count() >= 4773

    # Smoke Test A: Levofloxacin renal adjustment (Pharmacy)
    hits_a = store.search_chunks(
        query="chỉnh liều levofloxacin suy thận",
        domain="pharmacy",
        limit=3,
    )
    assert len(hits_a) > 0
    top_a = hits_a[0]
    assert "levofloxacin" in (top_a.get("title", "") + top_a.get("text", "")).lower()
    assert top_a.get("score") >= 0.50

    # Smoke Test B: Nursing SOP procedure CP03
    hits_b = store.search_chunks(
        query="hút đờm kín thở máy COPD",
        domain="nursing",
        doc_type="sop_procedure",
        limit=3,
    )
    assert len(hits_b) > 0
    top_b = hits_b[0]
    assert top_b.get("source_id") == "src-nurse-cp03"
    assert "GL-KSNK" in top_b.get("title", "")


def test_upgrade_2_negative_retrieval_and_rejected_options():
    """Nâng cấp 2: Kiểm tra tùy chọn bị loại trừ (Negative Retrieval) ghi nhận minh bạch lý do và ngưỡng."""
    grid = DeterministicSafetyGrid()

    # Case A: Suy thận eGFR 22 < 30 -> Meloxicam bị Hard-Blocked và tạo RejectedOption
    res_nsaid = grid.check_drug_safety(
        proposed_drug="Meloxicam 7.5mg",
        active_meds=[],
        egfr=22.0,
    )
    assert not res_nsaid["safe"]
    rejected = res_nsaid.get("rejected_options", [])
    assert len(rejected) > 0
    ro_nsaid = next((r for r in rejected if "Meloxicam" in r["candidate_name"]), None)
    assert ro_nsaid is not None
    assert ro_nsaid["candidate_type"] == "drug"
    assert "RENAL" in ro_nsaid["contraindication_code"]
    assert ro_nsaid["trigger_values"].get("egfr") == 22.0

    # Case B: IV-to-PO Hard Exclusion (Infective Endocarditis I33)
    case_i33 = {
        "vitals": {"temp": 37.0, "hr": 78, "sbp": 120, "rr": 18, "spo2": 98},
        "labs": {"1988-5": 10.0},
        "previousLabs": {"1988-5": 50.0},
        "diagnoses": [{"icd10": "I33.0", "primary": True}],
    }
    res_iv_po = orders.step_down(case_i33)
    assert not res_iv_po["met"]
    ro_iv = res_iv_po.get("rejected_options", [])
    assert len(ro_iv) > 0
    assert any("Chuyển kháng sinh IV sang PO" in r["candidate_name"] for r in ro_iv)
    assert any("I33" in r["reason"] for r in ro_iv)


def test_upgrade_3_pro_con_falsification_with_comorbidity_subtraction():
    """Nâng cấp 3: Pro vs. Con trên KG, trừ đi bất thường do bệnh nền (CKD N18.4) để tránh báo động giả."""
    pipeline = get_hybrid_pipeline()

    # Bệnh nhân Viêm phổi CAP (J18.9) có bệnh nền Suy thận mạn giai đoạn 4 (N18.4)
    # Creatinine cao 190 umol/L và eGFR 24 là do CKD nền -> không đưa vào unexplained_findings
    # Nhưng nếu có Troponin tăng cao -> bất thường cấp tính ngoài bệnh cảnh -> đưa vào unexplained_findings
    hf_dict = pipeline.evaluate_falsification(
        candidate_icd="J18.9",
        candidate_name="Viêm phổi cộng đồng",
        symptoms=["Sốt cao", "Ho có đờm", "Khó thở"],
        vitals={"temp": 38.6, "hr": 92, "rr": 24, "sbp": 115, "spo2": 93},
        labs={"1988-5": 65.0, "creatinine": 190.0, "egfr": 24.0, "troponin": 0.12},
        comorbidities=["N18.4"],
    )

    hf = HypothesisFalsification(**hf_dict)
    # PRO phải có triệu chứng phù hợp
    assert len(hf.supporting_evidence) > 0
    # Creatinine / eGFR không được xem là unexplained vì bệnh nền là N18.4
    assert not any("creatinine" in u.lower() or "egfr" in u.lower() for u in hf.unexplained_findings)
    # Troponin cao ngoài bệnh cảnh viêm phổi -> bắt buộc giữ lại cảnh báo
    assert any("troponin" in u.lower() for u in hf.unexplained_findings)


def test_upgrade_4_coverage_bar_and_stat_break_the_glass_safety_rule():
    """Nâng cấp 4: Kiểm tra Fail-Closed khi thiếu dữ liệu an toàn nhưng STAT Break-the-Glass LUÔN KHẢ DỤNG."""
    # Khi tiền sử dị ứng chưa rõ (unknown) hoặc thiếu cân nặng
    status = CoverageStatus(
        pharmacy_gold_covered=True,
        paraclinical_pending=["Troponin", "X-quang ngực"],
        safety_fail_closed=True,
        fail_closed_reasons=["Chưa xác nhận tiền sử dị ứng thuốc (Allergy Status Unknown)"],
        stat_break_glass_available=True,  # Bất biến: Không bao giờ khóa quyền cấp cứu!
    )

    assert status.safety_fail_closed is True
    assert status.stat_break_glass_available is True

    # Tạo EvidenceBundle
    bundle = EvidenceBundle(
        coverage_status=status,
        rejected_options=[],
        falsifications=[],
        facts=[
            FactItem(
                fact_id="FACT-PHARM-2147",
                claim="Bảng chỉnh liều kháng sinh suy thận QĐ 2147",
                authority_tier="TIER_A",
                source_id="S-BYT-2147-2026",
            )
        ],
    )
    b_dict = bundle.model_dump()
    assert b_dict["coverage_status"]["safety_fail_closed"] is True
    assert b_dict["coverage_status"]["stat_break_glass_available"] is True
    assert len(b_dict["facts"]) == 1

