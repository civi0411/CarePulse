"""
Unified Retrieval Fabric (Canonical Cross-Domain RAG & Temporal Drift Compensation).

Hợp nhất các cấu trúc dữ liệu tìm kiếm phân tán (Doctor, Pharmacist, Nurse) thành một
Canonical Data Structure duy nhất:
- CanonicalRetrievedChunk:
  + chunk_id, content, domain, source_id, year, score
  + Temporal Drift Compensation: Bồi hoàn trôi dạt thời gian (ưu tiên guideline QĐ-BYT mới nhất)
  + effective_score = score * temporal_weight
- UnifiedRetrievalFabric:
  + Cung cấp cổng truy xuất tri thức lâm sàng đa miền tập trung.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("UnifiedRetrievalFabric")

ClinicalDomainType = Literal["doctor", "pharmacist", "nurse", "shared"]


class CanonicalRetrievedChunk(BaseModel):
    """Cấu trúc dữ liệu đoạn tri thức chuẩn hóa đa miền (Canonical Retrieved Chunk)."""
    chunk_id: str
    content: str
    domain: ClinicalDomainType
    source_id: str
    guideline_title: str = ""
    year: int = 2026
    score: float = 1.0
    temporal_weight: float = 1.0
    effective_score: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class UnifiedRetrievalFabric:
    """Cổng điều phối truy xuất tri thức lâm sàng tập trung toàn hệ thống."""

    CURRENT_YEAR = 2026

    def __init__(self):
        self._registered_knowledge_sources: Dict[str, Dict[str, Any]] = self._init_sources()

    def _init_sources(self) -> Dict[str, Dict[str, Any]]:
        """Đăng ký các nguồn tài liệu y văn chuẩn của Bộ Y tế và Quốc tế."""
        return {
            "src-by-cap-2020": {
                "title": "Quyết định 4815/QĐ-BYT: Hướng dẫn chẩn đoán và điều trị Viêm phổi mắc phải cộng đồng",
                "domain": "doctor",
                "year": 2020,
            },
            "src-by-ams-2020": {
                "title": "Quyết định 5631/QĐ-BYT: Hướng dẫn thực hiện quản lý sử dụng kháng sinh trong bệnh viện",
                "domain": "pharmacist",
                "year": 2020,
            },
            "src-vn-duoc-thu-2022": {
                "title": "Dược thư Quốc gia Việt Nam lần xuất bản thứ ba",
                "domain": "pharmacist",
                "year": 2022,
            },
            "src-nurse-cp03": {
                "title": "Quy trình Kỹ thuật Điều dưỡng Bệnh viện (CP03 - Bộ Y tế)",
                "domain": "nurse",
                "year": 2024,
            },
            "src-byt-inpatient-pathways-2026": {
                "title": "Phác đồ Mẫu 49 Bệnh lý Lâm sàng & Cấp cứu Nội trú Bộ Y tế 2026",
                "domain": "doctor",
                "year": 2026,
            },
            "src-rcp-news2-2017": {
                "title": "National Early Warning Score (NEWS) 2 - Royal College of Physicians",
                "domain": "shared",
                "year": 2017,
            },
        }

    def compute_temporal_weight(self, source_year: int) -> float:
        """
        Tính toán hệ số bồi hoàn trôi dạt thời gian (Temporal Drift Compensation).
        Tài liệu từ 2024-2026: Trọng số 1.0 (chuẩn hiện hành)
        Tài liệu từ 2020-2023: Trọng số 0.90
        Tài liệu từ 2015-2019: Trọng số 0.80
        Tài liệu < 2015: Trọng số 0.70
        """
        age = self.CURRENT_YEAR - source_year
        if age <= 2:
            return 1.0
        elif age <= 6:
            return 0.90
        elif age <= 10:
            return 0.80
        return 0.70

    def wrap_chunk(
        self,
        chunk_id: str,
        content: str,
        source_id: str,
        domain: ClinicalDomainType,
        score: float = 1.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CanonicalRetrievedChunk:
        """Đóng gói một đoạn văn bản thô thành CanonicalRetrievedChunk có tính Temporal Weight."""
        src_info = self._registered_knowledge_sources.get(source_id, {})
        year = src_info.get("year", 2024)
        title = src_info.get("title", source_id)
        t_weight = self.compute_temporal_weight(year)
        eff_score = round(score * t_weight, 4)

        return CanonicalRetrievedChunk(
            chunk_id=chunk_id,
            content=content,
            domain=domain,
            source_id=source_id,
            guideline_title=title,
            year=year,
            score=round(score, 4),
            temporal_weight=t_weight,
            effective_score=eff_score,
            metadata=metadata or {},
        )

    def rank_and_deduplicate(
        self,
        chunks: List[CanonicalRetrievedChunk],
        top_k: int = 5,
        min_effective_score: float = 0.20,
    ) -> List[CanonicalRetrievedChunk]:
        """Lọc trùng, lọc ngưỡng điểm hiệu dụng và sắp xếp giảm dần theo effective_score."""
        seen_ids = set()
        valid_chunks: List[CanonicalRetrievedChunk] = []

        for c in chunks:
            if c.chunk_id in seen_ids:
                continue
            if c.effective_score < min_effective_score:
                continue
            seen_ids.add(c.chunk_id)
            valid_chunks.append(c)

        valid_chunks.sort(key=lambda x: x.effective_score, reverse=True)
        return valid_chunks[:top_k]


# Global singleton instance
unified_retrieval_fabric = UnifiedRetrievalFabric()

