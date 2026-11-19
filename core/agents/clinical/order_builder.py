"""
CarePlan & Order Generation Agent (Stage 3 - GATE_4).
Soạn thảo y lệnh thuốc điều trị theo phác đồ hướng dẫn và thẩm định an toàn dược
(DDI, chỉnh liều eGFR, nguy cơ dị ứng chéo) qua DeterministicSafetyGrid.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Dict, Any
import yaml

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.clinical_domains.doctor.disposition import load_disease_card
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder


def _load_cap_orders_from_pathway(day: int) -> List[Dict[str, Any]]:
    """Nạp y lệnh phác đồ chuẩn từ knowledge/doctor/cap_clinical_pathway.yaml."""
    root = Path(__file__).resolve().parents[3]
    pw_file = root / "knowledge" / "doctor" / "cap_clinical_pathway.yaml"
    if pw_file.exists():
        try:
            with open(pw_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                for d in data.get("days", []):
                    if d.get("day") == day:
                        return d.get("recommended_orders", [])
        except Exception:
            pass
    return []


class OrderBuilderAgent(BaseClinicalAgent):
    """Agent Soạn thảo Y lệnh & Thẩm định Dược Lâm Sàng (Giai đoạn 3 - GATE_4)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("therapeutic.order_builder") or AgentSpec(
            agent_id="therapeutic.order_builder",
            display_name="CarePlan & Order Generation Agent",
            owner="member_a",
            version="1.0.0",
            risk_tier="high"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        orders = list(context.proposed_orders)
        day = context.treatment_day
        diag_code = (context.confirmed_diagnosis or "").upper()

        # Nếu chưa có y lệnh đề xuất, nạp phác đồ chuẩn theo chẩn đoán xác nhận
        if not orders:
            if "J18" in diag_code or "VIÊM PHỔI" in (context.diagnosis_title or "").upper() or not diag_code:
                raw_orders = _load_cap_orders_from_pathway(day)
                has_afib = (
                    "I48" in diag_code
                    or any("warfarin" in m.lower() for m in context.active_medications)
                    or any("rung nhĩ" in (getattr(d, "title", "") or "").lower() or getattr(d, "icd10", "") == "I48" for d in context.diagnoses)
                    or "rung nhĩ" in (context.chief_complaint or "").lower()
                )
                if raw_orders:
                    orders = []
                    for ro in raw_orders:
                        dname = ro.get("drug_name", "")
                        if "warfarin" in dname.lower() and not has_afib:
                            continue
                        orders.append({
                            "thuoc": dname,
                            "lieu": ro.get("dosage", ""),
                            "duong_dung": ro.get("route", ""),
                            "tan_suat": ro.get("frequency", ""),
                            "ly_do": ro.get("reason", "")
                        })
                else:
                    # Fallback an toàn nếu chưa nạp được YAML
                    if day == 1:
                        orders = [
                            {"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Kháng sinh tĩnh mạch kinh nghiệm diệt phế cầu"},
                            {"thuoc": "Azithromycin 500mg IV", "lieu": "500mg", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Kháng sinh Macrolide bao phủ vi khuẩn không điển hình"},
                            {"thuoc": "Natri Clorid 0.9% 500ml", "lieu": "500ml", "duong_dung": "IV", "toc_do_truyen": "40 giọt/phút", "ly_do": "Bù dịch đẳng trương do sốt cao"}
                        ]
                        if has_afib:
                            orders.append({"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "PO", "tan_suat": "1 viên uống 18:00", "ly_do": "Duy trì chống đông Rung nhĩ"})
                    else:
                        orders = [
                            {"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Duy trì kháng sinh tĩnh mạch"}
                        ]
                        if has_afib:
                            orders.append({"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "PO", "tan_suat": "1 viên uống 18:00", "ly_do": "Duy trì chống đông"})
            else:
                card = load_disease_card(diag_code)
                if card:
                    builder = InitialOrdersBuilder(safety_grid=self.safety_grid)
                    disp = "INPATIENT_WARD" if (getattr(context, "encounter_type", "") or "").upper() == "INPATIENT" else "OUTPATIENT"
                    initial_res = builder.build(
                        condition_icd10=diag_code,
                        disposition=disp,
                        active_meds=context.active_medications,
                        allergies=context.allergies,
                        egfr=context.lab_results.get("egfr", 60.0),
                    )
                    orders = []
                    for to in initial_res.treatment_orders:
                        orders.append({
                            "thuoc": to.get("drug_generic", ""),
                            "lieu": to.get("dose", ""),
                            "duong_dung": to.get("route", ""),
                            "tan_suat": to.get("frequency", ""),
                            "ly_do": to.get("reason", f"Phác đồ khởi đầu theo khuyến cáo cho {card.get('condition_name_vi', diag_code)}")
                        })
                else:
                    # Bất biến số 7: Safe Mode Fallback cho mã bệnh chưa có guideline được duyệt
                    return AgentResult(
                        agent_id=self.agent_id,
                        status="degraded",
                        warnings=[f"Chưa có phác đồ điều trị được phê duyệt cho mã bệnh '{diag_code}'. Bác sĩ cần chỉ định y lệnh thủ công."],
                        provenance={"source_ids": ["src-moh-general"], "model": self.spec.model},
                        human_review_required=True
                    )

        hard_blocks = []
        warnings = []
        safety_audit_trail = []

        # Kiểm tra an toàn từng thuốc với Safety Grid (DDI, eGFR, Dị ứng)
        egfr = context.lab_results.get("egfr", 48.0)
        active_meds = context.active_medications

        for o in orders:
            drug_name = o.get("thuoc") or o.get("drug_name") or ""
            # 1. Kiểm tra DDI & eGFR
            check_drug = self.safety_grid.check_drug_safety(
                proposed_drug=drug_name,
                active_meds=active_meds,
                egfr=egfr
            )
            for hb in check_drug.get("hard_blocks", []):
                hard_blocks.append(f"CẤM KÊ ĐƠN: {hb.get('drug_pair')} - {hb.get('mechanism')}")
            for w in check_drug.get("warnings", []):
                warnings.append(f"CẢNH BÁO DƯỢC: {w.get('type')} - {w.get('action', w.get('mechanism', ''))}")

            # 2. Kiểm tra dị ứng chéo
            check_allergy = self.safety_grid.check_allergy(drug=drug_name, allergies=context.allergies)
            for b in check_allergy.get("blocks", []):
                hard_blocks.append(f"DỊ ỨNG TRỰC TIẾP: {b.get('drug')} trùng tiền sử dị ứng {b.get('allergy')}")
            for w in check_allergy.get("warnings", []):
                warnings.append(f"CẢNH BÁO DỊ ỨNG CHÉO ({int(w.get('risk_percentage', 0)*100)}%): {w.get('drug')} với {w.get('allergy')} - {w.get('nursing_task')}")

            safety_audit_trail.append({
                "drug": drug_name,
                "is_safe": len(check_drug.get("hard_blocks", [])) == 0 and len(check_allergy.get("blocks", [])) == 0,
                "safety_details": check_drug
            })

        status = "blocked" if hard_blocks else ("warning" if warnings else "ok")
        return AgentResult(
            agent_id=self.agent_id,
            status=status,
            data={
                "treatment_day": day,
                "recommended_orders": orders,
                "safety_audit_trail": safety_audit_trail,
                "requires_gate": "GATE_4"
            },
            provenance={
                "source_ids": ["src-by-cap-2020", "src-drug-ddi-warfarin", "src-by-tt23-2011"],
                "confidence": 0.95,
                "model": self.spec.model
            },
            warnings=warnings,
            hard_blocks=hard_blocks,
            human_review_required=True
        )

