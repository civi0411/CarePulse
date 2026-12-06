"""
ClaimPlan Builder & Unified Single LLM Gateway Verifier (CarePulse v4.1 Canonical).
Hiện thực cơ chế Grounding LLM thông qua ClaimPlan:
1. EvidenceBundle -> ClaimPlan (trích xuất FactCatalog, critical_safety_facts, disallowed PHI).
2. Template placeholders {{FACT-xxx}} được thế trực tiếp bằng giá trị tiền định đã kiểm chứng.
3. Chặn đứng Hallucination & rò rỉ PHI bằng MultiStagePostLLMVerifier (V0 - V7) Fail-Closed.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Callable, Dict, List, Optional, Union
from pydantic import BaseModel, Field

from core.domain.evidence import EvidenceBundle
from core.infrastructure.llm.verifier import MultiStagePostLLMVerifier, VerificationReport, post_llm_verifier

logger = logging.getLogger("ClaimPlan")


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
    allowed_drugs: Optional[List[str]] = None
    uncertain_markers: List[str] = Field(default_factory=list)


class ClaimPlanBuilder:
    """Xây dựng và đối chiếu ClaimPlan từ EvidenceBundle."""

    def __init__(self, verifier: Optional[MultiStagePostLLMVerifier] = None):
        self.verifier = verifier or post_llm_verifier

    def build_from_evidence_bundle(
        self,
        bundle: Union[EvidenceBundle, Dict[str, Any]],
        encounter_id: str = "",
        patient_name: str = "",
    ) -> ClaimPlan:
        """Trích xuất dữ kiện từ EvidenceBundle (hỗ trợ cả Pydantic EvidenceBundle lẫn dict legacy)."""
        bundle_dict: Dict[str, Any] = bundle.model_dump() if isinstance(bundle, EvidenceBundle) else dict(bundle or {})
        items: List[ClaimItem] = []
        fact_catalog: Dict[str, str] = {}
        critical_safety_facts: Dict[str, List[str]] = {}
        disallowed_names: List[str] = []

        if patient_name and len(patient_name.strip()) >= 3:
            disallowed_names.append(patient_name.strip())

        raw_catalog = bundle_dict.get("factCatalog") or bundle_dict.get("fact_catalog") or {}
        if isinstance(raw_catalog, dict):
            for fid, text in raw_catalog.items():
                fact_catalog[str(fid)] = str(text)

        # Hỗ trợ cấu trúc chuẩn EvidenceBundle.facts (List[FactItem])
        for fact in bundle_dict.get("facts") or []:
            fid = str(fact.get("fact_id") or "")
            claim = str(fact.get("claim") or "")
            if fid and claim:
                fact_catalog[fid] = claim
                items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=claim))

        # Hỗ trợ EvidenceBundle.excluded (cạnh chống chỉ định/loại trừ từ KG hoặc SafetyGrid)
        for idx, ex in enumerate(bundle_dict.get("excluded") or [], 1):
            fid = str(ex.get("fact_id") or f"FACT-EXCL-{idx:02d}")
            claim = str(ex.get("claim") or "")
            if fid and claim:
                fact_catalog[fid] = claim
                critical_safety_facts[fid] = ["chống chỉ định", "loại trừ"]
                items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=claim, is_safety_critical=True))

        # Hỗ trợ EvidenceBundle.rejected_options (phủ định tất định)
        for idx, rej in enumerate(bundle_dict.get("rejected_options") or [], 1):
            fid = f"FACT-REJ-{idx:02d}"
            desc = f"Loại trừ {rej.get('candidate_name', '')}: {rej.get('reason', '')}"
            fact_catalog[fid] = desc
            critical_safety_facts[fid] = ["loại trừ", str(rej.get("candidate_name", "")).lower()]
            items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=desc, is_safety_critical=True))

        # Hỗ trợ EvidenceBundle.falsifications (Pro/Con + unexplained_findings cho Orphan Hunter)
        for idx, fals in enumerate(bundle_dict.get("falsifications") or [], 1):
            icd = fals.get("candidate_icd", f"DX{idx}")
            for u_idx, uf in enumerate(fals.get("unexplained_findings") or [], 1):
                fid = f"FACT-ORPHAN-{icd}-{u_idx}"
                fact_catalog[fid] = f"Bất thường chưa giải thích ({icd}): {uf}"

        # Trích xuất các dữ kiện sinh hiệu & cận lâm sàng
        vitals = bundle_dict.get("vitals") or {}
        if isinstance(vitals, dict):
            for k, v in vitals.items():
                fid = f"FACT-VITAL-{str(k).upper()}"
                content = f"Sinh hiệu {k}: {v}"
                fact_catalog[fid] = content
                items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=content))

        labs = bundle_dict.get("labs") or {}
        if isinstance(labs, dict):
            for k, v in labs.items():
                fid = f"FACT-LAB-{str(k).upper()}"
                content = f"Cận lâm sàng {k}: {v}"
                fact_catalog[fid] = content
                items.append(ClaimItem(placeholder=fid, fact_id=fid, canonical_value=content))

        # Trích xuất các cảnh báo an toàn từ Falsification hoặc Findings legacy
        falsification = bundle_dict.get("falsification") or {}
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
            encounter_id=str(encounter_id or bundle_dict.get("encounterId", "")),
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
        """Lắp ráp văn bản và chuyển qua 8 tầng kiểm định MultiStagePostLLMVerifier (V0 - V7)."""
        from core.domain.ports import resolve_port
        if not resolve_port("kill_switch").is_enabled("enable_llm_lane2"):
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
            allowed_drugs=claim_plan.allowed_drugs,
            uncertain_markers=claim_plan.uncertain_markers or None,
        )

    @staticmethod
    def build_synthesis_prompt(plan: ClaimPlan, query: str = "") -> tuple[str, str]:
        """Tạo cặp (system_prompt, user_prompt) ép LLM nối đúng [FACT-xxx] không bịa số/thuốc."""
        facts_block = "\n".join(f"[{fid}] {val}" for fid, val in sorted(plan.fact_catalog.items()))
        system_prompt = (
            "Bạn là trợ lý tổng hợp chứng cứ lâm sàng CarePulse. "
            "CHỈ được phép kết nối các sự kiện nằm trong FactCatalog dưới đây bằng trích dẫn [FACT-ID] chính xác. "
            "TUYỆT ĐỐI KHÔNG tự thêm tên thuốc, liều lượng, hoặc số xét nghiệm ngoài FactCatalog."
        )
        user_prompt = f"TRUY VẤN: {query or 'Tổng hợp chứng cứ lâm sàng'}\n\nFACT CATALOG (ZERO-PHI):\n{facts_block}"
        return system_prompt, user_prompt

    def synthesize_and_verify(
        self,
        plan: ClaimPlan,
        fallback_fn: Callable[[], str],
        *,
        query: str = "",
        llm_draft: str = "",
    ) -> VerificationReport:
        """Gọi LLMGateway thật khi Làn 2 bật & có API key, sau đó qua Verifier V0–V8 (offline fallback <1ms)."""
        if llm_draft:
            return self.assemble_and_verify(llm_draft=llm_draft, claim_plan=plan, fallback_fn=fallback_fn)

        from core.infrastructure.governance.kill_switch import kill_switch
        from core.infrastructure.llm.gateway import llm_gateway

        if kill_switch.is_enabled("enable_llm_lane2") and llm_gateway.is_available() and plan.fact_catalog:
            try:
                sys_p, usr_p = self.build_synthesis_prompt(plan, query=query)
                generated = llm_gateway.generate(prompt=usr_p, system_prompt=sys_p)
                if (
                    generated
                    and generated.strip()
                    and not generated.strip().startswith("[Safe Mode Fallback]")
                ):
                    return self.assemble_and_verify(
                        llm_draft=generated,
                        claim_plan=plan,
                        fallback_fn=fallback_fn,
                    )
            except Exception as exc:
                logger.warning("ClaimPlan Làn 2 synthesize fallback do lỗi gateway: %s", exc)

        return VerificationReport(
            passed=True,
            used_fallback=True,
            final_text=fallback_fn(),
            thinking_trace="[LANE1_DETERMINISTIC_SYNTHESIS] Sử dụng tổng hợp tiền định Làn 1 (offline/Safe Mode).",
        )


claim_plan_builder = ClaimPlanBuilder()
