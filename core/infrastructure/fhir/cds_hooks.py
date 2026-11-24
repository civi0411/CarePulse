"""
HL7 CDS Hooks 2.0 Service for CarePulse.
Cung cấp chuẩn tích hợp với hệ thống EHR/HIS (như Epic, Cerner, Vinmec HIS)
qua 2 endpoints chuẩn:
- Discovery: GET /cds-services
- Hook Execution: POST /cds-services/carepulse-order-select
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid

logger = logging.getLogger("CDSHooksService")


class CDSHooksService:
    """Dịch vụ hỗ trợ quyết định lâm sàng thời gian thực (CDS Hooks 2.0)."""

    def __init__(self, safety_grid: Optional[DeterministicSafetyGrid] = None):
        self.safety_grid = safety_grid or DeterministicSafetyGrid()

    def discovery(self) -> Dict[str, Any]:
        """Khai báo dịch vụ CDS Hooks theo đặc tả HL7."""
        return {
            "services": [
                {
                    "hook": "order-select",
                    "title": "CarePulse Deterministic Medication Safety Grid",
                    "description": "Kiểm tra an toàn tương tác thuốc, chỉnh liều suy thận theo eGFR và chống chỉ định thời gian thực (<100ms).",
                    "id": "carepulse-order-select",
                    "prefetch": {
                        "patient": "Patient/{{context.patientId}}",
                        "activeMedications": "MedicationRequest?patient={{context.patientId}}&status=active",
                    },
                }
            ]
        }

    def handle_order_select(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Xử lý sự kiện order-select khi bác sĩ chọn thuốc trên EHR."""
        context = request.get("context", {})
        prefetch = request.get("prefetch", {})

        # 1. Trích xuất danh sách thuốc đang kê (draft orders)
        candidate_drugs: List[str] = []
        draft_orders = context.get("draftOrders", {})
        if isinstance(draft_orders, dict) and "entry" in draft_orders:
            for entry in draft_orders.get("entry", []):
                res = entry.get("resource", {})
                dname = res.get("medicationCodeableConcept", {}).get("text")
                if dname:
                    candidate_drugs.append(dname)
        elif "selections" in context and isinstance(context["selections"], list):
            for s in context["selections"]:
                clean_s = s.split("/")[-1].replace("draft-", "").replace("-", " ")
                candidate_drugs.append(clean_s)

        # 2. Trích xuất thuốc đang dùng (active medications) từ prefetch
        active_meds: List[str] = []
        raw_actives = prefetch.get("activeMedications", [])
        if isinstance(raw_actives, list):
            for am in raw_actives:
                if isinstance(am, str):
                    active_meds.append(am)
                elif isinstance(am, dict) and "medicationCodeableConcept" in am:
                    active_meds.append(am["medicationCodeableConcept"].get("text", ""))
                elif isinstance(am, dict) and "resource" in am:
                    active_meds.append(am["resource"].get("medicationCodeableConcept", {}).get("text", ""))

        # 3. Trích xuất eGFR từ prefetch hoặc labs
        egfr = None
        if "eGFR" in prefetch:
            try:
                egfr = float(prefetch["eGFR"])
            except (ValueError, TypeError):
                pass
        elif "patient" in prefetch and isinstance(prefetch["patient"], dict):
            for ext in prefetch["patient"].get("extension", []):
                if "egfr" in ext.get("url", "").lower():
                    egfr = float(ext.get("valueDecimal", 0.0))

        # 4. Chạy kiểm tra an toàn tiền định (DeterministicSafetyGrid)
        cards: List[Dict[str, Any]] = []
        for drug in candidate_drugs:
            safety_res = self.safety_grid.check_drug_safety(
                proposed_drug=drug,
                active_meds=active_meds,
                egfr=egfr,
            )

            # Hard blocks -> Critical cards
            for hb in safety_res.get("hard_blocks", []):
                msg = hb.get("message", "Vi phạm quy tắc an toàn thuốc")
                card = {
                    "summary": f"CHỐNG CHỈ ĐỊNH AN TOÀN: {msg}",
                    "indicator": "critical",
                    "source": {
                        "label": "CarePulse Clinical Safety Grid",
                        "url": "https://carepulse.local/safety/guidelines",
                    },
                    "detail": hb.get("rationale") or msg,
                    "suggestions": [],
                }
                if "meloxicam" in drug.lower() or "nsaid" in drug.lower():
                    card["suggestions"].append({
                        "label": "Thay bằng Paracetamol 500mg (an toàn cho thận)",
                        "actions": [
                            {
                                "type": "create",
                                "description": "Kê Paracetamol 500mg uống thay thế",
                                "resource": {
                                    "resourceType": "MedicationRequest",
                                    "medicationCodeableConcept": {"text": "Paracetamol 500mg PO"},
                                },
                            }
                        ],
                    })
                cards.append(card)

            # Warnings -> Warning cards
            for w in safety_res.get("warnings", []):
                msg = w.get("message", "Tương tác thuốc cần theo dõi")
                cards.append({
                    "summary": f"CẢNH BÁO AN TOÀN DÙNG THUỐC: {msg}",
                    "indicator": "warning",
                    "source": {
                        "label": "CarePulse Drug Interaction Service",
                        "url": "https://carepulse.local/safety/interactions",
                    },
                    "detail": w.get("rationale") or msg,
                })

        return {"cards": cards}


cds_hooks_service = CDSHooksService()
