"""
ClaimPlan Builder & Unified Single LLM Gateway Verifier (CarePulse v4.1 Canonical).
Hiện thực cơ chế Grounding LLM thông qua ClaimPlan:
1. EvidenceBundle -> ClaimPlan (trích xuất FactCatalog, critical_safety_facts, disallowed PHI).
2. Template placeholders {{FACT-xxx}} được thế trực tiếp bằng giá trị tiền định đã kiểm chứng.
3. Chặn đứng Hallucination & rò rỉ PHI bằng MultiStagePostLLMVerifier (V0 - V4) Fail-Closed.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from core.infrastructure.llm.verifier import MultiStagePostLLMVerifier, VerificationReport, post_llm_verifier


_PLACEHOLDER_RE = re.compile(r"\{\{([A-Z0-9\-_]+)(?::([^}]+))?\}\}")


class ClaimItem(BaseModel):
    """Một đơn vị dữ kiện lâm sàng cấu thành Claim trong kế hoạch."""
    placeholder: str = Field(description="Mã đại diện trong prompt hoặc template (vd: FACT-EGFR, FACT-K)")
    fact_id: str = Field(description="Mã dữ kiện định danh trong FactCatalog (vd: FACT-EGFR)")
    canonical_value: str = Field(description="Giá trị xác thực tiền định (vd: 42 ml/phút)")
    required_in_output: bool = Field(default=False, description="Bắt buộc phải xuất hiện trong câu trả lời")
    is_safety_critical: bool = Field(default=False, description="Là chốt chặn an toàn (chống chỉ định / cảnh báo đỏ)")
    keywords: List[str] = Field(default_factory=list, description="Từ khóa bắt buộc đi kèm khi trích dẫn")


class ClaimPlan(BaseModel):
    """Kế hoạch dữ kiện lâm sàng đã kiểm chứng phục vụ sinh lời và hậu kiểm LLM."""
    encounter_id: str = ""
    patient_name: str = ""
    items: List[ClaimItem] = Field(default_factory=list)
    fact_catalog: Dict[str, str] = Field(default_factory=dict)
    critical_safety_facts: Dict[str, List[str]] = Field(default_factory=dict)
    disallowed_phi_names: List[str] = Field(default_factory=list)


class ClaimPlanBuilder:
    """Xây dựng và đối chiếu ClaimPlan từ EvidenceBundle."""

    def __init__(self, verifier: Optional[MultiStagePostLLMVerifier] = None):
        self.verifier = verifier or post_llm_verifier

    def build_from_evidence_bundle(
        self,
        bundle: Dict[str, Any],
        encounter_id: str = "",
        patient_name: str = "",
    ) -> ClaimPlan:
        """Trích xuất dữ kiện từ EvidenceBundle (CoverageBar 3 đèn, Fact Catalog, Falsification)."""
        items: List[ClaimItem] = []
        fact_catalog: Dict[str, str] = {}
        critical_safety_facts: Dict[str, List[str]] = {}
        disallowed_names: List[str] = []

        if patient_name and len(patient_name.strip()) >= 3:
            disallowed_names.append(patient_name.strip())

        raw_catalog = bundle.get("factCatalog") or bundle.get("fact_catalog") or {}
        if isinstance(raw_catalog, dict):
            for fid, text in raw_catalog.items():
                fact_catalog[str(fid)] = str(text)

        # Trích xuất các dữ kiện sinh hiệu & cận lâm sàng
        vitals = bundle.get("vitals") or {}
        if isinstance(vitals, dict):
            for k, v in vitals.items():
                fid = f"FACT-VITAL-{str(k).upper()}"
                content = f"Sinh hiệu {k}: {v}"
                fact_catalog[fid] = content
                items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=content))

        labs = bundle.get("labs") or {}
        if isinstance(labs, dict):
            for k, v in labs.items():
                fid = f"FACT-LAB-{str(k).upper()}"
                content = f"Cận lâm sàng {k}: {v}"
                fact_catalog[fid] = content
                items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=content))

        # Trích xuất các cảnh báo an toàn từ Falsification hoặc Findings
        falsification = bundle.get("falsification") or {}
        if isinstance(falsification, dict):
            for item in falsification.get("items", []):
                fid = f"FACT-SAFE-{item.get('kind', 'ALERT')[:10].upper()}"
                desc = str(item.get("description") or item.get("label") or "")
                if desc:
                    fact_catalog[fid] = desc
                    if item.get("status") == "blocked" or item.get("level") == "blocked":
                        critical_safety_facts[fid] = ["chống chỉ định", "chặn"]
                        items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=desc, is_safety_critical=True))

        return ClaimPlan(
            encounter_id=str(encounter_id or bundle.get("encounterId", "")),
            patient_name=patient_name,
            items=items,
            fact_catalog=fact_catalog,
            critical_safety_facts=critical_safety_facts,
            disallowed_phi_names=disallowed_names,
        )

    def assemble(self, template_draft: str, claim_plan: ClaimPlan) -> str:
        """Thay thế các thẻ {{FACT-xxx}} trong văn bản bằng giá trị tiền định kèm mã trích dẫn."""
        if not template_draft:
            return ""

        mapping = {it.placeholder: it for it in claim_plan.items}

        def _sub(match: re.Match) -> str:
            ph = match.group(1)
            default = match.group(2)
            if ph in mapping:
                it = mapping[ph]
                return f"[{it.fact_id}] {it.canonical_value}"
            elif ph in claim_plan.fact_catalog:
                return f"[{ph}] {claim_plan.fact_catalog[ph]}"
            return default if default is not None else match.group(0)

        return _PLACEHOLDER_RE.sub(_sub, template_draft)

    def assemble_and_verify(
        self,
        llm_draft: str,
        claim_plan: ClaimPlan,
        fallback_fn: Optional[Callable[[], str]] = None,
    ) -> VerificationReport:
        """Lắp ráp văn bản và chuyển qua 5 tầng kiểm định MultiStagePostLLMVerifier (V0 - V4)."""
        from core.infrastructure.governance.kill_switch import kill_switch
        if not kill_switch.is_enabled("enable_llm_lane2"):
            # Làn 2 bị ngắt: trực tiếp sử dụng deterministic fallback Làn 1
            text = fallback_fn() if fallback_fn else self.assemble(llm_draft, claim_plan)
            return VerificationReport(
                passed=True,
                used_fallback=True,
                final_text=text,
                thinking_trace="[LANE1_KILL_SWITCH_BYPASS] Làn 2 (LLM) bị vô hiệu hóa bởi Kill Switch an toàn. Sử dụng kết quả tiền định Làn 1.",
            )

        assembled_text = self.assemble(llm_draft, claim_plan)
        return self.verifier.verify_or_fallback(
            llm_text=assembled_text,
            fact_catalog=claim_plan.fact_catalog,
            critical_safety_facts=claim_plan.critical_safety_facts,
            disallowed_phi_names=claim_plan.disallowed_phi_names,
            deterministic_fallback_fn=fallback_fn,
        )


claim_plan_builder = ClaimPlanBuilder()
