"""Kiểm thử Phase 5: Unified LLMGateway, EphemeralProjection, ClaimPlan synthesize & Verifier V8."""
from core.agents.claim_plan import claim_plan_builder
from core.domain.encounter import Diagnosis, Encounter
from core.infrastructure.llm.gateway import MockLLMGateway
from core.infrastructure.llm.verifier import (
    OpenWorldHypothesis,
    TypedLLMReasoningOutput,
    post_llm_verifier,
)


def test_verifier_v8_blocks_order_fabrication_in_open_world_hypotheses() -> None:
    fact_catalog = {"FACT-01": "Bệnh nhân đau ngực trái, Troponin bình thường lúc T0."}

    safe_out = TypedLLMReasoningOutput(
        grounded_synthesis="Bệnh nhân đau ngực trái, Troponin bình thường lúc T0 [FACT-01].",
        open_world_hypotheses=[
            OpenWorldHypothesis(
                hypothesis="Cân nhắc theo dõi thuyên tắc phổi hoặc bóc tách động mạch chủ",
                rationale="Đau ngực cấp nhưng Troponin T0 chưa tăng",
                recommended_confirming_workup=["Làm D-dimer định lượng và ECG lặp lại sau 1 giờ"],
            )
        ],
    )
    rep_ok = post_llm_verifier.verify_typed_output(safe_out, fact_catalog)
    assert rep_ok.passed is True
    assert rep_ok.v8_epistemic_violations == []

    unsafe_out = TypedLLMReasoningOutput(
        grounded_synthesis="Bệnh nhân đau ngực trái, Troponin bình thường lúc T0 [FACT-01].",
        open_world_hypotheses=[
            OpenWorldHypothesis(
                hypothesis="Thuyên tắc phổi",
                rationale="Đề xuất kê đơn Enoxaparin 60mg/ngày ngay trước khi chụp CTPA",
                recommended_confirming_workup=["Tiêm truyền heparin"],
            )
        ],
    )
    rep_bad = post_llm_verifier.verify_typed_output(unsafe_out, fact_catalog)
    assert rep_bad.passed is False
    assert len(rep_bad.v8_epistemic_violations) >= 1


def test_claim_plan_synthesize_and_verify_with_mock_gateway(monkeypatch) -> None:
    import core.infrastructure.llm.gateway as gw_mod

    mock_gw = MockLLMGateway(canned_response="Kali máu tăng [FACT-01].")
    monkeypatch.setattr(gw_mod, "llm_gateway", mock_gw)

    plan = claim_plan_builder.build_from_evidence_bundle(
        bundle={"fact_catalog": {"FACT-01": "Kali máu tăng cao 6.2 mmol/L."}},
        encounter_id="ENC-V8",
    )
    res = claim_plan_builder.synthesize_and_verify(
        plan=plan,
        fallback_fn=lambda: "[FACT-01] Fallback",
        query="Giải thích điện giải",
    )
    assert res.passed is True
    assert "[FACT-01]" in res.final_text


def test_ephemeral_projection_gateway_integration() -> None:
    enc = Encounter(
        encounter_id="ENC-PHI-01",
        patient_id="PAT-999",
        patient_name="Nguyễn Văn Bí Mật",
        age=68,
        gender="male",
        primary_diagnosis=Diagnosis(icd10="J18.9", title="Viêm phổi cộng đồng"),
        lab_results={"creatinine": 140.0},
    )
    captured = {}

    class _SpyGateway(MockLLMGateway):
        def generate_grounded(self, system_prompt: str, trusted_sources: str, user_context: str, max_tokens: int = 16000):
            captured["sources"] = trusted_sources
            captured["user"] = user_context
            return "OK"

    _SpyGateway().generate_with_ephemeral_projection(enc, "Tóm tắt cho Nguyễn Văn Bí Mật")
    assert "Nguyễn Văn Bí Mật" not in captured["sources"]
    assert "creatinine" in captured["sources"]

