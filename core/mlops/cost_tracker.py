"""
MLOps: Cost Tracking & Token Usage Monitor.
"""
from typing import Dict, Any, List
import logging

logger = logging.getLogger("CostTracker")

class CostTracker:
    def __init__(self):
        self._logs: List[Dict[str, Any]] = []

    def log(self, agent_id: str, model: str, input_tokens: int, output_tokens: int, encounter_id: str):
        # Ước tính chi phí trung bình (ví dụ Gemini 1.5 Flash: $0.075 / 1M input, $0.30 / 1M output)
        est_cost = (input_tokens * 0.075 + output_tokens * 0.30) / 1_000_000
        entry = {
            "agent_id": agent_id,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost_usd": est_cost,
            "encounter_id": encounter_id
        }
        self._logs.append(entry)
        logger.info(f"LLM Call Logged [{agent_id}]: {input_tokens}+{output_tokens} tokens (~${est_cost:.5f})")

cost_tracker = CostTracker()

