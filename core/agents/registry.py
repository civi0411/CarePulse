"""
Dynamic Agent Registry for Scalable Clinical Multi-Agent Architecture.
"""
import logging
from pathlib import Path
from typing import Literal
import yaml

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class AgentSpec(BaseModel):
    agent_id: str                   # Ví dụ: "diagnostic.ddx"
    display_name: str               # "Differential Diagnosis Agent"
    owner: str                      # "team-diagnostic-lead"
    version: str                    # "1.0.0"
    risk_tier: Literal["low", "medium", "high"] = "medium"
    model: str = "gemini-1.5-pro"
    prompt_version: str = "v1"
    description: str | None = None

class AgentRegistry:
    def __init__(self):
        self._agents: dict[str, AgentSpec] = {}

    def register(self, spec: AgentSpec):
        self._agents[spec.agent_id] = spec

    def get(self, agent_id: str) -> AgentSpec | None:
        return self._agents.get(agent_id)

    def list_all(self) -> dict[str, AgentSpec]:
        return self._agents

def _load_agent_specs() -> list[AgentSpec]:
    """Tải cấu hình agent từ config/agents.yaml."""
    config_file = Path(__file__).resolve().parents[2] / "config" / "agents.yaml"
    if config_file.exists():
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                return [AgentSpec(**item) for item in data.get("agents", [])]
        except Exception as e:
            logger.debug("Failed loading agent specs: %s", e)
    return []


agent_registry = AgentRegistry()

# Nạp các agent từ config/agents.yaml hoặc dùng cấu hình mặc định
_specs = _load_agent_specs()
if _specs:
    for spec in _specs:
        agent_registry.register(spec)
else:
    # Đăng ký các agent mặc định cho 5 Giai đoạn lâm sàng
    agent_registry.register(AgentSpec(
        agent_id="diagnostic.ddx",
        display_name="Differential Diagnosis Agent",
        owner="lead",
        version="1.0.0",
        risk_tier="high"
    ))
    agent_registry.register(AgentSpec(
        agent_id="therapeutic.order_builder",
        display_name="CarePlan & Order Generation Agent",
        owner="member_a",
        version="1.0.0",
        risk_tier="high"
    ))
    agent_registry.register(AgentSpec(
        agent_id="therapeutic.nursing_planner",
        display_name="Hourly Nursing Schedule Agent",
        owner="member_b",
        version="1.0.0",
        risk_tier="medium"
    ))
    agent_registry.register(AgentSpec(
        agent_id="monitoring.delta_analyzer",
        display_name="Daily Delta Monitoring Agent",
        owner="lead",
        version="1.0.0",
        risk_tier="medium"
    ))
    agent_registry.register(AgentSpec(
        agent_id="discharge.summary_synthesizer",
        display_name="Discharge Summary Synthesizer",
        owner="lead",
        version="1.0.0",
        risk_tier="medium"
    ))
    agent_registry.register(AgentSpec(
        agent_id="nurse.procedure_assistant",
        display_name="Nurse Procedure Assistant Agent",
        owner="nurse_lead",
        version="1.0.0",
        risk_tier="low"
    ))
    agent_registry.register(AgentSpec(
        agent_id="pharmacist.safety_consultant",
        display_name="Clinical Pharmacist Safety Consultant Agent",
        owner="pharma_lead",
        version="1.0.0",
        risk_tier="high"
    ))
    agent_registry.register(AgentSpec(
        agent_id="nurse.care_note_drafter",
        display_name="Nursing Care Note Drafter Agent",
        owner="nurse_lead",
        version="1.0.0",
        risk_tier="medium",
        description="Soạn thảo Phiếu chăm sóc điều dưỡng Mẫu số 09/BV-01 qua CP03 Hybrid RAG"
    ))



