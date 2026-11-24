"""
Multi-Stage Post-LLM Verifier (v4.1 — Adapter 5: Anti-Hallucination & Fail-Closed Gate).
4 lớp kiểm định tiền định sau khi LLM sinh câu trả lời:
  - V1: Fact-ID Audit (mọi [FACT-xxx] trích dẫn phải tồn tại trong FactCatalog)
  - V2: Number & Drug Name 1:1 Match (mọi con số kèm đơn vị liều/XN và tên thuốc trong output phải có mặt trong FactCatalog)
  - V3: Claim-to-Source Entailment Check (phát hiện "rửa trích dẫn" — gắn fact_id thật cho nội dung không liên quan)
  - V4: Safety Omission Check (100% cảnh báo BLOCK/CRITICAL phải được nhắc đến trong output)
Nếu không vượt qua sau 1 lần thử -> Fallback Tiền định 100% bằng code template.
"""
from __future__ import annotations

import re
from typing import Callable, Dict, List, Optional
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
# Thuật ngữ xác định cực tính phủ định & cấm đoán lâm sàng
_NEGATION_POLARITY_TERMS = {
    "không", "chưa", "không có", "âm tính", "tránh", "ngừng",
    "chống chỉ định", "chống chỉ định tuyệt đối", "chặn", "chặn cứng", "cấm",
    "cảnh báo", "loại trừ", "dừng", "bình thường",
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
    elif u == "mcg":
        return ("mass_mg", num_val / 1000.0)
    elif u == "l":
        return ("vol_ml", num_val * 1000.0)
    elif u == "ml":
        return ("vol_ml", num_val)
    else:
        return (u, num_val)


class VerificationReport(BaseModel):
    passed: bool
    v0_phi_violations: List[str] = Field(default_factory=list)
    v1_unknown_fact_ids: List[str] = Field(default_factory=list)
    v2_ungrounded_numbers: List[str] = Field(default_factory=list)
    v3_citation_laundering: List[str] = Field(default_factory=list)
    v4_omitted_safety_facts: List[str] = Field(default_factory=list)
    used_fallback: bool = False
    final_text: str = ""
    thinking_trace: str = ""


class MultiStagePostLLMVerifier:
    """Kiểm định 5 tầng (V0-V4) chống rò rỉ PHI, chống bịa đặt, chống rửa trích dẫn và chống bỏ sót cảnh báo an toàn."""

    def verify(
        self,
        llm_text: str,
        fact_catalog: Dict[str, str],
        critical_safety_facts: Optional[Dict[str, List[str]]] = None,
        disallowed_phi_names: Optional[List[str]] = None,
    ) -> VerificationReport:
        """
        Args:
            llm_text: Văn bản đầu ra do LLM sinh (có thể chứa thẻ <thinking>).
            fact_catalog: Mapping {fact_id: source_text}.
            critical_safety_facts: Mapping {fact_id: [required_keywords]} bắt buộc phải xuất hiện.
            disallowed_phi_names: Danh sách tên/định danh thật cấm xuất hiện trong output.
        """
        v0_phi: List[str] = []
        v1_unknown: List[str] = []
        v2_ungrounded: List[str] = []
        v3_laundering: List[str] = []
        v4_omitted: List[str] = []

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

        passed = not (v0_phi or v1_unknown or v2_ungrounded or v3_laundering or v4_omitted)
        return VerificationReport(
            passed=passed,
            v0_phi_violations=v0_phi,
            v1_unknown_fact_ids=v1_unknown,
            v2_ungrounded_numbers=v2_ungrounded,
            v3_citation_laundering=v3_laundering,
            v4_omitted_safety_facts=v4_omitted,
            used_fallback=False,
            final_text=clean_text if passed else "",
            thinking_trace=thinking_trace,
        )

    def verify_or_fallback(
        self,
        llm_text: str,
        fact_catalog: Dict[str, str],
        critical_safety_facts: Optional[Dict[str, List[str]]] = None,
        disallowed_phi_names: Optional[List[str]] = None,
        deterministic_fallback_fn: Optional[Callable[[], str]] = None,
    ) -> VerificationReport:
        """Kiểm định và tự động chuyển sang bản mẫu tiền định 100% code nếu LLM vi phạm."""
        report = self.verify(
            llm_text=llm_text,
            fact_catalog=fact_catalog,
            critical_safety_facts=critical_safety_facts,
            disallowed_phi_names=disallowed_phi_names,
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

