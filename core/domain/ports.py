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
from typing import Any, Dict, List, Literal, Optional

from core.domain.encounter import Encounter

logger = logging.getLogger(__name__)

RetrievalStrategy = Literal["graph", "vector_hybrid", "tabular_rule", "lexical_sop"]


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
        drug_name: str,
        patient_egfr: Optional[float] = None,
        concurrent_drugs: Optional[List[str]] = None,
        allergies: Optional[List[str]] = None,
        is_pregnant: bool = False,
        is_lactating: bool = False,
    ) -> Any:
        """Kiểm tra an toàn dùng thuốc đối với chức năng thận, tương tác DDI và tiền sử dị ứng."""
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
    dưới cùng một giao diện `BaseKnowledgeRetriever`.
    """

    retriever_id = "hybrid.composite_retriever"
    domain_scope = "all"

    def __init__(self, retrievers: Optional[List[BaseKnowledgeRetriever]] = None):
        self.retrievers: List[BaseKnowledgeRetriever] = list(retrievers or [])

    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> List[RetrievedChunk]:
        merged: List[RetrievedChunk] = []
        for r in self.retrievers:
            merged.extend(r.retrieve(clean_query, top_k=top_k, **filters))
        merged.sort(key=lambda c: c.score, reverse=True)
        return merged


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
