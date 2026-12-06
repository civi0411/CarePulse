"""
Multi-Stage Post-LLM Verifier (v4.1 — Adapter 5: Anti-Hallucination & Fail-Closed Gate).
8 tầng kiểm định tiền định (V0–V7) sau khi LLM sinh câu trả lời:
  - V0: PHI / Foreign Token Audit
  - V1: Fact-ID Audit (mọi [FACT-xxx] trích dẫn phải tồn tại trong FactCatalog)
  - V2: Number & Drug Name 1:1 Match
  - V3: Claim-to-Source Entailment Check (phát hiện "rửa trích dẫn")
  - V4: Safety Omission Check (100% cảnh báo BLOCK/CRITICAL phải được nhắc đến)
  - V5: Drug Allow-List Check
  - V6: Tri-State Integrity Check
  - V7: Atomic Claim Context-Bind Check
Nếu không vượt qua sau 1 lần thử -> Fallback Tiền định 100% bằng code template.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


_FACT_ID_RE = re.compile(r"\[(FACT-[A-Z0-9\-]+)\]")
# Bắt số kèm đơn vị lâm sàng phổ biến (mg, g, ml, l, mmol/L, mg/L, G/L, mmHg, %, °C, lần/phút, ml/phút, viên, lần/ngày)
_CLINICAL_NUM_RE = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*(mg/l|mmol/l|g/l|ml/phút|ml/min|mg|mcg|g|ml|l|mmhg|%|°c|viên|lần/ngày)\b",
    re.IGNORECASE,
)
_TOKEN_RE = re.compile(r"[a-zA-ZÀ-ỹ0-9]{3,}")
_PHONE_RE = re.compile(r"\b0\d{9,10}\b")
_CCCD_RE = re.compile(r"\b\d{12}\b")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_BHYT_RE = re.compile(r"\b[A-Z]{2}\d{13}\b")
_THINKING_RE = re.compile(r"<thinking>(.*?)</thinking>", re.DOTALL | re.IGNORECASE)
# Thuật ngữ xác định cực tính phủ định & cấm đoán lâm sàng (không gồm từ trung tính như 'cảnh báo'/'bình thường')
_NEGATION_POLARITY_TERMS = {
    "không", "chưa", "không có", "âm tính", "tránh", "ngừng",
    "chống chỉ định", "chống chỉ định tuyệt đối", "chặn", "chặn cứng", "cấm",
    "loại trừ", "dừng",
}
# Chữ ngoài Latin mà model đôi khi chèn giữa câu (Kirin, Do Thái, Ả Rập, Devanagari, Thái, Hàn, Nhật, Hán).
# Không chặn chữ Hy Lạp: thuật ngữ dược có α, β, µ.
_FOREIGN = re.compile(
    r"[Ѐ-ӿ֐-ۿݐ-ݿऀ-ॿ฀-๿ᄀ-ᇿ"
    r"぀-ヿ㄰-㆏㐀-䶿一-鿿가-힯豈-﫿]"
)


def _to_canonical_dimension(num_val: float, unit: str) -> tuple[str, float]:
    """Quy đổi đại lượng kèm đơn vị sang chiều không gian chuẩn (mass_mg, vol_ml, v.v.)."""
    u = unit.lower()
    if u == "g":
        return ("mass_mg", num_val * 1000.0)
    elif u == "mg":
        return ("mass_mg", num_val)
    elif u in ("mcg", "µg", "ug"):
        return ("mass_mg", num_val / 1000.0)
    elif u == "l":
        return ("vol_ml", num_val * 1000.0)
    elif u == "ml":
        return ("vol_ml", num_val)
    else:
        return (u, num_val)


class OpenWorldHypothesis(BaseModel):
    """Giả thuyết lâm sàng mở từ Làn 2 (CHỈ gợi ý CLS kiểm chứng, CẤM kê thuốc/liều)."""

    hypothesis: str
    epistemic_status: Literal["UNVERIFIED_HYPOTHESIS"] = "UNVERIFIED_HYPOTHESIS"
    rationale: str = ""
    recommended_confirming_workup: List[str] = Field(default_factory=list)


class TypedLLMReasoningOutput(BaseModel):
    """Đầu ra Neuro-Symbolic có cấu trúc tách cứng Grounded Synthesis vs Open-World Hypothesis."""

    grounded_synthesis: str
    open_world_hypotheses: List[OpenWorldHypothesis] = Field(default_factory=list)


_V8_PRESCRIBING_RE = re.compile(
    r"(?:\b(?:kê đơn|chỉ định thuốc|bắt đầu uống|tiêm truyền|truyền tĩnh mạch|tăng liều|giảm liều|ngưng thuốc|prescribe|start medication)\b|\d+\s*(?:mg|mcg|g|ui)\s*/\s*(?:ngày|giờ|kg|day|h))",
    re.IGNORECASE,
)


class VerificationReport(BaseModel):
    passed: bool
    v0_phi_violations: List[str] = Field(default_factory=list)
    v1_unknown_fact_ids: List[str] = Field(default_factory=list)
    v2_ungrounded_numbers: List[str] = Field(default_factory=list)
    v3_citation_laundering: List[str] = Field(default_factory=list)
    v4_omitted_safety_facts: List[str] = Field(default_factory=list)
    v5_disallowed_drugs: List[str] = Field(default_factory=list)
    v6_tri_state_violations: List[str] = Field(default_factory=list)
    v7_context_bind_violations: List[str] = Field(default_factory=list)
    v8_epistemic_violations: List[str] = Field(default_factory=list)
    used_fallback: bool = False
    final_text: str = ""
    thinking_trace: str = ""


class MultiStagePostLLMVerifier:
    """Kiểm định 8 tầng (V0-V7) chống rò rỉ PHI, bịa đặt, rửa trích dẫn, bỏ sót an toàn, thuốc ngoài allow-list, sai trạng thái Tri-state và sai ngữ cảnh."""

    @staticmethod
    def _scrub_foreign_tokens(text: str) -> str:
        """Loại bỏ ký tự ngoài Latin/Tiếng Việt/Hy Lạp mà model đôi khi chèn nhầm."""
        return _FOREIGN.sub("", text)

    @staticmethod
    def _normalize_mass_units(text: str) -> str:
        """Chuẩn hóa ký hiệu vi lượng lâm sàng (µg/ug -> mcg) để khớp FactCatalog."""
        return re.sub(r"(?:µg|\bug)\b", "mcg", text, flags=re.IGNORECASE)

    def verify(
        self,
        llm_text: str,
        fact_catalog: Dict[str, str],
        critical_safety_facts: Optional[Dict[str, List[str]]] = None,
        disallowed_phi_names: Optional[List[str]] = None,
        allowed_drugs: Optional[List[str]] = None,
        uncertain_markers: Optional[List[str]] = None,
    ) -> VerificationReport:
        """
        Args:
            llm_text: Văn bản đầu ra do LLM sinh (có thể chứa thẻ <thinking>).
            fact_catalog: Mapping {fact_id: source_text}.
            critical_safety_facts: Mapping {fact_id: [required_keywords]} bắt buộc phải xuất hiện.
            disallowed_phi_names: Danh sách tên/định danh thật cấm xuất hiện trong output.
            allowed_drugs: (V5) Danh sách hoạt chất hợp lệ; nếu truyền, cảnh báo thuốc đề xuất ngoài danh sách.
            uncertain_markers: (V6) Tên XN/dữ kiện đang pending/retracted/artifact; cấm khẳng định chắc chắn kèm dữ kiện đó.
        """
        v0_phi: List[str] = []
        v1_unknown: List[str] = []
        v2_ungrounded: List[str] = []
        v3_laundering: List[str] = []
        v4_omitted: List[str] = []
        v5_drugs: List[str] = []
        v6_tristate: List[str] = []

        # Tách vết tư duy (Thinking trace) nếu mô hình sinh định dạng <thinking>
        thinking_matches = _THINKING_RE.findall(llm_text)
        thinking_trace = "\n".join(m.strip() for m in thinking_matches) if thinking_matches else ""
        clean_text = _THINKING_RE.sub("", llm_text).strip()

        # Toàn bộ văn bản (cả thinking và clean_text) phải bảo đảm 0% rò rỉ PHI
        full_eval_text = f"{thinking_trace}\n{clean_text}".strip()

        # V0: Zero-PHI, Structure & Foreign Script Check
        for m in _PHONE_RE.finditer(full_eval_text):
            v0_phi.append(f"Phone number leak: {m.group(0)}")
        for m in _CCCD_RE.finditer(full_eval_text):
            v0_phi.append(f"CCCD / National ID leak: {m.group(0)}")
        for m in _EMAIL_RE.finditer(full_eval_text):
            v0_phi.append(f"Email leak: {m.group(0)}")
        for m in _BHYT_RE.finditer(full_eval_text):
            v0_phi.append(f"BHYT Card leak: {m.group(0)}")
        for name in disallowed_phi_names or []:
            if len(name) >= 3 and name.lower() in full_eval_text.lower():
                v0_phi.append(f"Patient name leak: {name}")
        foreign_match = _FOREIGN.search(clean_text)
        if foreign_match:
            v0_phi.append(f"Foreign script character detected: '{foreign_match.group(0)}'")

        catalog_blob = " ".join(fact_catalog.values()).lower()
        cited_ids = _FACT_ID_RE.findall(clean_text)

        # V1: Fact-ID Audit
        for fid in cited_ids:
            if fid not in fact_catalog:
                v1_unknown.append(fid)

        # V2: Number + Unit 1:1 Grounding & Normalization (1 g = 1000 mg = 10^6 mcg, 1 l = 1000 ml, tolerance <= 0.5%)
        catalog_entries: List[tuple[str, float]] = []
        for m in _CLINICAL_NUM_RE.finditer(catalog_blob):
            num_str = m.group(1).replace(",", ".")
            unit_norm = m.group(2).lower()
            try:
                num_val = float(num_str)
                catalog_entries.append(_to_canonical_dimension(num_val, unit_norm))
            except ValueError:
                pass

        for m in _CLINICAL_NUM_RE.finditer(clean_text):
            num_str = m.group(1).replace(",", ".")
            unit_norm = m.group(2).lower()
            try:
                test_val = float(num_str)
                test_dim, test_canonical_val = _to_canonical_dimension(test_val, unit_norm)
                matched = False
                for cat_dim, cat_canonical_val in catalog_entries:
                    if cat_dim == test_dim:
                        denom = max(abs(cat_canonical_val), 1e-6)
                        if abs(test_canonical_val - cat_canonical_val) / denom <= 0.005:  # dung sai <= 0.5%
                            matched = True
                            break
                if not matched:
                    v2_ungrounded.append(f"{m.group(1)} {m.group(2)}")
            except ValueError:
                v2_ungrounded.append(f"{m.group(1)} {m.group(2)}")

        # V3: Citation Laundering & Negation Polarity Mismatch Check
        sentences = [s.strip() for s in re.split(r"(?<=[.!?\n])\s+", clean_text) if s.strip()]
        for sent in sentences:
            sent_fids = _FACT_ID_RE.findall(sent)
            if not sent_fids:
                continue
            sent_clean = _FACT_ID_RE.sub("", sent).lower()
            sent_tokens = {t for t in _TOKEN_RE.findall(sent_clean) if len(t) >= 3}
            if not sent_tokens:
                continue
            sent_has_neg = any(
                re.search(rf"(?<!\w){re.escape(term)}(?!\w)", sent_clean)
                for term in _NEGATION_POLARITY_TERMS
            )
            for fid in sent_fids:
                if fid not in fact_catalog:
                    continue
                src_text = fact_catalog[fid].lower()
                src_tokens = {t for t in _TOKEN_RE.findall(src_text) if len(t) >= 3}
                overlap = sent_tokens & src_tokens
                if len(overlap) == 0:
                    v3_laundering.append(f"Câu '{sent[:80]}...' gắn [{fid}] nhưng không khớp nội dung nguồn.")
                else:
                    src_has_neg = any(
                        re.search(rf"(?<!\w){re.escape(term)}(?!\w)", src_text)
                        for term in _NEGATION_POLARITY_TERMS
                    )
                    if sent_has_neg != src_has_neg:
                        v3_laundering.append(f"Xung đột cực tính phủ định (negation mismatch) giữa câu '{sent[:80]}...' và nguồn [{fid}].")

        # V4: Safety Omission Check (Bắt buộc all keywords nếu thiếu sfid)
        clean_lower = clean_text.lower()
        for sfid, req_keywords in (critical_safety_facts or {}).items():
            has_id = sfid.lower() in clean_lower
            has_kw = all(kw.lower() in clean_lower for kw in req_keywords) if req_keywords else True
            if not (has_id or has_kw):
                v4_omitted.append(sfid)

        # V5: Drug Allow-List Check (nếu caller truyền allowed_drugs)
        if allowed_drugs is not None:
            from core.infrastructure.kg.drug_normalizer import drug_normalizer

            allowed_norm = {drug_normalizer.normalize(d).get("key", d).lower() for d in allowed_drugs}
            for tok in set(_TOKEN_RE.findall(clean_lower)):
                norm = drug_normalizer.normalize(tok)
                if norm.get("is_mapped") and norm.get("key", "").lower() not in allowed_norm:
                    v5_drugs.append(norm.get("key", tok))

        # V6: Tri-State / Abstention Integrity Check (cấm khẳng định chắc chắn trên dữ kiện pending/retracted/artifact)
        if uncertain_markers:
            certainty_terms = ("chắc chắn", "xác định 100%", "khẳng định")
            for sent in sentences:
                s_low = sent.lower()
                if any(m.lower() in s_low for m in uncertain_markers) and any(c in s_low for c in certainty_terms):
                    v6_tristate.append(f"Khẳng định chắc chắn trên dữ kiện chưa chốt/artifact: '{sent[:80]}'")

        # V7: Atomic Claim Context-Bind (ngăn gán chéo chỉ số xét nghiệm giữa hai thực thể khác nhau)
        v7_context_bind: List[str] = []
        _NAMED_ANALYTES = ("kali", "creatinine", "creatinin", "egfr", "crp", "pct", "lactate", "wbc", "inr", "glucose", "troponin")
        for sent in sentences:
            sent_fids = _FACT_ID_RE.findall(sent)
            if not sent_fids or not _CLINICAL_NUM_RE.search(sent):
                continue
            s_low = sent.lower()
            sent_analytes = {a for a in _NAMED_ANALYTES if re.search(rf"(?<!\w){a}(?!\w)", s_low)}
            if not sent_analytes:
                continue
            for fid in sent_fids:
                src_low = fact_catalog.get(fid, "").lower()
                src_analytes = {a for a in _NAMED_ANALYTES if re.search(rf"(?<!\w){a}(?!\w)", src_low)}
                if src_analytes and not (sent_analytes & src_analytes):
                    v7_context_bind.append(
                        f"Gán chéo thực thể giữa câu ({', '.join(sorted(sent_analytes))}) và nguồn [{fid}] ({', '.join(sorted(src_analytes))})."
                    )

        # V8: Epistemic Separation & Anti-Order-Fabrication Gate
        v8_epistemic: List[str] = []
        for marker in ("[OPEN_WORLD_HYPOTHESIS]", "[UNVERIFIED_HYPOTHESIS]"):
            if marker in clean_text:
                open_part = clean_text.split(marker, 1)[1]
                if _V8_PRESCRIBING_RE.search(open_part):
                    v8_epistemic.append("V8: Mục giả thuyết mở chứa y lệnh kê đơn/liều lượng trái phép.")

        passed = not (v0_phi or v1_unknown or v2_ungrounded or v3_laundering or v4_omitted or v5_drugs or v6_tristate or v7_context_bind or v8_epistemic)
        return VerificationReport(
            passed=passed,
            v0_phi_violations=v0_phi,
            v1_unknown_fact_ids=v1_unknown,
            v2_ungrounded_numbers=v2_ungrounded,
            v3_citation_laundering=v3_laundering,
            v4_omitted_safety_facts=v4_omitted,
            v5_disallowed_drugs=sorted(set(v5_drugs)),
            v6_tri_state_violations=v6_tristate,
            v7_context_bind_violations=v7_context_bind,
            v8_epistemic_violations=v8_epistemic,
            used_fallback=False,
            final_text=clean_text if passed else "",
            thinking_trace=thinking_trace,
        )

    def verify_typed_output(
        self,
        output: TypedLLMReasoningOutput,
        fact_catalog: Dict[str, str],
        *,
        critical_safety_facts: Optional[Dict[str, List[str]]] = None,
        disallowed_phi_names: Optional[List[str]] = None,
        allowed_drugs: Optional[List[str]] = None,
    ) -> VerificationReport:
        """Kiểm định TypedLLMReasoningOutput (V0–V8): tách cứng Grounded Synthesis vs Open-World Hypothesis."""
        report = self.verify(
            llm_text=output.grounded_synthesis,
            fact_catalog=fact_catalog,
            critical_safety_facts=critical_safety_facts,
            disallowed_phi_names=disallowed_phi_names,
            allowed_drugs=allowed_drugs,
        )
        v8_errs = list(report.v8_epistemic_violations)
        for hyp in output.open_world_hypotheses:
            if hyp.epistemic_status != "UNVERIFIED_HYPOTHESIS":
                v8_errs.append(f"V8: Trạng thái tri thức '{hyp.epistemic_status}' không hợp lệ cho giả thuyết mở.")
            blob = f"{hyp.hypothesis} {hyp.rationale} {' '.join(hyp.recommended_confirming_workup)}"
            if _V8_PRESCRIBING_RE.search(blob):
                v8_errs.append(f"V8: Giả thuyết mở '{hyp.hypothesis[:60]}' chứa gợi ý kê đơn/liều bị cấm.")

        if v8_errs:
            return report.model_copy(update={"passed": False, "v8_epistemic_violations": v8_errs, "final_text": ""})
        return report

    def verify_or_fallback(
        self,
        llm_text: str,
        fact_catalog: Dict[str, str],
        critical_safety_facts: Optional[Dict[str, List[str]]] = None,
        disallowed_phi_names: Optional[List[str]] = None,
        deterministic_fallback_fn: Optional[Callable[[], str]] = None,
        allowed_drugs: Optional[List[str]] = None,
        uncertain_markers: Optional[List[str]] = None,
    ) -> VerificationReport:
        """Kiểm định và tự động chuyển sang bản mẫu tiền định 100% code nếu LLM vi phạm."""
        report = self.verify(
            llm_text=llm_text,
            fact_catalog=fact_catalog,
            critical_safety_facts=critical_safety_facts,
            disallowed_phi_names=disallowed_phi_names,
            allowed_drugs=allowed_drugs,
            uncertain_markers=uncertain_markers,
        )
        if report.passed:
            return report

        if deterministic_fallback_fn is not None:
            fallback_text = deterministic_fallback_fn()
        else:
            lines = ["[FALLBACK TIỀN ĐỊNH — BẢN GHI ĐƯỢC TỔNG HỢP TRỰC TIẾP TỪ DỮ KIỆN ĐÃ KIỂM CHỨNG]"]
            for fid, content in fact_catalog.items():
                lines.append(f"- [{fid}] {content}")
            fallback_text = "\n".join(lines)

        report.used_fallback = True
        report.final_text = fallback_text
        return report


post_llm_verifier = MultiStagePostLLMVerifier()

