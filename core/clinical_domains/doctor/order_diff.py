"""
Daily Order-Diff Engine (v4.1 — Reasoning Plane).
Động cơ so sánh & điều chỉnh y lệnh theo ngày điều trị (Day 2..N):
- 5 hành động chuẩn: CONTINUE, ADJUST_DOSE, DISCONTINUE, STEP_DOWN, ADD_NEW
- Tích hợp quy chuẩn quản lý kháng sinh QĐ 5631/QĐ-BYT (`antimicrobial_stewardship.yaml`)
- Nhận tín hiệu phản hồi Micro-Triage từ điều dưỡng (`oral_tolerance`, `fluid_balance`)
- Kết hợp kiểm tra an toàn thận eGFR và kháng sinh đồ AST (CLSI)
Mọi đề xuất đều mang `fact_id`, `evidence`, `confidence_level`.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
import yaml
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

from core.domain.encounter import Encounter
from core.domain.ports import get_drug_safety_checker
from core.domain.timeline import DerivedTimeline


OrderDiffActionType = Literal["CONTINUE", "ADJUST_DOSE", "DISCONTINUE", "STEP_DOWN", "ADD_NEW"]

# Tiêu chuẩn loại trừ cứng không chuyển IV sang PO (QĐ 5631/QĐ-BYT & Hướng dẫn Dược lâm sàng)
IV_TO_PO_HARD_EXCLUSIONS = {
    "I33": "Viêm nội tâm mạc nhiễm khuẩn (Infective Endocarditis)",
    "G00": "Viêm màng não mủ / Hệ thần kinh trung ương (CNS Infection)",
    "G01": "Viêm màng não trong các bệnh do vi khuẩn (Meningitis in bacterial diseases)",
    "G02": "Viêm màng não trong các bệnh nhiễm trùng khác (Meningitis in other diseases)",
    "G03": "Viêm màng não do các nguyên nhân khác (Meningitis due to other causes)",
    "G04": "Viêm não, viêm tủy và viêm não tủy (Encephalitis, myelitis, encephalomyelitis)",
    "G06": "Áp xe nội sọ / tủy sống (Intracranial/Intraspinal Abscess)",
    "M86": "Viêm xương tủy xương (Osteomyelitis)",
    "J86": "Mủ màng phổi / Áp xe sâu chưa dẫn lưu (Undrained Empyema/Abscess)",
    "T81.4": "Nhiễm khuẩn sâu liên quan đến mô ghép / cấy ghép dụng cụ nhân tạo (Deep Surgical/Device Infection)",
    "A41.0": "Nhiễm khuẩn huyết do Staphylococcus aureus (S. aureus Sepsis/Bacteremia)",
    "A41.9": "Nhiễm khuẩn huyết chưa kiểm soát ổ nhiễm (Uncontrolled Sepsis/Bacteremia)",
    "D70": "Mất bạch cầu hạt / Sốt giảm bạch cầu hạt (Agranulocytosis/Neutropenic Fever)",
}


class OrderDiffAction(BaseModel):
    action: OrderDiffActionType
    drug: str
    current_regimen: Optional[str] = None
    proposed_change: Optional[str] = None
    reason: str
    evidence: List[str] = Field(default_factory=list)
    fact_id: str
    confidence_level: Literal["HUMAN_REVIEWED", "DETERMINISTIC_RULE", "REQUIRES_REVIEW"] = "DETERMINISTIC_RULE"


class DailyOrderDiffEngine:
    """So sánh y lệnh hiện hành với diễn tiến lâm sàng ngày thứ N để đề xuất Diff hành động."""

    def __init__(
        self,
        knowledge_root: Optional[Path] = None,
        safety_grid: Optional[Any] = None,
    ):
        root = Path(__file__).resolve().parents[3]
        self.knowledge_root = knowledge_root or (root / "knowledge")
        self.safety_grid = safety_grid
        self.ams_rules = self._load_ams_rules()

    def _load_ams_rules(self) -> Dict[str, Any]:
        ams_path = self.knowledge_root / "pharmacist" / "antimicrobial_stewardship.yaml"
        if not ams_path.exists():
            return {}
        try:
            data = yaml.safe_load(ams_path.read_text(encoding="utf-8")) or {}
            return data.get("stewardship_rules", {})
        except Exception as e:
            logger.debug("Failed loading AMS rules: %s", e)
            return {}

    def evaluate(
        self,
        encounter: Encounter,
        timeline: Optional[DerivedTimeline] = None,
        previous_labs: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        tl = timeline or DerivedTimeline.build(encounter, previous_labs=previous_labs)
        actions: List[OrderDiffAction] = []
        counter = 0

        def _next_fid() -> str:
            nonlocal counter
            counter += 1
            return f"FACT-DIFF-{counter:03d}"

        vitals = tl.vital_snapshot
        temp = vitals.get("temp")
        sbp = vitals.get("sbp")
        spo2 = vitals.get("spo2")
        hr = vitals.get("hr")
        rr = vitals.get("rr")

        # Tín hiệu Micro-Triage từ Điều dưỡng (2-tick input trong encounter.metadata)
        oral_tolerance = encounter.metadata.get("oral_tolerance")
        gi_intact = encounter.metadata.get("gi_intact", True)
        fluid_balance = encounter.metadata.get("fluid_balance")

        vitals_stable = (
            temp is not None and float(temp) <= 37.8
            and sbp is not None and float(sbp) >= 90
            and spo2 is not None and float(spo2) >= 92
            and (hr is None or float(hr) < 100)
            and (rr is None or float(rr) <= 24)
        )

        # Kiểm tra kháng sinh đồ (AST) có thuốc nhạy cảm (S) hoặc đề kháng (R)
        resistant_drugs = {
            ast.antibiotic_name.lower()
            for ast in encounter.microbiology_ast
            if ast.interpretation == "R"
        }
        sensitive_drugs = [
            ast.antibiotic_name
            for ast in encounter.microbiology_ast
            if ast.interpretation == "S"
        ]

        # Lấy eGFR hiện tại
        egfr_trend = tl.lab_trends.get("egfr")
        egfr_val = egfr_trend["current"] if egfr_trend else None

        # Kiểm tra xu hướng chỉ số viêm CRP (nếu CRP đang tăng thì phản ánh ổ nhiễm chưa kiểm soát)
        crp_trend = tl.lab_trends.get("crp") or tl.lab_trends.get("crp_hs")
        crp_increasing = False
        if crp_trend:
            delta_pct = crp_trend.get("delta_pct")
            delta_abs = crp_trend.get("delta_abs")
            if (delta_pct is not None and delta_pct > 0) or (delta_abs is not None and delta_abs > 0):
                crp_increasing = True

        # Khuyến cáo chuyển IV -> PO từ antimicrobial_stewardship.yaml
        iv_to_po_recs = (
            self.ams_rules.get("iv_to_oral_switch_checklist", {}).get("recommendations", {})
        )
        restricted_list = self.ams_rules.get("restricted_antibiotics", [])
        restricted_drugs = {
            d.lower()
            for grp in restricted_list
            for d in grp.get("drugs", [])
        }

        # Thu thập toàn bộ mã chẩn đoán & bệnh kèm để đối soát tiêu chí loại trừ cứng IV-to-PO
        all_dx_codes = []
        if encounter.primary_diagnosis and encounter.primary_diagnosis.icd10:
            all_dx_codes.append(encounter.primary_diagnosis.icd10.upper())
        for sd in getattr(encounter, "secondary_diagnoses", []):
            if hasattr(sd, "icd10") and sd.icd10:
                all_dx_codes.append(sd.icd10.upper())
        for cm in getattr(encounter, "comorbidities", []):
            all_dx_codes.append(str(cm).upper())

        has_iv_to_po_hard_exclusion = any(
            any(dx.startswith(exc_code) for dx in all_dx_codes)
            for exc_code in IV_TO_PO_HARD_EXCLUSIONS
        )

        # Đánh giá từng y lệnh thuốc hiện có
        for order in encounter.orders:
            if order.order_type != "medication" or order.status in ("discontinued", "completed"):
                continue

            drug_name = order.item_name
            drug_lower = drug_name.lower()
            route = (order.route or "").upper()
            regimen_str = f"{drug_name} {order.dose or ''} {route} {order.frequency or ''}".strip()

            # 1. Nếu kháng sinh đồ báo ĐỀ KHÁNG (R) -> DISCONTINUE & đề xuất ADD_NEW theo AST
            if any(r_d in drug_lower for r_d in resistant_drugs):
                actions.append(OrderDiffAction(
                    action="DISCONTINUE",
                    drug=drug_name,
                    current_regimen=regimen_str,
                    proposed_change="Ngừng thuốc do vi khuẩn phân lập ĐỀ KHÁNG (R) trên kháng sinh đồ.",
                    reason="Kết quả vi sinh AST (CLSI) ghi nhận vi khuẩn kháng thuốc hiện hành.",
                    evidence=["src-by-ams-2020", "CLSI M100 AST"],
                    fact_id=_next_fid(),
                    confidence_level="HUMAN_REVIEWED",
                ))
                if sensitive_drugs:
                    actions.append(OrderDiffAction(
                        action="ADD_NEW",
                        drug=sensitive_drugs[0],
                        proposed_change=f"Cân nhắc chuyển sang kháng sinh nhạy cảm (S) theo AST: {', '.join(sensitive_drugs[:3])}",
                        reason="Điều chỉnh phác đồ đích theo kết quả kháng sinh đồ vi sinh.",
                        evidence=["src-by-ams-2020", "CLSI M100 AST"],
                        fact_id=_next_fid(),
                        confidence_level="HUMAN_REVIEWED",
                    ))
                continue

            # 2. Kiểm tra hiệu chỉnh liều thận eGFR qua Safety Grid Port
            if egfr_val is not None:
                checker = self.safety_grid or get_drug_safety_checker()
                safety_res = checker.check_drug_safety(
                    proposed_drug=drug_name,
                    active_meds=[],
                    egfr=egfr_val,
                ) if checker is not None else {}
                renal_warns = [w for w in safety_res.get("warnings", []) if w.get("type") == "RENAL_ADJUSTMENT_REQUIRED"]
                if renal_warns:
                    rw = renal_warns[0]
                    actions.append(OrderDiffAction(
                        action="ADJUST_DOSE",
                        drug=drug_name,
                        current_regimen=regimen_str,
                        proposed_change=rw.get("recommended_dose") or rw.get("action"),
                        reason=f"eGFR hiện tại {egfr_val} ml/phút thấp hơn ngưỡng chỉnh liều ({rw.get('threshold')}).",
                        evidence=[rw.get("source_id", "src-kdigo-ckd-2024")],
                        fact_id=_next_fid(),
                        confidence_level="DETERMINISTIC_RULE",
                    ))
                    continue

            # 3. Đánh giá xuống thang IV -> PO (STEP_DOWN) từ ngày điều trị >= 3 (chỉ khi KHÔNG có loại trừ cứng và CRP không tăng)
            if "IV" in route and encounter.treatment_day >= 3 and vitals_stable and oral_tolerance is True and gi_intact and not has_iv_to_po_hard_exclusion and not crp_increasing:
                matched_po = None
                for key_iv, po_advice in iv_to_po_recs.items():
                    base_drug = key_iv.replace("_iv", "").replace("_", " ")
                    if base_drug.split()[0] in drug_lower:
                        matched_po = po_advice
                        break
                if matched_po or sensitive_drugs:
                    actions.append(OrderDiffAction(
                        action="STEP_DOWN",
                        drug=drug_name,
                        current_regimen=regimen_str,
                        proposed_change=matched_po or f"Chuyển đường uống tương đương phổ (AST nhạy: {', '.join(sensitive_drugs[:2])})",
                        reason=(
                            f"Ngày điều trị thứ {encounter.treatment_day}: Sinh hiệu ổn định, "
                            f"bệnh nhân dung nạp đường uống (oral_tolerance=True), đủ tiêu chuẩn IV-to-PO (QĐ 5631/QĐ-BYT)."
                        ),
                        evidence=["src-by-ams-2020"],
                        fact_id=_next_fid(),
                        confidence_level="HUMAN_REVIEWED",
                    ))
                    continue

            # 4. Cảnh báo kháng sinh hạn chế (AMS Restricted) nếu cần hội chẩn dược
            is_restricted = any(rd in drug_lower for rd in restricted_drugs)
            reason_msg = (
                "Kháng sinh nhóm hạn chế (QĐ 5631/QĐ-BYT): tiếp tục theo dõi chặt & đảm bảo có phiếu hội chẩn Dược lâm sàng."
                if is_restricted
                else f"Duy trì phác đồ hiện tại ngày thứ {encounter.treatment_day}; tiếp tục theo dõi đáp ứng."
            )
            actions.append(OrderDiffAction(
                action="CONTINUE",
                drug=drug_name,
                current_regimen=regimen_str,
                proposed_change="Giữ nguyên liều và đường dùng hiện tại.",
                reason=reason_msg,
                evidence=["src-by-ams-2020"] if is_restricted else ["clinical_monitoring"],
                fact_id=_next_fid(),
                confidence_level="DETERMINISTIC_RULE",
            ))

        return {
            "encounter_id": encounter.encounter_id,
            "treatment_day": encounter.treatment_day,
            "vitals_stable": vitals_stable,
            "nursing_micro_triage": {
                "oral_tolerance": oral_tolerance,
                "gi_intact": gi_intact,
                "fluid_balance": fluid_balance,
            },
            "actions": [a.model_dump() for a in actions],
            "ams_source": "QĐ 5631/QĐ-BYT (antimicrobial_stewardship.yaml)",
        }

    def propose_order_diffs(
        self,
        encounter: Encounter,
        timeline: Optional[DerivedTimeline] = None,
        previous_labs: Optional[Dict[str, Any]] = None,
    ) -> List[OrderDiffAction]:
        """Alias trả về danh sách OrderDiffAction phục vụ TurnEngine & Integration tests."""
        res = self.evaluate(encounter, timeline=timeline, previous_labs=previous_labs)
        return [OrderDiffAction(**a) for a in res["actions"]]


daily_order_diff_engine = DailyOrderDiffEngine()

