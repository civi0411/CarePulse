"""
OOP Interfaces & Registry cho 5 Block Cận lâm sàng (UnifiedParaclinicalDTO).
Mỗi Block là một module độc lập cài đặt ICLSBlockBuilder, đăng ký vào CLSBlockRegistry.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field


class CLSBlockSummary(BaseModel):
    """DTO hiển thị tóm tắt một Block Cận lâm sàng (Tầng Application/Presentation)."""
    block_id: Literal["lis_core", "microbiology", "imaging", "functional_endoscopy", "bedside"]
    title_vi: str
    item_count: int = 0
    abnormal_count: int = 0
    has_data: bool = False
    ai_highlights: List[str] = Field(default_factory=list)


class UnifiedParaclinicalDTO(BaseModel):
    """DTO hiển thị 5 Block Cận lâm sàng thống nhất cho UI (tách khỏi Pure Domain)."""
    blocks: List[CLSBlockSummary] = Field(default_factory=list)
    lis_core: List[Dict[str, Any]] = Field(default_factory=list)
    microbiology: List[Dict[str, Any]] = Field(default_factory=list)
    imaging: List[Dict[str, Any]] = Field(default_factory=list)
    functional_endoscopy: List[Dict[str, Any]] = Field(default_factory=list)
    bedside: List[Dict[str, Any]] = Field(default_factory=list)


@dataclass(frozen=True)
class CLSBlockContext:
    """Ngữ cảnh đầu vào bất biến truyền vào từng CLS Block Builder."""

    enriched_labs: List[Dict[str, Any]] = field(default_factory=list)
    diag_reports: List[Dict[str, Any]] = field(default_factory=list)
    micro_ast: List[Dict[str, Any]] = field(default_factory=list)
    bedside_devices: List[Dict[str, Any]] = field(default_factory=list)
    vitals: Dict[str, Any] = field(default_factory=dict)
    panel_results: List[Dict[str, Any]] = field(default_factory=list)
    aki_alert: Optional[Dict[str, Any]] = None
    active_meds: List[str] = field(default_factory=list)


class ICLSBlockBuilder(ABC):
    """Giao diện chuẩn cho từng phân hệ CLS bệnh viện."""

    block_id: str
    title_vi: str

    @abstractmethod
    def build(self, ctx: CLSBlockContext) -> Tuple[CLSBlockSummary, List[Dict[str, Any]]]:
        """Xây dựng tóm tắt Block và danh sách phần tử đã gắn phán đoán AI."""


class CLSBlockRegistry:
    """Registry quản lý và chạy toàn bộ 5 Block CLS theo thứ tự chuẩn."""

    def __init__(self) -> None:
        self._builders: List[ICLSBlockBuilder] = []

    def register(self, builder: ICLSBlockBuilder) -> "CLSBlockRegistry":
        self._builders.append(builder)
        return self

    def build_dto(self, ctx: CLSBlockContext) -> Dict[str, Any]:
        summaries: List[CLSBlockSummary] = []
        payload: Dict[str, List[Dict[str, Any]]] = {}
        for builder in self._builders:
            summary, items = builder.build(ctx)
            summaries.append(summary)
            payload[builder.block_id] = items

        return UnifiedParaclinicalDTO(
            blocks=summaries,
            lis_core=payload.get("lis_core", []),
            microbiology=payload.get("microbiology", []),
            imaging=payload.get("imaging", []),
            functional_endoscopy=payload.get("functional_endoscopy", []),
            bedside=payload.get("bedside", []),
        ).model_dump()

