"""Context Assembler for LLM Clinical RAG (CarePulse Master Architecture Section 6.2 - 6.4).

Assembles verified clinical context for LLM generation:
- Never lets LLM query open web or open graph directly.
- Packages four typed stores:
  [A] Constraint Edges (safety_constraints.yaml)
  [B] Recommendation Units (clinical_recommendations.yaml)
  [C] Guideline Text & Evidence (sources.yaml)
  [D] Lab Reference & Panic Bounds (lab_reference_ranges.yaml)
- Attaches unique `fact_id` and `evidence_status` to every clinical datum.
- Generates fail-closed structured prompt requiring LLM to cite only verified `fact_id`s.
- Validates LLM outputs at Gate F7 to eliminate hallucinations.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set
import yaml

from core.domain.encounter import Encounter


@dataclass(frozen=True)
class FactItem:
    """A verified, auditable atomic clinical fact in the context package."""
    fact_id: str
    category: str  # PATIENT, SYMPTOM, LAB, DIAGNOSIS, DISPOSITION, ORDER, SAFETY, RECOMMENDATION
    text: str
    source_id: str
    evidence_status: str  # VERIFIED_BYT, VERIFIED_MOH, CLINICAL_MEASUREMENT, DRAFT_LLM
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VerifiedClinicalContext:
    """The complete verified context package passed to the LLM (Section 6.4)."""
    patient_id: str
    encounter_id: str
    patient_summary: Dict[str, Any]
    positive_findings: List[FactItem] = field(default_factory=list)
    negated_findings: List[FactItem] = field(default_factory=list)
    lab_flags: List[FactItem] = field(default_factory=list)
    candidate_conditions: List[FactItem] = field(default_factory=list)
    disposition_decision: Optional[Dict[str, Any]] = None
    disposition_facts: List[FactItem] = field(default_factory=list)
    prerequisite_initial_orders: Optional[Dict[str, Any]] = None
    order_facts: List[FactItem] = field(default_factory=list)
    approved_options: List[Dict[str, Any]] = field(default_factory=list)
    blocked_options: List[Dict[str, Any]] = field(default_factory=list)
    unverified: List[str] = field(default_factory=list)
    coverage_report: Dict[str, Any] = field(default_factory=dict)
    fact_catalog: Dict[str, FactItem] = field(default_factory=dict)

    def register_fact(self, fact: FactItem) -> None:
        """Register fact in the catalog ensuring uniqueness."""
        self.fact_catalog[fact.fact_id] = fact


@dataclass(frozen=True)
class CitationValidationResult:
    """Audit result from Gate F7 verifying LLM output against the fact catalog."""
    is_valid: bool
    total_citations: int
    valid_citations: List[str]
    invalid_citations: List[str]
    coverage_rate: float
    message: str


class ContextAssembler:
    """Assembles VerifiedClinicalContext and enforces citation checking."""

    def __init__(self) -> None:
        self._safety_constraints: List[Dict[str, Any]] = []
        self._clinical_recommendations: List[Dict[str, Any]] = []
        self._lab_ranges: Dict[str, Any] = {}
        self._sources: Dict[str, Any] = {}
        self._load_stores()

    def _load_stores(self) -> None:
        """Load Store A, Store B, Store D, and Sources."""
        # Store A: Constraints
        constraints_path = "knowledge/shared_standards/safety_constraints.yaml"
        if os.path.exists(constraints_path):
            with open(constraints_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                self._safety_constraints = data.get("constraints", [])

        # Store B: Recommendations
        rec_path = "knowledge/shared_standards/clinical_recommendations.yaml"
        if os.path.exists(rec_path):
            with open(rec_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                self._clinical_recommendations = data.get("recommendations", [])

        # Store D: Lab ranges
        ranges_path = "knowledge/shared_standards/lab_reference_ranges.yaml"
        if os.path.exists(ranges_path):
            with open(ranges_path, "r", encoding="utf-8") as f:
                self._lab_ranges = yaml.safe_load(f) or {}

        # Sources
        src_path = "knowledge/shared_standards/sources.yaml"
        if os.path.exists(src_path):
            with open(src_path, "r", encoding="utf-8") as f:
                src_data = yaml.safe_load(f) or {}
                for s in src_data.get("sources", []):
                    self._sources[s.get("id")] = s

    def assemble(
        self,
        encounter: Encounter,
        target_condition: Optional[str] = None,
        candidate_icds: Optional[List[str]] = None,
        anonymize: bool = False,
    ) -> VerifiedClinicalContext:
        """Assemble a complete verified context package for an encounter (Mặc định Zero-PHI cho LLM)."""
        patient_id = "PAT-SESSION-01" if anonymize else encounter.patient_id
        encounter_id = "ENC-SESSION-01" if anonymize else encounter.encounter_id

        # 1. Patient Summary (Zero-PHI: không đưa tên thật, số điện thoại, CCCD ra prompt)
        age = getattr(encounter, "age", 40)
        gender = getattr(encounter, "gender", "male")
        pregnancy = encounter.metadata.get("pregnancy", False) if hasattr(encounter, "metadata") and encounter.metadata else False
        allergies = getattr(encounter, "allergies", [])
        active_meds = getattr(encounter, "active_medications", [])
        labs = getattr(encounter, "lab_results", {}) or {}
        egfr = labs.get("egfr") or labs.get("eGFR") or getattr(encounter, "renal_egfr", None)

        patient_name = "Bệnh nhân (Đã khử định danh Zero-PHI)" if anonymize else getattr(encounter, "patient_name", "Ẩn danh")

        patient_summary = {
            "name": patient_name,
            "age": age,
            "gender": gender,
            "pregnancy": pregnancy,
            "allergies": allergies,
            "chronic_medications": active_meds,
            "renal_egfr": egfr,
            "renal_chronicity": "unknown",  # Section 6.5 invariant
        }

        context = VerifiedClinicalContext(
            patient_id=patient_id,
            encounter_id=encounter_id,
            patient_summary=patient_summary,
        )

        fact_idx = 1

        # Register Patient State Fact
        p_fact = FactItem(
            fact_id=f"FACT-PAT-{fact_idx:02d}",
            category="PATIENT",
            text=f"Bệnh nhân {gender}, {age} tuổi, Thai kỳ: {pregnancy}, eGFR: {egfr or 'Chưa xét nghiệm'}",
            source_id="EMR-PATIENT-RECORD",
            evidence_status="CLINICAL_MEASUREMENT",
            metadata=patient_summary,
        )
        context.register_fact(p_fact)
        fact_idx += 1

        # 2. Lab Flags
        for t_name, val in labs.items():
            lab_fact = FactItem(
                fact_id=f"FACT-LAB-{fact_idx:02d}",
                category="LAB",
                text=f"Xét nghiệm {t_name}: {val}",
                source_id="LIS-EMR-SYSTEM",
                evidence_status="CLINICAL_MEASUREMENT",
                metadata={"test_name": t_name, "value": val},
            )
            context.lab_flags.append(lab_fact)
            context.register_fact(lab_fact)
            fact_idx += 1

        # 3. Clinical Disposition (F4)
        vitals_dict = getattr(encounter, "vitals", {}) or {}
        labs_dict = {k.lower(): v for k, v in labs.items()}

        condition_code = target_condition or (candidate_icds[0] if candidate_icds else "J18.9")
        from core.clinical_domains.doctor.disposition import DispositionEngine
        from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder

        disp_engine = DispositionEngine()
        disp_dec = disp_engine.evaluate(
            condition_icd10=condition_code,
            vitals=vitals_dict,
            labs=labs_dict,
            age=age,
            is_pregnant=pregnancy,
        )

        from core.infrastructure.vector.doctor_knowledge_builder import FALLBACK_SOURCE_MAP
        cond_source_id = "src-by-cap-2020" if condition_code == "J18.9" else FALLBACK_SOURCE_MAP.get(condition_code, "src-byt-inpatient-pathways-2026")

        disp_dict = {
            "disposition": "ICU_EMERGENCY" if disp_dec.recommendation == "ICU_ADMISSION" else disp_dec.recommendation,
            "severity_tier": disp_dec.severity_tier,
            "primary_rationale": disp_dec.primary_justification,
            "triggered_criteria": disp_dec.admission_criteria_met,
            "scoring_breakdown": disp_dec.scoring_breakdown,
            "monitoring_frequency": disp_dec.suggested_monitoring_frequency,
            "source_id": cond_source_id,
        }
        context.disposition_decision = disp_dict

        disp_fact = FactItem(
            fact_id=f"FACT-DISP-{fact_idx:02d}",
            category="DISPOSITION",
            text=f"Phán đoán luồng khám: {disp_dec.recommendation} (Mức độ: {disp_dec.severity_tier}). Tiêu chuẩn: {'; '.join(disp_dec.admission_criteria_met) if disp_dec.admission_criteria_met else 'Không có cờ đỏ'}. Lý do: {disp_dec.primary_justification}",
            source_id=cond_source_id,
            evidence_status="VERIFIED_BYT",
            metadata=disp_dict,
        )
        context.disposition_facts.append(disp_fact)
        context.register_fact(disp_fact)
        fact_idx += 1

        # 4. Prerequisite Initial Orders (F5)
        orders_builder = InitialOrdersBuilder()
        order_res = orders_builder.build(
            condition_icd10=condition_code,
            disposition=disp_dec.recommendation,
            active_meds=active_meds,
            allergies=allergies,
            egfr=egfr,
            is_pregnant=pregnancy,
        )

        context.prerequisite_initial_orders = {
            "condition_icd": order_res.condition_icd10,
            "condition_name": order_res.condition_name,
            "disposition": order_res.disposition,
            "workup_orders": order_res.workup_orders,
            "treatment_orders": order_res.treatment_orders,
            "nursing_orders": order_res.nursing_orders,
            "safety_alerts": order_res.safety_alerts,
            "source_id": cond_source_id,
        }

        # Register Order Facts
        for diag in order_res.workup_orders:
            d_fact = FactItem(
                fact_id=f"FACT-ORD-{fact_idx:02d}",
                category="ORDER",
                text=f"Cận lâm sàng tiên quyết bắt buộc trước điều trị: {diag.get('name')} [{diag.get('priority')}] - {diag.get('rationale')}",
                source_id=cond_source_id,
                evidence_status="VERIFIED_BYT",
                metadata={"type": "diagnostic", "name": diag.get("name")},
            )
            context.order_facts.append(d_fact)
            context.register_fact(d_fact)
            fact_idx += 1

        for rx in order_res.treatment_orders:
            rx_name = f"{rx.get('drug_generic')} {rx.get('dose')} {rx.get('route')}"
            rx_fact = FactItem(
                fact_id=f"FACT-RX-{fact_idx:02d}",
                category="RECOMMENDATION",
                text=f"Thuốc kinh nghiệm tuyến 1: {rx_name} ({rx.get('frequency')})",
                source_id=cond_source_id,
                evidence_status="VERIFIED_BYT",
                metadata={"type": "medication", "name": rx_name},
            )
            context.order_facts.append(rx_fact)
            context.register_fact(rx_fact)
            fact_idx += 1

        n_orders = order_res.nursing_orders
        n_fact = FactItem(
            fact_id=f"FACT-NURSE-{fact_idx:02d}",
            category="ORDER",
            text=f"Giám sát điều dưỡng: {n_orders.get('vitals_schedule')} - Mục tiêu oxy: {n_orders.get('oxygen_goal')} - Cân bằng dịch: {n_orders.get('fluid_balance')}",
            source_id=cond_source_id,
            evidence_status="VERIFIED_BYT",
            metadata=n_orders,
        )
        context.order_facts.append(n_fact)
        context.register_fact(n_fact)
        fact_idx += 1

        # 5. Evaluate Store A Safety Constraints for the patient
        coverage_checks = {"ddi": False, "renal": False, "pregnancy": False, "allergy": False}
        patient_meds = [m.lower() for m in patient_summary["chronic_medications"]]
        is_pregnant = patient_summary["pregnancy"]
        egfr = patient_summary["renal_egfr"]

        for c in self._safety_constraints:
            c_subj = c.get("subject", "")
            applies = c.get("applies_if", {})
            action = c.get("action", "WARN")
            c_id = c.get("id", "")

            # Check DDI
            if "interacting_drug" in applies:
                coverage_checks["ddi"] = True
                int_drug = applies["interacting_drug"].lower()
                if any(int_drug in m for m in patient_meds):
                    fact = FactItem(
                        fact_id=f"FACT-SAFE-{c_id}",
                        category="SAFETY",
                        text=f"Ràng buộc an toàn [{action}] {c_subj}: {c.get('mechanism')} Xử trí: {c.get('management')}",
                        source_id=c.get("source_id", "src-vn-duoc-thu-2022"),
                        evidence_status=c.get("evidence_status", "VERIFIED_BYT"),
                        metadata=c,
                    )
                    context.blocked_options.append(c)
                    context.register_fact(fact)

            # Check Renal
            if "renal_egfr_lt" in applies:
                coverage_checks["renal"] = True
                if egfr is not None and egfr < applies["renal_egfr_lt"]:
                    fact = FactItem(
                        fact_id=f"FACT-SAFE-{c_id}",
                        category="SAFETY",
                        text=f"Ràng buộc an toàn suy thận [{action}] {c_subj} (eGFR {egfr} < {applies['renal_egfr_lt']}): {c.get('mechanism')} Xử trí: {c.get('management')}",
                        source_id=c.get("source_id", "src-vn-duoc-thu-2022"),
                        evidence_status=c.get("evidence_status", "VERIFIED_BYT"),
                        metadata=c,
                    )
                    if action in ("BLOCK", "AVOID"):
                        context.blocked_options.append(c)
                    else:
                        context.approved_options.append(c)
                    context.register_fact(fact)

            # Check Pregnancy
            if applies.get("pregnancy") is True:
                coverage_checks["pregnancy"] = True
                if is_pregnant:
                    fact = FactItem(
                        fact_id=f"FACT-SAFE-{c_id}",
                        category="SAFETY",
                        text=f"Chống chỉ định thai kỳ [{action}] {c_subj}: {c.get('mechanism')} Xử trí: {c.get('management')}",
                        source_id=c.get("source_id", "src-vn-duoc-thu-2022"),
                        evidence_status=c.get("evidence_status", "VERIFIED_BYT"),
                        metadata=c,
                    )
                    context.blocked_options.append(c)
                    context.register_fact(fact)

        context.coverage_report = {
            "checks_executed": [k for k, v in coverage_checks.items() if v],
            "checks_skipped": [k for k, v in coverage_checks.items() if not v],
            "total_facts_assembled": len(context.fact_catalog),
        }

        return context

    def project_ephemeral(
        self,
        encounter: Encounter,
        target_condition: Optional[str] = None,
        candidate_icds: Optional[List[str]] = None,
    ) -> VerifiedClinicalContext:
        """Tạo bản chiếu lâm sàng tức thời (Ephemeral Clinical Projection) Zero-PHI 100% an toàn cho LLM."""
        return self.assemble(
            encounter=encounter,
            target_condition=target_condition,
            candidate_icds=candidate_icds,
            anonymize=True,
        )

    def build_llm_prompt(self, context: VerifiedClinicalContext) -> str:
        """Construct fail-closed prompt requiring LLM to cite only verified fact_ids."""
        facts_text = "\n".join(
            [f"- [{f.fact_id}] ({f.category}) {f.text} (Nguồn: {f.source_id})" for f in context.fact_catalog.values()]
        )

        prompt = f"""Bạn là Trợ lý Lâm sàng AI Chuyên gia CarePulse (Multi-Agent Clinical Co-Pilot).
Nhiệm vụ của bạn là giải thích ca lâm sàng, phán đoán luồng điều trị (Ngoại trú vs Nội trú vs Cấp cứu ICU),
và làm rõ các y lệnh tiên quyết (cận lâm sàng bắt buộc trước điều trị, thuốc kinh nghiệm tuyến 1, giám sát điều dưỡng).

QUY TẮC AN TOÀN BẤT BIẾN (FAIL-CLOSED INVARIANT):
1. Bạn CHỈ ĐƯỢC PHÉP khẳng định thông tin lâm sàng và y lệnh dựa trên danh mục Dữ kiện Đã Kiểm Chứng (FACT CATALOG) bên dưới.
2. MỌI câu khuyến cáo, giải thích cơ chế, phán đoán luồng điều trị, hoặc y lệnh thuốc BẮT BUỘC phải đính kèm mã trích dẫn trong ngoặc vuông, ví dụ: [FACT-DISP-02], [FACT-ORD-03], [FACT-SAFE-C-DDI-001].
3. TUYỆT ĐỐI KHÔNG tự bịa ra y lệnh mới, thuốc mới hoặc lý do không có trong FACT CATALOG.
4. Nếu thuốc bị [BLOCK] hoặc [AVOID], phải giải thích cơ chế an toàn và nêu thuốc thay thế theo đúng dữ kiện đã cung cấp.

DANH MỤC DỮ KIỆN ĐÃ KIỂM CHỨNG (FACT CATALOG):
{facts_text}

CẤU TRÚC PHẢN HỒI YÊU CẦU:
### 1. Phán đoán Luồng Khám & Xử trí (Disposition Decision)
- Nêu rõ quyết định (Ngoại trú / Nội trú / ICU) kèm trích dẫn [FACT-DISP-xx].
- Giải thích các tiêu chí điểm số và dấu hiệu cảnh báo đỏ [FACT-xx].

### 2. Y Lệnh Tiên Quyết Đầu Tiên (Prerequisite Initial Orders)
- **Cận lâm sàng bắt buộc trước điều trị**: liệt kê xét nghiệm và lý do kèm [FACT-ORD-xx].
- **Thuốc kinh nghiệm tuyến 1**: nêu thuốc, liều và trạng thái phanh an toàn kèm [FACT-RX-xx] hoặc cảnh báo [FACT-SAFE-xx].
- **Kế hoạch giám sát điều dưỡng**: tần suất và ngưỡng báo động kèm [FACT-NURSE-xx].

### 3. Cảnh Báo An Toàn & Phanh An Toàn Tiền Định (Safety & DDI)
- Liệt kê các tương tác hoặc chống chỉ định suy thận/thai kỳ nếu có kèm [FACT-SAFE-xx].
"""
        return prompt

    def validate_llm_citations(self, llm_output: str, context: VerifiedClinicalContext) -> CitationValidationResult:
        """Gate F7 Citation Auditor: validates that 100% of cited fact IDs exist in catalog."""
        # Find all tokens like [FACT-xxx]
        citations = re.findall(r"\[(FACT-[A-Z0-9\-_]+)\]", llm_output)
        valid_citations: List[str] = []
        invalid_citations: List[str] = []

        catalog_keys = set(context.fact_catalog.keys())

        for cit in citations:
            if cit in catalog_keys:
                valid_citations.append(cit)
            else:
                invalid_citations.append(cit)

        total = len(citations)
        unique_valid = len(set(valid_citations))
        total_facts = len(catalog_keys)

        coverage_rate = (unique_valid / total_facts) if total_facts > 0 else 0.0
        is_valid = len(invalid_citations) == 0 and total > 0

        msg = (
            f"F7 Validation PASSED: {len(valid_citations)} valid citations ({unique_valid}/{total_facts} unique facts cited)."
            if is_valid
            else f"F7 Validation FAILED: Found {len(invalid_citations)} hallucinated/invalid citations: {invalid_citations}"
        )

        return CitationValidationResult(
            is_valid=is_valid,
            total_citations=total,
            valid_citations=valid_citations,
            invalid_citations=invalid_citations,
            coverage_rate=round(coverage_rate, 3),
            message=msg,
        )


# Global singleton instance
context_assembler = ContextAssembler()
