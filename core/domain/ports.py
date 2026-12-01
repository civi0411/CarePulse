"""
Domain Ports (Driven and Driving Interfaces).
Thiết lập các cổng giao tiếp trừu tượng (Ports) tuân thủ kiến trúc Hexagonal / Clean Architecture:
1. `EncounterRepository(ABC)`: Cổng lưu trữ hồ sơ bệnh án đa đợt khám.
2. `BaseKnowledgeRetriever(ABC)`: Lớp cơ sở trừu tượng (Template Method + Strategy Pattern)
   cho toàn bộ động cơ truy xuất tri thức trong hệ thống (GraphRAG / KG, Pharma Hybrid RAG, Nurse SOP RAG).
3. `IdentityVerifier(ABC)`: Cổng xác thực danh tính người thao tác (vai lấy từ thông tin đã ký, không từ request).
"""
from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Protocol, runtime_checkable

from core.domain.encounter import Encounter

logger = logging.getLogger(__name__)

RetrievalStrategy = Literal["graph", "vector_hybrid", "tabular_rule", "lexical_sop"]


class KnowledgeDomain(str, Enum):
    """Tên miền tri thức chuẩn dùng chung cho RBAC, KG và VectorDB."""

    DOCTOR = "doctor"
    PHARMACY = "pharmacy"
    NURSING = "nursing"


class ClinicalRole(str, Enum):
    """
    Vai trò lâm sàng chuẩn hóa toàn hệ thống (Domain Enum).
    - DOCTOR: Bác sĩ điều trị / Bác sĩ phòng khám ("doctor_order")
    - PHARMACIST: Dược sĩ lâm sàng / Agent Dược ("doctor_drug")
    - NURSE: Điều dưỡng chăm sóc / buồng bệnh ("nurse")
    """
    DOCTOR = "doctor_order"
    PHARMACIST = "doctor_drug"
    NURSE = "nurse"

    @classmethod
    def parse(cls, raw: Any) -> "ClinicalRole":
        """Chuyển đổi linh hoạt mọi chuỗi định danh vai trò lâm sàng về Enum chuẩn."""
        if isinstance(raw, cls):
            return raw
        val = str(raw or "").strip().lower()
        if val in ("doctor", "doctor_order", "attending_physician", "physician", "bs", "bac_si"):
            return cls.DOCTOR
        if val in ("pharmacist", "clinical_pharmacist", "doctor_drug", "pharma", "ds", "duoc_si"):
            return cls.PHARMACIST
        if val in ("nurse", "bedside_nurse", "dd", "dieu_duong"):
            return cls.NURSE
        return cls.DOCTOR


class TaskClassifier(ABC):
    """Hexagonal Port cho bộ phân loại ý định / tác vụ."""

    @abstractmethod
    def predict(self, text: str, tasks: Any) -> Any:
        """Dự đoán tác vụ từ văn bản đã lọc định danh."""
        pass


class ParaclinicalAdvisoryPort(ABC):
    """Hexagonal Driven Port cho bộ tư vấn cận lâm sàng cảnh báo sớm."""

    @abstractmethod
    def predict_advisory(self, encounter: Encounter) -> Optional[Any]:
        """Dự đoán cảnh báo sớm từ dữ liệu ca bệnh."""
        pass


class DrugSafetyChecker(ABC):
    """Hexagonal Driven Port cho bộ kiểm tra an toàn dược lý tiền định (DDI, eGFR, dị ứng, thai kỳ)."""

    @abstractmethod
    def check_drug_safety(
        self,
        proposed_drug: str,
        active_meds: List[str],
        egfr: float | None = None,
        comorbidities: Optional[List[str]] = None,
        is_pregnant: bool = False,
        is_lactating: bool = False,
        trimester: Optional[int] = None,
        age_days: Optional[int] = None,
        max_non_critical_alerts: Optional[int] = None,
        labs: Optional[Dict[str, float]] = None,
        dose_str: str = "",
        daily_dose_g: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Kiểm tra an toàn dùng thuốc đối với chức năng thận, tương tác DDI và tiền sử dị ứng."""
        pass

    @abstractmethod
    def check_allergy(
        self,
        drug: str,
        allergies: List[str],
        allergy_details: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Kiểm tra dị ứng chéo và phản ứng nặng trên da (SCAR)."""
        pass


_DEFAULT_SAFETY_CHECKER: Optional[Any] = None


def register_drug_safety_checker(checker: Any) -> None:
    """Đăng ký implementation của DrugSafetyChecker (thường là DeterministicSafetyGrid)."""
    global _DEFAULT_SAFETY_CHECKER
    _DEFAULT_SAFETY_CHECKER = checker


def get_drug_safety_checker() -> Any:
    """Lấy implementation hiện hành của DrugSafetyChecker (hỗ trợ lazy lookup)."""
    global _DEFAULT_SAFETY_CHECKER
    if _DEFAULT_SAFETY_CHECKER is None:
        try:
            import importlib
            mod = importlib.import_module("core.clinical_domains.pharmacy.safety_grid")
            _DEFAULT_SAFETY_CHECKER = getattr(mod, "safety_grid", None)
        except Exception as e:
            logger.debug("Lazy load of drug safety checker failed: %s", e)
    return _DEFAULT_SAFETY_CHECKER


_DEFAULT_DIAGNOSTIC_PIPELINE: Optional[Any] = None
_DEFAULT_CLINICAL_BRIEF_BUILDER: Optional[Any] = None


def register_clinical_brief_builder(builder: Any) -> None:
    """Đăng ký hàm/service dựng ClinicalBrief (tránh clinical_domains import ngược agents)."""
    global _DEFAULT_CLINICAL_BRIEF_BUILDER
    _DEFAULT_CLINICAL_BRIEF_BUILDER = builder


def get_clinical_brief_builder() -> Any:
    """Lấy builder dựng ClinicalBrief đã đăng ký từ tầng điều phối."""
    global _DEFAULT_CLINICAL_BRIEF_BUILDER
    if _DEFAULT_CLINICAL_BRIEF_BUILDER is None:
        try:
            import importlib
            mod = importlib.import_module("core.agents.orchestrator")
            orch = getattr(mod, "orchestrator", None)
            if orch and hasattr(orch, "build_clinical_brief"):
                _DEFAULT_CLINICAL_BRIEF_BUILDER = orch.build_clinical_brief
        except Exception as e:
            logger.debug("Lazy load of clinical brief builder failed: %s", e)
    return _DEFAULT_CLINICAL_BRIEF_BUILDER


_DEFAULT_CLS_PROCESSOR: Optional[Any] = None


def register_cls_processor(processor: Any) -> None:
    """Đăng ký bộ xử lý sự kiện CLS (tránh presentation/clinical_domains import ngược agents)."""
    global _DEFAULT_CLS_PROCESSOR
    _DEFAULT_CLS_PROCESSOR = processor


def get_cls_processor() -> Any:
    """Lấy bộ xử lý sự kiện CLS đã đăng ký từ tầng điều phối."""
    global _DEFAULT_CLS_PROCESSOR
    if _DEFAULT_CLS_PROCESSOR is None:
        try:
            import importlib
            mod = importlib.import_module("core.agents.orchestrator")
            orch = getattr(mod, "orchestrator", None)
            if orch and hasattr(orch, "process_cls_event_payload"):
                _DEFAULT_CLS_PROCESSOR = orch.process_cls_event_payload
        except Exception as e:
            logger.debug("Lazy load of CLS processor failed: %s", e)
    return _DEFAULT_CLS_PROCESSOR


def register_diagnostic_pipeline(pipeline: Any) -> None:
    """Đăng ký implementation của Differential Diagnostic Pipeline."""
    global _DEFAULT_DIAGNOSTIC_PIPELINE
    _DEFAULT_DIAGNOSTIC_PIPELINE = pipeline


def get_diagnostic_pipeline() -> Any:
    """Lấy implementation hiện hành của Diagnostic Pipeline (hỗ trợ lazy lookup)."""
    global _DEFAULT_DIAGNOSTIC_PIPELINE
    if _DEFAULT_DIAGNOSTIC_PIPELINE is None:
        try:
            import importlib
            mod = importlib.import_module("core.clinical_domains.doctor.hybrid_pipeline")
            get_pipe = getattr(mod, "get_hybrid_pipeline", None)
            if callable(get_pipe):
                _DEFAULT_DIAGNOSTIC_PIPELINE = get_pipe()
        except Exception as e:
            logger.debug("Lazy load of diagnostic pipeline failed: %s", e)
    return _DEFAULT_DIAGNOSTIC_PIPELINE



@dataclass
class FilterContext:
    """Ngữ cảnh lâm sàng chuẩn hóa cho bộ lọc chẩn đoán phân biệt và sàng lọc an toàn."""
    patient_id: str = "anon-patient"
    age: int = 65
    sex: str = "ALL"
    is_pregnant: bool = False
    trimester: Optional[int] = None
    is_lactating: bool = False
    comorbidities: List[str] = field(default_factory=list)
    allergy_details: List[Dict[str, Any]] = field(default_factory=list)
    genetic_traits: Dict[str, Any] = field(default_factory=dict)
    symptoms: List[str] = field(default_factory=list)
    negated_symptoms: List[str] = field(default_factory=list)
    vitals: Dict[str, Any] = field(default_factory=dict)
    lab_results: Dict[str, float] = field(default_factory=dict)
    qualitative_labs: Dict[str, str] = field(default_factory=dict)
    imaging_findings: List[str] = field(default_factory=list)
    active_meds: List[str] = field(default_factory=list)
    allergies: List[str] = field(default_factory=list)


@dataclass
class RetrievedChunk:
    """Đơn vị tri thức chuẩn hóa trả về từ mọi nhánh Hybrid RAG (Graph, Vector, Tabular, SOP)."""

    chunk_id: str
    source_id: str
    title: str
    section: str
    text: str
    score: float = 1.0
    strategy: RetrievalStrategy = "vector_hybrid"
    channel: Literal["KG", "TEXT"] = "TEXT"
    is_excluded: bool = False
    url: str = ""
    page: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


CLINICAL_ACRONYMS: Dict[str, str] = {
    "CAP": "Community Acquired Pneumonia / Viêm phổi cộng đồng",
    "HAP": "Hospital Acquired Pneumonia / Viêm phổi bệnh viện",
    "VAP": "Ventilator Associated Pneumonia / Viêm phổi thở máy",
    "DKA": "Diabetic Ketoacidosis / Nhiễm toan ceton do đái tháo đường",
    "HHS": "Hyperosmolar Hyperglycemic State / Hôn mê tăng áp lực thẩm thấu do đái tháo đường",
    "AKI": "Acute Kidney Injury / Tổn thương thận cấp",
    "CKD": "Chronic Kidney Disease / Bệnh thận mạn",
    "PE": "Pulmonary Embolism / Thuyên tắc phổi",
    "DVT": "Deep Vein Thrombosis / Huyết khối tĩnh mạch sâu",
    "CHF": "Congestive Heart Failure / Suy tim sung huyết",
    "STEMI": "ST-Elevation Myocardial Infarction / Nhồi máu cơ tim ST chênh lên",
    "NSTEMI": "Non-ST-Elevation Myocardial Infarction / Nhồi máu cơ tim không ST chênh lên",
    "ACS": "Acute Coronary Syndrome / Hội chứng vành cấp",
    "COPD": "Chronic Obstructive Pulmonary Disease / Bệnh phổi tắc nghẽn mạn tính",
    "GERD": "Gastroesophageal Reflux Disease / Trào ngược dạ dày thực quản",
    "AF": "Atrial Fibrillation / Rung nhĩ",
    "UTI": "Urinary Tract Infection / Nhiễm khuẩn tiết niệu",
    "UGIB": "Upper Gastrointestinal Bleeding / Xuất huyết tiêu hóa trên",
    "ARDS": "Acute Respiratory Distress Syndrome / Hội chứng suy hô hấp cấp tiến triển",
}


def normalize_clinical_query(raw_query: str) -> str:
    """Mở rộng từ viết tắt y khoa thông dụng và chuẩn hóa truy vấn RAG."""
    query = (raw_query or "").strip()
    if not query:
        return ""
    words = re.split(r"(\b[A-Za-z]+\b)", query)
    expanded_parts = []
    for w in words:
        upper_w = w.upper()
        if upper_w in CLINICAL_ACRONYMS:
            expanded_parts.append(f"{w} ({CLINICAL_ACRONYMS[upper_w]})")
        else:
            expanded_parts.append(w)
    return "".join(expanded_parts)


class BaseKnowledgeRetriever(ABC):
    """
    Lớp cơ sở trừu tượng (OOP Base Port) cho toàn bộ các bộ truy xuất tri thức (KG & RAG).
    Áp dụng Template Method Pattern:
      `retrieve()` -> tiền kiểm truy vấn -> `_do_retrieve()` (đa hình ở lớp con) -> `verify_provenance()` (Bất biến số 3).
    """

    retriever_id: str = "base.retriever"
    domain_scope: str = "all"

    def retrieve(self, query: str, top_k: int = 5, **filters: Any) -> List[RetrievedChunk]:
        """Template Method thực thi truy xuất và cưỡng chế kiểm tra nguồn gốc (Bất biến số 3)."""
        clean_query = normalize_clinical_query(query)
        if not clean_query and not filters:
            return []
        raw_chunks = self._do_retrieve(clean_query, top_k=top_k, **filters)
        return self.verify_provenance(raw_chunks)[:top_k]

    @abstractmethod
    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> List[RetrievedChunk]:
        """Phương thức trừu tượng để các lớp con (KG GraphRAG, Pharma Vector/Tabular RAG, Nurse SOP RAG) kế thừa."""
        pass

    def verify_provenance(self, chunks: List[RetrievedChunk]) -> List[RetrievedChunk]:
        """Bất biến số 3 (Strict Provenance): Loại bỏ mọi đoạn tri thức không có `source_id` hợp lệ."""
        return [c for c in chunks if c.source_id and c.source_id.strip()]


class CompositeHybridRetriever(BaseKnowledgeRetriever):
    """
    Composite Pattern: Hợp nhất đa nhánh truy xuất (GraphRAG + Vector/Sparse RAG + Tabular + SOP)
    dưới cùng một giao diện `BaseKnowledgeRetriever` và xuất chuẩn `EvidenceBundle`.
    """

    retriever_id = "hybrid.composite_retriever"
    domain_scope = "all"

    def __init__(self, retrievers: Optional[List[BaseKnowledgeRetriever]] = None):
        self.retrievers: List[BaseKnowledgeRetriever] = list(retrievers or [])
        self.last_retrieval_mode: Literal["REAL_HYBRID", "DEGRADED"] = "REAL_HYBRID"

    def _chunk_channel(self, chunk: RetrievedChunk, retriever: BaseKnowledgeRetriever) -> Literal["KG", "TEXT"]:
        if chunk.channel in ("KG", "TEXT"):
            if chunk.channel == "KG" or chunk.strategy == "graph" or "kg" in getattr(retriever, "retriever_id", "").lower():
                return "KG"
        return "KG" if chunk.strategy == "graph" else "TEXT"

    def _detect_retriever_mode(self, retriever: BaseKnowledgeRetriever) -> Optional[Literal["REAL_HYBRID", "DEGRADED"]]:
        r_id = getattr(retriever, "retriever_id", "")
        if "vector" not in r_id and not hasattr(retriever, "retrieval_mode"):
            return None
        last_mode = getattr(retriever, "last_retrieval_mode", None)
        prop_mode = getattr(retriever, "retrieval_mode", None)
        if "DEGRADED" in (last_mode, prop_mode):
            return "DEGRADED"
        if "REAL_HYBRID" in (last_mode, prop_mode):
            return "REAL_HYBRID"
        return None

    @staticmethod
    def _extract_excluded_drugs(kg_chunks: List[RetrievedChunk], filters: Dict[str, Any]) -> set[str]:
        excluded: set[str] = {str(x).strip().lower() for x in (filters.get("excluded_drugs") or []) if x}
        for c in kg_chunks:
            meta = c.metadata or {}
            if c.is_excluded or meta.get("is_excluded"):
                for key in ("drug", "excluded_drug", "target", "source"):
                    val = str(meta.get(key) or "").strip().lower()
                    if val and len(val) >= 3 and ":" not in val:
                        excluded.add(val)
                for dm in meta.get("drugs_mentioned") or []:
                    if dm:
                        excluded.add(str(dm).strip().lower())
        return excluded

    @staticmethod
    def _filter_contradicted_text_chunks(
        text_chunks: List[RetrievedChunk],
        excluded_drugs: set[str],
    ) -> List[RetrievedChunk]:
        """Lọc bỏ hoặc đánh dấu loại trừ các đoạn văn Qdrant khuyên dùng thuốc đã bị KG/SafetyGrid cấm."""
        if not excluded_drugs:
            return text_chunks
        filtered: List[RetrievedChunk] = []
        for c in text_chunks:
            meta = c.metadata or {}
            sec_type = str(meta.get("section_type") or meta.get("doc_type") or "").lower()
            is_warning_doc = any(k in sec_type for k in ("contra", "warn", "ddi", "inter", "chống chỉ định"))
            if is_warning_doc:
                filtered.append(c)
                continue
            chunk_drugs = {str(meta.get("drug") or "").strip().lower()} | {
                str(x).strip().lower() for x in (meta.get("drugs_mentioned") or []) if x
            }
            chunk_drugs.discard("")
            txt_low = c.text.lower()
            hit_excluded = any(ex in chunk_drugs or re.search(rf"\b{re.escape(ex)}\b", txt_low) for ex in excluded_drugs)
            if hit_excluded:
                # Không cho phép lọt vào kênh khuyên dùng tích cực; loại bỏ để chống mâu thuẫn KG <-> VectorDB
                continue
            filtered.append(c)
        return filtered

    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> List[RetrievedChunk]:
        kg_chunks: List[RetrievedChunk] = []
        text_chunks: List[RetrievedChunk] = []
        degraded = False

        # Bước 1: KG chạy trước để rút thực thể & danh sách thuốc bị loại trừ cứng
        kg_retrievers = [r for r in self.retrievers if "kg" in getattr(r, "retriever_id", "").lower()]
        vec_retrievers = [r for r in self.retrievers if r not in kg_retrievers]

        for r in kg_retrievers:
            sub_k = int(filters.get("kg_max_edges", 25))
            try:
                hits = r.retrieve(clean_query, top_k=max(top_k, sub_k), **filters)
            except Exception as exc:
                logger.warning("KG retriever failed in GraphGuidedHybridRetriever: %s", exc)
                continue
            for c in hits:
                c.channel = "KG"
                kg_chunks.append(c)

        excluded_drugs = self._extract_excluded_drugs(kg_chunks, filters)
        vec_filters = {**filters, "excluded_drugs": sorted(excluded_drugs)} if excluded_drugs else dict(filters)

        # Bước 2: VectorDB chạy với ngữ cảnh đã gắn từ KG và bị lọc chống mâu thuẫn
        for r in vec_retrievers:
            try:
                hits = r.retrieve(clean_query, top_k=top_k, **vec_filters)
            except Exception as exc:
                logger.warning("Vector/Text retriever failed in GraphGuidedHybridRetriever: %s", exc)
                if "vector" in getattr(r, "retriever_id", "") or hasattr(r, "retrieval_mode"):
                    degraded = True
                continue
            detected = self._detect_retriever_mode(r)
            if detected == "DEGRADED":
                degraded = True
            for c in hits:
                ch = self._chunk_channel(c, r)
                c.channel = ch
                if ch == "KG":
                    kg_chunks.append(c)
                else:
                    text_chunks.append(c)

        text_chunks = self._filter_contradicted_text_chunks(text_chunks, excluded_drugs)
        self.last_retrieval_mode = "DEGRADED" if degraded else "REAL_HYBRID"
        kg_chunks.sort(key=lambda c: c.score, reverse=True)
        text_chunks.sort(key=lambda c: c.score, reverse=True)

        # Cân bằng hai kênh KG và TEXT để một kênh không nuốt mất kênh còn lại khi cắt top_k
        merged: List[RetrievedChunk] = []
        if kg_chunks and text_chunks:
            half_k = max(1, top_k // 2)
            merged.extend(kg_chunks[: max(half_k, top_k - len(text_chunks[:half_k]))])
            merged.extend(text_chunks[: max(1, top_k - len(merged))])
            # Nếu vẫn còn chỗ, lấp thêm phần còn dư theo điểm số
            seen_ids = {c.chunk_id for c in merged}
            leftovers = [c for c in (kg_chunks + text_chunks) if c.chunk_id not in seen_ids]
            leftovers.sort(key=lambda c: c.score, reverse=True)
            merged.extend(leftovers[: max(0, top_k - len(merged))])
        else:
            merged = (kg_chunks + text_chunks)
            merged.sort(key=lambda c: c.score, reverse=True)
        return merged

    def retrieve_evidence_bundle(
        self,
        query: str,
        *,
        top_k: int = 8,
        kg_max_edges: int = 25,
        **filters: Any,
    ) -> "EvidenceBundle":
        """
        Truy xuất hợp nhất đa kênh và đóng gói trực tiếp thành một `EvidenceBundle` duy nhất:
        - `facts`: các `EvidenceItem` từ `channel="KG"` và `channel="TEXT"` có `source_id` thật.
        - `excluded`: các cạnh chống chỉ định/loại trừ từ KG (`is_excluded=True`).
        - `retrieval_mode`: bảo toàn cờ `DEGRADED` thật từ `UnifiedQdrantStore` (không che giấu).
        """
        from core.domain.evidence import EvidenceBundle, EvidenceItem, RejectedOption

        clean_query = normalize_clinical_query(query)
        combined_k = max(top_k, kg_max_edges + top_k)
        chunks = self.retrieve(
            clean_query or query,
            top_k=combined_k,
            kg_max_edges=kg_max_edges,
            **filters,
        )

        # Đảm bảo cả hai kênh KG và TEXT đều hiện diện trong giới hạn top_k / kg_max_edges
        has_kg = any(c.channel == "KG" for c in chunks)
        has_text = any(c.channel == "TEXT" for c in chunks)
        if not (has_kg and has_text):
            for r in self.retrievers:
                r_id = getattr(r, "retriever_id", "")
                if not has_text and ("vector" in r_id or hasattr(r, "retrieval_mode")):
                    try:
                        excluded_drugs = self._extract_excluded_drugs(chunks, filters)
                        extra = self._filter_contradicted_text_chunks(
                            r.retrieve(clean_query or query, top_k=top_k, **filters),
                            excluded_drugs,
                        )
                        for c in extra:
                            c.channel = "TEXT"
                            if all(ex.chunk_id != c.chunk_id for ex in chunks):
                                chunks.append(c)
                        if self._detect_retriever_mode(r) == "DEGRADED":
                            self.last_retrieval_mode = "DEGRADED"
                    except Exception:
                        self.last_retrieval_mode = "DEGRADED"

        facts: List[EvidenceItem] = []
        excluded: List[EvidenceItem] = []
        rejected: List[RejectedOption] = []
        seen_fids: set[str] = set()

        for idx, c in enumerate(chunks, 1):
            prefix = "FACT-KG" if c.channel == "KG" else "FACT-TXT"
            raw_fid = f"{prefix}-{idx:02d}"
            while raw_fid in seen_fids:
                idx += 1
                raw_fid = f"{prefix}-{idx:02d}"
            seen_fids.add(raw_fid)

            is_excl = bool(c.is_excluded or (c.metadata or {}).get("is_excluded"))
            item = EvidenceItem(
                fact_id=raw_fid,
                claim=c.text,
                channel=c.channel,
                authority_tier="TIER_A",
                status="excluded" if is_excl else "confirmed",
                source_id=c.source_id,
                source_ref=c.section or c.title,
            )
            if is_excl:
                excluded.append(item)
                meta = c.metadata or {}
                cand_name = str(meta.get("drug") or meta.get("target") or c.section or c.title)
                rejected.append(
                    RejectedOption(
                        candidate_name=cand_name,
                        candidate_type="drug",
                        reason=c.text,
                        contraindication_code=str(meta.get("relation") or "CONTRAINDICATION_RULE"),
                        source_id=c.source_id,
                    )
                )
            else:
                facts.append(item)

        return EvidenceBundle(
            facts=facts,
            excluded=excluded,
            rejected_options=rejected,
            retrieval_mode=self.last_retrieval_mode,
        )


GraphGuidedHybridRetriever = CompositeHybridRetriever


class EncounterRepository(ABC):
    """
    Driven Port: Lưu trữ và truy xuất hồ sơ bệnh án (Encounter).
    Các adapter cụ thể:
    - InMemoryEncounterRepository: Phục vụ demo/pitching với dữ liệu giả lập.
    - SqliteEncounterRepository: Sandbox lưu trữ cục bộ.
    - HisFhirEncounterRepository: Tích hợp với hệ thống HIS/EMR thực tế qua chuẩn HL7 FHIR.
    """

    @abstractmethod
    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        """Truy xuất một đợt khám/điều trị theo mã ID."""
        pass

    @abstractmethod
    def get_by_patient_id(self, patient_id: str) -> List[Encounter]:
        """Truy xuất toàn bộ các đợt khám/điều trị của một người bệnh theo mã patient_id (theo dõi dọc/longitudinal tracking)."""
        pass

    @abstractmethod
    def save(self, encounter: Encounter) -> None:
        """Lưu hoặc cập nhật hồ sơ đợt khám."""
        pass

    @abstractmethod
    def list_encounters(self, limit: int = 50) -> List[Encounter]:
        """Danh sách các đợt khám gần nhất."""
        pass


@dataclass(frozen=True)
class Principal:
    """Danh tính đã xác thực của người thao tác: mã người dùng và vai được cấp."""
    user_id: str
    role: str


class InvalidCredentials(Exception):
    """Thông tin xác thực thiếu, sai chữ ký hoặc đã hết hạn."""


class IdentityVerifier(ABC):
    """Cổng xác thực: đổi thông tin xác thực (token) thành Principal, sai thì ném InvalidCredentials."""

    @abstractmethod
    def verify(self, token: str) -> Principal:
        """Trả Principal của token hợp lệ."""


# =========================================================================
# Hexagonal Port Registry (Dependency Inversion cho Agents & Clinical Domains)
# =========================================================================

_PORT_PROVIDERS: Dict[str, Any] = {}

_DEFAULT_PORT_SPECS: Dict[str, tuple[str, str, bool]] = {
    "kg_service": ("core.infrastructure.kg.service", "kg_service", False),
    "drug_normalizer": ("core.infrastructure.kg.drug_normalizer", "drug_normalizer", False),
    "vector_store": ("core.infrastructure.vector.qdrant_store", "get_unified_vector_store", True),
    "composite_retriever": ("core.infrastructure.rag", "get_composite_hybrid_retriever", True),
    "pii_redactor": ("core.infrastructure.governance.pii_redactor", "pii_redactor", False),
    "prompt_guard": ("core.infrastructure.governance.prompt_guard", "prompt_guard", False),
    "kill_switch": ("core.infrastructure.governance.kill_switch", "kill_switch", False),
    "event_store": ("core.infrastructure.events.store", "event_store", False),
    "encounter_repository": ("core.infrastructure.repositories", "encounter_repository", False),
    "llm_verifier": ("core.infrastructure.llm.verifier", "post_llm_verifier", False),
    "identity_verifier": ("core.infrastructure.governance.identity", "HmacTokenVerifier", False),
    "fhir_mapper": ("core.infrastructure.fhir.mapper", "fhir_mapper", False),
    "fhir_validator": ("core.infrastructure.fhir.validator", "validate_fhir_resource", False),
}


class IHISReadPort(ABC):
    """Port Đọc-Chỉ-Đọc từ HIS/LIS/PACS chuẩn hóa cho Sidecar Clinical Overlay."""

    @abstractmethod
    def fetch_encounter_aggregate(self, encounter_id: str) -> Optional[Encounter]:
        """Nạp Aggregate Encounter chuẩn từ nguồn HIS/Sandbox."""

    @abstractmethod
    def fetch_lab_results(self, encounter_id: str) -> List[Dict[str, Any]]:
        """Truy xuất danh sách xét nghiệm LIS đã xác thực."""

    @abstractmethod
    def fetch_imaging_orders(self, encounter_id: str) -> List[Dict[str, Any]]:
        """Truy xuất báo cáo CĐHA/Thăm dò chức năng PACS."""

    @abstractmethod
    def list_encounter_ids(self) -> List[str]:
        """Liệt kê mã đợt khám đang khả dụng."""


@runtime_checkable
class ISpeechIntakePort(Protocol):
    """Port duy nhất nối module Speech (`capabilities/speech/`) vào lõi CarePulse."""

    def transcribe_audio(self, audio_path: Any, dictation_id: Optional[str] = None) -> Dict[str, Any]:
        """Chuyển đổi âm thanh sang TranscriptDTO thô (không sửa nghĩa)."""
        ...

    def build_intake_draft(self, transcript: Dict[str, Any], encounter_id: str) -> Dict[str, Any]:
        """Chuẩn hóa -> Bóc tách -> Kiểm chứng trích dẫn (G0-G6) -> SpeechIntakeDraftDTO."""
        ...


def register_port(name: str, provider: Any) -> None:
    """Đăng ký nhà cung cấp (adapter hoặc factory callable) cho một Driven Port."""
    _PORT_PROVIDERS[name] = provider


def resolve_port(name: str) -> Any:
    """Phân giải Driven Port theo tên, ưu tiên provider đã đăng ký bởi Infrastructure."""
    if name in _PORT_PROVIDERS:
        prov = _PORT_PROVIDERS[name]
        return prov() if callable(prov) else prov
    spec = _DEFAULT_PORT_SPECS.get(name)
    if spec is None:
        raise KeyError(f"Unknown Hexagonal port: {name}")
    mod_path, attr_name, is_factory = spec
    import importlib
    mod = importlib.import_module(mod_path)
    obj = getattr(mod, attr_name)
    return obj() if is_factory else obj
