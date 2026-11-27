"""
Base Clinical Agent Architecture (OOP Abstract Base Class & Pipeline Integration).
Cung cấp:
1. `ClinicalAgent` (Thin Agent ABC): Giao diện mỏng thuần túy theo chuẩn OOP System Design.
2. `BaseClinicalAgent`: Lớp tương thích ngược (Backward Compatibility Adapter),
   tự động ủy quyền qua `AgentPipeline` và `EncounterBlackboard`.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Optional

from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult, ClinicalContext
from core.agents.pipeline import default_pipeline
from core.agents.registry import AgentSpec
from core.domain.ports import DrugSafetyChecker, get_drug_safety_checker

logger = logging.getLogger("BaseClinicalAgent")


class ClinicalAgent(ABC):
    """Giao diện mỏng (Thin Agent ABC) cho toàn bộ Clinical Agents."""

    agent_id: str
    display_name: str
    risk_tier: str = "medium"

    @abstractmethod
    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        """Thực thi nghiệp vụ chuyên môn trên bảng đen Encounter."""
        pass


class BaseClinicalAgent(ClinicalAgent):
    """
    Adapter tương thích ngược kế thừa từ ClinicalAgent.
    Ủy quyền chu trình tiền kiểm, hậu kiểm và audit log cho AgentPipeline.
    """

    def __init__(self, spec: AgentSpec, safety_grid: Optional[DrugSafetyChecker] = None):
        self.spec = spec
        self.agent_id = spec.agent_id
        self.display_name = spec.display_name
        self.risk_tier = spec.risk_tier
        self.safety_grid = safety_grid or get_drug_safety_checker()

    @abstractmethod
    def execute(self, context: ClinicalContext) -> AgentResult:
        """Hàm thực thi nghiệp vụ lâm sàng kế thừa từ hệ thống cũ."""
        pass

    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        """Cầu nối giữa process(blackboard) và execute(context)."""
        context = blackboard.to_context()
        return self.execute(context)

    def run(self, context: ClinicalContext) -> AgentResult:
        """Template Method chạy chu trình an toàn qua default_pipeline."""
        blackboard = EncounterBlackboard.from_context(context)
        return default_pipeline.execute_agent(self, blackboard)
