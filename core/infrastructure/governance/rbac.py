"""
Provenance & Role-Based Access Control (RBAC).
"""
from typing import List, Dict, Any

class ProvenanceTracker:
    @staticmethod
    def create_provenance(agent_id: str, model: str, prompt_version: str, source_ids: List[str]) -> Dict[str, Any]:
        return {
            "agent_id": agent_id,
            "model": model,
            "prompt_version": prompt_version,
            "source_ids": source_ids,
            "verified": len(source_ids) > 0
        }

ROLE_PERMISSIONS = {
    "attending_physician": ["diagnosis.accept", "treatment.approve", "discharge.sign", "orders.create"],
    "clinical_pharmacist": ["treatment.approve", "pharmacy.intervene", "orders.review"],
    "charge_nurse": ["treatment.approve", "morning_round.confirm", "task.execute", "vitals.record"],
    "lab_tech": ["observation.upload", "lab.release"],
    "system": ["*"]
}

# Vai đã ký trong token (Principal.role) → các vùng tri thức được đọc (BaseKnowledgeRetriever.domain_scope).
# Điều dưỡng không đọc kho dược (liều, tương tác): hỏi bác sĩ hoặc Dược lâm sàng. Vai lạ → không đọc gì (fail closed).
ROLE_KNOWLEDGE_SCOPES: Dict[str, frozenset] = {
    "nurse": frozenset({"nurse", "all"}),
    "doctor_order": frozenset({"doctor", "pharmacist", "all"}),
    "doctor_drug": frozenset({"pharmacist", "all"}),
    "supervisor": frozenset({"doctor", "pharmacist", "nurse", "nursing", "all"}),
}


def knowledge_scopes(role: str | None) -> frozenset:
    return ROLE_KNOWLEDGE_SCOPES.get(role or "", frozenset())


def check_permission(role: str, action: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, [])
    return "*" in perms or action in perms

