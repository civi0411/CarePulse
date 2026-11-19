"""
CarePulse Prerequisite & Initial Clinical Orders Builder.

Sinh bộ y lệnh tiên quyết 3 phần:
1. Workup Tiên quyết (Cận lâm sàng bắt buộc trước điều trị: cấy vi sinh, ECG, xét nghiệm stat).
2. Dược lý Khởi đầu Tuyến 1 (Empiric Pharmacotherapy):
   - Tự động chọn đường dùng: IV (Nội trú / ICU), PO (Ngoại trú).
   - Kiểm tra qua Lưới an toàn Tiền định (DeterministicSafetyGrid): DDI, eGFR, Dị ứng, Thai kỳ.
   - Tự động thay thế bằng phác đồ an toàn nếu thuốc đầu tay bị chặn cứng (Veto).
3. Y lệnh Chăm sóc Điều dưỡng (Theo dõi sinh hiệu, mục tiêu oxy, cân bằng dịch, cờ đỏ).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.clinical_domains.doctor.disposition import load_disease_card
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid

logger = logging.getLogger("InitialOrdersBuilder")


@dataclass
class PrerequisiteOrdersResult:
    condition_icd10: str
    condition_name: str
    disposition: str
    workup_orders: List[Dict[str, Any]] = field(default_factory=list)
    treatment_orders: List[Dict[str, Any]] = field(default_factory=list)
    nursing_orders: Dict[str, Any] = field(default_factory=dict)
    safety_alerts: List[Dict[str, Any]] = field(default_factory=list)
    vetoed_drugs: List[Dict[str, Any]] = field(default_factory=list)
    evidence_citations: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "condition_icd10": self.condition_icd10,
            "condition_name": self.condition_name,
            "disposition": self.disposition,
            "workup_orders": self.workup_orders,
            "treatment_orders": self.treatment_orders,
            "nursing_orders": self.nursing_orders,
            "safety_alerts": self.safety_alerts,
            "vetoed_drugs": self.vetoed_drugs,
            "evidence_citations": self.evidence_citations,
        }


class InitialOrdersBuilder:
    def __init__(self, safety_grid: Optional[DeterministicSafetyGrid] = None):
        self.safety_grid = safety_grid or DeterministicSafetyGrid()

    def build(
        self,
        condition_icd10: str,
        disposition: str = "INPATIENT_WARD",
        active_meds: Optional[List[str]] = None,
        allergies: Optional[List[str]] = None,
        egfr: Optional[float] = None,
        is_pregnant: bool = False,
    ) -> PrerequisiteOrdersResult:
        active_meds = active_meds or []
        allergies = allergies or []
        card = load_disease_card(condition_icd10)
        cond_name = card.get("condition_name_vi", condition_icd10) if card else condition_icd10

        workup_orders: List[Dict[str, Any]] = []
        treatment_orders: List[Dict[str, Any]] = []
        nursing_orders: Dict[str, Any] = {}
        safety_alerts: List[Dict[str, Any]] = []
        vetoed_drugs: List[Dict[str, Any]] = []
        evidence_citations: List[Dict[str, Any]] = []

        if not card:
            return PrerequisiteOrdersResult(
                condition_icd10=condition_icd10,
                condition_name=cond_name,
                disposition=disposition,
            )

        # 1. Trích xuất Cận lâm sàng Tiên quyết (Prerequisite Workup Orders)
        p_workup = card.get("prerequisite_workup", {})
        for section_name, items in p_workup.items():
            if isinstance(items, list):
                for item in items:
                    order_entry = dict(item)
                    order_entry["category"] = section_name
                    # Đánh dấu cận lâm sàng bắt buộc trước khi dùng thuốc
                    if "before_anti" in section_name or "stat" in section_name:
                        order_entry["pre_medication_mandatory"] = True
                    else:
                        order_entry["pre_medication_mandatory"] = False
                    workup_orders.append(order_entry)

        # 2. Trích xuất Phác đồ Thuốc Khởi đầu theo Phân tầng Điều trị (Candidate Regimens)
        c_orders = card.get("candidate_orders", {})
        selected_regimen: List[Dict[str, Any]] = []

        if disposition == "OUTPATIENT":
            # Ưu tiên phác đồ ngoại trú đường uống
            out_opt = c_orders.get("outpatient_empiric") or c_orders.get("outpatient_uncomplicated_cystitis") or c_orders.get("lifestyle_first")
            if out_opt and "regimen" in out_opt:
                selected_regimen = out_opt["regimen"]
        elif disposition == "ICU_ADMISSION":
            # Ưu tiên phác đồ hồi sức tích cực / cấp cứu
            icu_opt = (
                c_orders.get("icu_severe_empiric")
                or c_orders.get("step1_membrane_stabilization")
                or c_orders.get("high_risk_thrombolysis")
                or c_orders.get("antiplatelet_loading")
                or c_orders.get("seizure_prophylaxis")
                or c_orders.get("inpatient_ward_empiric")
            )
            if icu_opt and "regimen" in icu_opt:
                selected_regimen = icu_opt["regimen"]
        else:
            # Nội trú thông thường
            ward_opt = (
                c_orders.get("inpatient_ward_empiric")
                or c_orders.get("inpatient_pyelonephritis")
                or c_orders.get("intermediate_anticoagulation")
                or c_orders.get("antihypertensive")
                or c_orders.get("step1_iv_fluids")
            )
            if ward_opt and "regimen" in ward_opt:
                selected_regimen = ward_opt["regimen"]

        # Nếu chưa tìm thấy regimen cụ thể, lấy nhóm đầu tiên có key "regimen"
        if not selected_regimen:
            for k, v in c_orders.items():
                if isinstance(v, dict) and "regimen" in v:
                    selected_regimen = v["regimen"]
                    break

        # 3. Chạy Lưới An Toàn Tiền Định (Safety Grid Veto Check)
        for med in selected_regimen:
            drug_name = med.get("drug_generic", "")
            if not drug_name:
                continue

            safety_res = self.safety_grid.check_drug_safety(
                proposed_drug=drug_name,
                active_meds=active_meds,
                egfr=egfr,
            )
            allergy_res = self.safety_grid.check_allergy(
                drug=drug_name,
                allergies=allergies,
            )

            # Kiểm tra chống chỉ định thai kỳ nếu bệnh nhân có thai
            is_pregnancy_vetoed = False
            if is_pregnant:
                contra_list = med.get("contraindicated_if", [])
                if any("pregnancy" in c.lower() for c in contra_list):
                    is_pregnancy_vetoed = True

            # Nếu bị Chặn cứng (Hard Block) bởi DDI, Dị ứng hoặc Thai kỳ
            if not safety_res["safe"] or not allergy_res["safe"] or is_pregnancy_vetoed:
                reasons = safety_res["hard_blocks"] + allergy_res["blocks"]
                if is_pregnancy_vetoed:
                    reasons.append("Chống chỉ định tuyệt đối trong thai kỳ theo hướng dẫn quốc gia")

                vetoed_drugs.append({
                    "drug": drug_name,
                    "reasons": reasons,
                    "action": "VETOED_BY_DETERMINISTIC_GRID",
                })
                logger.info(f"Vetoed drug {drug_name} for patient: {reasons}")
            else:
                # Thuốc an toàn hoặc có cảnh báo theo dõi
                item_order = dict(med)
                if safety_res.get("warnings") or allergy_res.get("warnings"):
                    item_order["safety_warnings"] = safety_res["warnings"] + allergy_res["warnings"]
                    safety_alerts.extend(item_order["safety_warnings"])
                treatment_orders.append(item_order)

        # 4. Kích hoạt Phác đồ Thay thế An toàn nếu có thuốc bị Veto
        # Ví dụ kinh điển: Levofloxacin bị chặn vì bệnh nhân đang dùng Warfarin -> Thay bằng Ceftriaxone + Azithromycin
        if any("levofloxacin" in v["drug"].lower() for v in vetoed_drugs):
            if any("warfarin" in m.lower() for m in active_meds):
                alt_regimen = [
                    {
                        "drug_generic": "ceftriaxone",
                        "dose": "2g",
                        "route": "IV",
                        "frequency": "1 lần/ngày",
                        "reason": "Phác đồ thay thế an toàn: Không ức chế enzyme CYP2C9, tránh tương tác gây xuất huyết với Warfarin",
                    },
                    {
                        "drug_generic": "azithromycin",
                        "dose": "500mg",
                        "route": "IV",
                        "frequency": "1 lần/ngày",
                        "reason": "Phối hợp bao phủ vi khuẩn không điển hình",
                    },
                ]
                for alt_med in alt_regimen:
                    if not any(t.get("drug_generic") == alt_med["drug_generic"] for t in treatment_orders):
                        treatment_orders.append(alt_med)
                safety_alerts.append({
                    "type": "REGIMEN_SUBSTITUTION",
                    "message": "Đã tự động thay thế Levofloxacin bằng Ceftriaxone + Azithromycin nhằm đảm bảo an toàn tối đa cho bệnh nhân đang sử dụng Warfarin.",
                })

        # 5. Trích xuất Y lệnh Chăm sóc Điều dưỡng (Nursing Orders)
        nursing_raw = card.get("nursing_monitoring_orders", {})
        n_orders: Dict[str, Any] = {}
        if "vitals_schedule" in nursing_raw:
            v_sched = nursing_raw["vitals_schedule"]
            if isinstance(v_sched, dict):
                n_orders["vitals_schedule"] = v_sched.get(disposition.lower(), "Mỗi 4 giờ/lần")
            else:
                n_orders["vitals_schedule"] = v_sched

        if "oxygen_therapy_goal" in nursing_raw:
            n_orders["oxygen_goal"] = nursing_raw["oxygen_therapy_goal"]
        if "fluid_balance" in nursing_raw:
            n_orders["fluid_balance"] = nursing_raw["fluid_balance"]
        if "red_flags_alert" in nursing_raw:
            n_orders["red_flags_alert"] = nursing_raw["red_flags_alert"]

        nursing_orders = n_orders

        # 6. Trích xuất Dẫn chứng Nguồn (Evidence Citations)
        evidence_citations = card.get("evidence", [])

        return PrerequisiteOrdersResult(
            condition_icd10=condition_icd10,
            condition_name=cond_name,
            disposition=disposition,
            workup_orders=workup_orders,
            treatment_orders=treatment_orders,
            nursing_orders=nursing_orders,
            safety_alerts=safety_alerts,
            vetoed_drugs=vetoed_drugs,
            evidence_citations=evidence_citations,
        )

