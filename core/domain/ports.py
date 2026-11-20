"""
Domain Ports (Driven and Driving Interfaces).
Thiết lập các cổng giao tiếp trừu tượng (Ports) tuân thủ kiến trúc Hexagonal / Clean Architecture:
1. `EncounterRepository(ABC)`: Cổng lưu trữ hồ sơ bệnh án đa đợt khám.
2. `BaseKnowledgeRetriever(ABC)`: Lớp cơ sở trừu tượng (Template Method + Strategy Pattern)
   cho toàn bộ động cơ truy xuất tri thức trong hệ thống (GraphRAG / KG, Pharma Hybrid RAG, Nurse SOP RAG).
3. `IdentityVerifier(ABC)`: Cổng xác thực danh tính người thao tác (vai lấy từ thông tin đã ký, không từ request).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

from core.domain.encounter import Encounter

RetrievalStrategy = Literal["graph", "vector_hybrid", "tabular_rule", "lexical_sop"]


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
        clean_query = (query or "").strip()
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
