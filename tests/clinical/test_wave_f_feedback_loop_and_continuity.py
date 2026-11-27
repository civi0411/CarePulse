"""
Wave F Test Suite: Clinical Feedback Loop, Multi-Encounter Continuity & Size Constraint.

Kiểm chứng các năng lực hoàn thiện hệ sinh thái CarePulse trong Wave F:
1. ClinicalFeedbackStore:
   - Thu thập phản hồi thực tế từ các Human Gates (GATE_3, GATE_4, GATE_6, GATE_5).
   - Tính toán tỷ lệ chấp nhận lâm sàng (AI Acceptance Rate) chuẩn xác.
   - Phân tích nguyên nhân chỉnh sửa (Override Reasons) hỗ trợ cải tiến phác đồ.
2. ContinuityEngine:
   - Theo dõi tính liên tục điều trị qua các đợt khám (Longitudinal Continuity).
   - Phát hiện nguy cơ tái nhập viện trong vòng 30 ngày (30-Day Readmission).
   - Truy hồi tiền sử kháng sinh 90 ngày và kế thừa Creatinine nền thực tế.
3. Knowledge Base Size Constraint:
   - Xác thực kích thước thư mục `knowledge/` nghiêm ngặt < 2.0 MB.
"""
from pathlib import Path
import pytest

from core.domain.encounter import Encounter, ClinicalDiagnosis, ClinicalOrder
from core.infrastructure.governance.feedback_loop import (
    ClinicalFeedbackStore,
    ClinicianAction,
)
from core.clinical_domains.doctor.continuity import ContinuityEngine


def test_clinical_feedback_store_and_acceptance_rate():
    """Kiểm tra ghi nhận phản hồi tại Human Gates và tính toán AI Acceptance Rate."""
    store = ClinicalFeedbackStore()

    # Ghi nhận 3 ca Bác sĩ duyệt nguyên bản (ACCEPTED)
    store.record_feedback(
        encounter_id="ENC-01",
        gate_id="GATE_4",
        actor_id="DR-01",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )
    store.record_feedback(
        encounter_id="ENC-02",
        gate_id="GATE_4",
        actor_id="DR-02",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )
    store.record_feedback(
        encounter_id="ENC-03",
        gate_id="GATE_4",
        actor_id="DR-03",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )

    # Ghi nhận 1 ca Bác sĩ điều chỉnh giảm liều do eGFR (MODIFIED)
    store.record_feedback(
        encounter_id="ENC-04",
        gate_id="GATE_4",
        actor_id="DR-01",
        actor_role="doctor",
        action=ClinicianAction.MODIFIED,
        override_reason="Chỉnh giảm liều Cefuroxime do eGFR giảm sâu",
    )

    # 3 / 4 = 75.0%
    rate = store.get_acceptance_rate("GATE_4")
    assert rate == 0.75

    analytics = store.get_analytics_summary()
    assert analytics["total_feedbacks"] == 4
    assert analytics["acceptance_rate"] == 0.75
    assert analytics["actions_breakdown"]["ACCEPTED"] == 3
    assert analytics["actions_breakdown"]["MODIFIED"] == 1
    assert len(analytics["common_override_reasons"]) >= 1
    assert "eGFR" in analytics["common_override_reasons"][0]["reason"]


def test_multi_encounter_continuity_30d_readmission_and_abx():
    """Kiểm tra phát hiện tái nhập viện 30 ngày và truy hồi tiền sử kháng sinh 90 ngày."""
    current_enc = Encounter(
        encounter_id="ENC-CURRENT",
        patient_id="PAT-CHRONIC-01",
        patient_name="Trần Văn D",
        age=68,
        gender="male",
        vitals={"sbp": 130, "hr": 80, "spo2": 95},
        symptoms=["symp-fever", "symp-cough"],
        lab_results={"creatinine": 160.0},  # Đang nghi ngờ AKI
    )

    # Đợt điều trị cách đây 12 ngày
    prior_enc = Encounter(
        encounter_id="ENC-PRIOR-01",
        patient_id="PAT-CHRONIC-01",
        patient_name="Trần Văn D",
        age=68,
        gender="male",
        lab_results={"creatinine": 95.0},  # Creatinine nền thực tế là 95
        orders=[
            ClinicalOrder(
                id="ord-abx-01",
                item_name="Ceftriaxone 1g IV",
                order_type="medication",
                intent="EMPIRICAL",
                status="active",
            ),
        ],
        # Giả lập ngày xuất viện cách đây 12 ngày
        metadata={"days_since_discharge": 12},
    )
    prior_enc.primary_diagnosis = ClinicalDiagnosis(
        icd10="J18.9",
        title="Viêm phổi",
        condition_name_vi="Viêm phổi mắc phải cộng đồng",
        status="active",
    )

    insights = ContinuityEngine.analyze_longitudinal_continuity(
        current_encounter=current_enc,
        prior_encounters=[prior_enc],
    )

    # 1. Phát hiện tái nhập viện 30 ngày
    assert insights.is_30d_readmission is True
    assert any("TÁI NHẬP VIỆN TRONG 30 NGÀY" in w for w in insights.continuity_warnings)

    # 2. Truy hồi tiền sử kháng sinh
    assert len(insights.prior_antibiotics_90d) > 0
    assert any("Ceftriaxone" in ab for ab in insights.prior_antibiotics_90d)
    assert any("TIỀN SỬ KHÁNG SINH" in w for w in insights.continuity_warnings)

    # 3. Kế thừa Creatinine nền 95.0 µmol/L (giúp chẩn đoán chính xác Creatinine tăng 160 vs 95 = AKI Stage 1)
    assert insights.inherited_baseline_creatinine == 95.0


def test_knowledge_base_size_constraint():
    """Bất biến hệ thống: Thư mục tri thức knowledge/ phải nhỏ hơn 2.0 MB."""
    k_dir = Path("knowledge")
    assert k_dir.is_dir()

    total_bytes = sum(f.stat().st_size for f in k_dir.rglob("*") if f.is_file())
    total_mb = total_bytes / (1024 * 1024)

    # Đảm bảo < 2.0 MB
    assert total_mb < 2.0, f"Dung lượng knowledge/ vượt ngưỡng: {total_mb:.2f} MB >= 2.0 MB"


def test_feedback_store_persists_to_sqlite(tmp_path: Path):
    """Kiểm chứng ClinicalFeedbackStore ghi thực vào ai_feedback_metrics trên ThinAIStore."""
    import sqlite3

    db_file = tmp_path / "thin_ai_state.db"
    store = ClinicalFeedbackStore(db_path=db_file)
    store.record_feedback(
        encounter_id="ENC-PERSIST-01",
        gate_id="GATE_4",
        actor_id="DR-01",
        actor_role="doctor",
        action=ClinicianAction.ACCEPTED,
    )
    conn = sqlite3.connect(str(db_file))
    rows = conn.execute("SELECT metric_name, metric_value, sample_size FROM ai_feedback_metrics").fetchall()
    conn.close()
    assert len(rows) == 1
    assert rows[0][0] == "acceptance_rate_GATE_4"
    assert rows[0][1] == 1.0


def test_verifier_helper_methods_and_kg_alters_lab():
    """Kiểm chứng 2 helper bị thiếu của PostLLMVerifier và cạnh Drug -[ALTERS_LAB]-> LabTest mới."""
    import networkx as nx
    from core.infrastructure.kg.builder import build_knowledge_graph
    from core.infrastructure.llm.verifier import post_llm_verifier

    scrubbed = post_llm_verifier._scrub_foreign_tokens("Bệnh nhân ổn định 测试 100 mcg")
    assert "测" not in scrubbed
    normalized = post_llm_verifier._normalize_mass_units("Liều 50 µg và 25 ug")
    assert "50 mcg" in normalized and "25 mcg" in normalized

    g = build_knowledge_graph()
    alters = [(u, v, d) for u, v, d in g.edges(data=True) if d.get("relation") == "ALTERS_LAB"]
    assert len(alters) >= 15
    assert any(u == "biotin" and v == "49563-0" and d.get("is_artifact") is True for u, v, d in alters)
    # Sau khi nối SyndromeArchetype, NANDA CSVs, OrganSystem & WHO taxonomy, số cụm rời giảm sâu (từ 55 xuống <= 26)
    assert nx.number_weakly_connected_components(g) <= 26


def test_verifier_v5_v6_claim_plan_evidence_bundle_and_rd_tools():
    """Kiểm chứng Verifier V5-V6, ClaimPlanBuilder <-> EvidenceBundle và 3 R&D Investigation Tools (9-11)."""
    from core.agents.claim_plan import claim_plan_builder
    from core.domain.evidence import EvidenceBundle, FactItem, HypothesisFalsification, RejectedOption
    from core.infrastructure.llm.tools import (
        ALL_CLINICAL_TOOLS_REGISTRY,
        check_drug_lab_interferences,
        compute_multivariate_slopes,
        simulate_what_if,
    )
    from core.infrastructure.llm.verifier import post_llm_verifier

    # 1. Verifier V5 (Drug allow-list) & V6 (Tri-state certainty guard)
    rep_v5 = post_llm_verifier.verify(
        llm_text="Đề xuất dùng vancomycin [FACT-1].",
        fact_catalog={"FACT-1": "Đề xuất dùng [FACT-1]."},
        allowed_drugs=["ceftriaxone"],
    )
    assert not rep_v5.passed and "vancomycin" in rep_v5.v5_disallowed_drugs

    rep_v6 = post_llm_verifier.verify(
        llm_text="Chắc chắn bệnh nhân nhồi máu cơ tim dựa trên troponin [FACT-1].",
        fact_catalog={"FACT-1": "troponin đang pending [FACT-1]."},
        uncertain_markers=["troponin"],
    )
    assert not rep_v6.passed and len(rep_v6.v6_tri_state_violations) == 1

    # 2. ClaimPlanBuilder <-> EvidenceBundle Pydantic
    bundle = EvidenceBundle(
        facts=[FactItem(fact_id="FACT-DX-01", claim="Viêm phổi CAP J18.9")],
        rejected_options=[RejectedOption(candidate_name="levofloxacin", reason="QTc 510ms")],
        falsifications=[
            HypothesisFalsification(
                candidate_icd="J18.9",
                candidate_name="Viêm phổi",
                unexplained_findings=["D-dimer tăng 3200 ng/mL"],
            )
        ],
    )
    plan = claim_plan_builder.build_from_evidence_bundle(bundle, encounter_id="ENC-RD-01")
    assert "FACT-DX-01" in plan.fact_catalog
    assert "FACT-REJ-01" in plan.critical_safety_facts
    assert "FACT-ORPHAN-J18.9-1" in plan.fact_catalog

    # 3. Tools 9-11 trong ALL_CLINICAL_TOOLS_REGISTRY
    assert len(ALL_CLINICAL_TOOLS_REGISTRY) == 11
    dl = check_drug_lab_interferences(["biotin", "warfarin"], ["49563-0", "6301-6"])
    assert dl["coverage_report"]["artifacts_found"] == 1
    enc = Encounter(encounter_id="ENC-RD-01", patient_id="PAT-01", patient_name="Ẩn danh", age=60, gender="male")
    slopes = compute_multivariate_slopes(enc)
    assert "lgbm_aki_sepsis_v1" in slopes["data"]["active_ml_models"]
    wif = simulate_what_if("metformin", ["furosemide"], hypothetical_egfr=25.0)
    assert wif["tool"] == "simulate_what_if" and wif["data"]["safe"] is False
