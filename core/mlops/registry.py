"""
MLOps: Model Registry and Continuous Evaluation Harness.
"""
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

class ModelEntry(BaseModel):
    agent_id: str
    version: str
    model: str
    prompt_version: str
    eval_metrics: Dict[str, float] = {}
    deployed_at: datetime = datetime.now(timezone.utc)
    intended_use: str = "Hỗ trợ quyết định lâm sàng nội trú"
    contraindications: List[str] = ["Không dùng thay thế bác sĩ", "Không dùng khi mất mạng nội bộ"]

class ModelRegistry:
    def __init__(self):
        self._registry: Dict[str, ModelEntry] = {}

    def register_model(self, entry: ModelEntry):
        self._registry[f"{entry.agent_id}:{entry.version}"] = entry

    def get_model(self, agent_id: str, version: str) -> Optional[ModelEntry]:
        return self._registry.get(f"{agent_id}:{version}")

model_registry = ModelRegistry()

