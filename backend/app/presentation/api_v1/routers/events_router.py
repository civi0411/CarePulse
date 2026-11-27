"""Events and Audit Log Router."""
from fastapi import APIRouter

from core.agents.clinical_facades import system_facade

router = APIRouter(prefix="/api/v1/events", tags=["7. Kiểm toán, Kiến trúc & Hỗ trợ Đặc biệt"])


@router.get("")
def get_events(aggregate_id: str | None = None, event_type: str | None = None):
    """Truy vấn Append-Only Event Store phục vụ kiểm thảo tử vong & thanh tra y tế."""
    events = system_facade.query_events(aggregate_id=aggregate_id, event_type=event_type)
    return {"total": len(events), "events": [e.model_dump() for e in events]}


system_router = APIRouter(prefix="/api/v1/system", tags=["7. Kiểm toán, Kiến trúc & Hỗ trợ Đặc biệt"])


@system_router.get("/architecture")
def system_architecture_planes():
    """Trả về trạng thái thực tế của Lõi Đi Viện 6 Mặt phẳng, Hỗ trợ Lâm sàng Đặc biệt và Nhánh R&D Lab."""
    return {
        "positioning": "Zero-Bottleneck Sidecar Clinical System of Intelligence (Artifact-First)",
        "operating_model": "two_lane",
        "planes": [
            "1_DATA_PLANE (Encounter + Bi-temporal DerivedTimeline)",
            "2_KNOWLEDGE_PLANE (KG Rules + QD5948 + DDInter + LOINC)",
            "3_DETERMINISTIC_REASONING (SafetyGrid 6-layer + Scoring + MAR 24h < 200ms)",
            "4_EVIDENCE_PLANE (Unified EvidenceBundle + CompositeHybridRetriever)",
            "5_GUARDED_LLM_PLANE (Async Lane-2 Airlock -> ClaimPlan -> Verifier V0-V6)",
            "6_HUMAN_GOVERNANCE_PLANE (Doctor + Nurse Workspaces + Async Pharmacist Queue + Audit)",
        ],
        "special_clinical_supports": {
            "stat_emergency_break_the_glass": "Cấp cứu khẩn (STAT) thực thi tức thì và tự động tạo phiếu hậu kiểm Dược sĩ.",
            "safety_grid_6_layers": [
                "Tương tác thuốc QĐ 5948/QĐ-BYT & DDInter 2.0",
                "Chỉnh liều suy thận eGFR / Cockcroft-Gault CrCl (QĐ 2147)",
                "Dị ứng chéo chuỗi nhánh R1 & SCAR (SJS/TEN/DRESS)",
                "Tương kỵ đường truyền tĩnh mạch (IV Y-Site, tuổi sơ sinh)",
                "An toàn thai kỳ & cho con bú (BYT / FDA / LactMed)",
                "Bảo vệ suy gan (giới hạn Paracetamol <= 2g/ngày)",
            ],
            "special_populations": [
                "Thai phụ (khóa CKD-EPI, cảnh báo tăng huyết áp thai kỳ & Creatinine >= 80 µmol/L)",
                "Cao tuổi đa bệnh nền (Triple Whammy, Pregabalin/Gabapentin 4 bậc thận)",
                "Bệnh nhân suy thận cấp/mạn & xơ gan",
            ],
            "cls_turn_engine_and_iv_to_po": "Tự động bắt KDIGO AKI surge, thiểu niệu Foley, QTc >= 500ms, thu hồi kết quả CLS và tiêu chuẩn xuống thang kháng sinh IV-to-PO.",
            "zero_phi_and_grounded_rag": "Zero-PHI Airlock, Patient-Conditioned GraphRAG (Subgraph <= 25 cạnh + Qdrant Hybrid RRF) và Verifier V0–V6.",
            "human_gates_and_tt32_audit": "4 Cổng Kiểm soát Con người (GATE_3/4/6/5), Append-Only Event Store và biểu mẫu Thông tư 32/2023/TT-BYT.",
        },
        "copilot_drawer": "Secondary Read-Only Contextual Drawer (/api/v1/chat)",
        "experimental_rd_lab": {
            "enabled": system_facade.is_experimental_rd_enabled(),
            "pilot_default": False,
        },
        "kill_switches": system_facade.get_kill_switches()["switches"],
    }

