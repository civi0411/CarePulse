"""
Pre-Analytical Prerequisite Order Checker.
Kiểm tra các điều kiện an toàn tiên quyết trước khi thực hiện các chỉ định Cận lâm sàng:
1. Cấy máu: Phải lấy mẫu trước liều kháng sinh đầu tiên (< 45 phút).
2. Chụp CT cản quang: Kiểm tra eGFR < 45 mL/phút (bù dịch phòng CIN) và tạm ngưng Metformin 48h.
3. Chọc dò / Sinh thiết xâm lấn: Kiểm tra INR <= 1.5, Tiểu cầu >= 50,000 và đuôi PK kháng đông.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from core.domain.encounter import Encounter
from core.domain.evidence import NursingMARDiffInstruction
from core.domain.timeline import DerivedTimeline

logger = logging.getLogger("PrerequisiteOrderChecker")


class PrerequisiteOrderChecker:
    """Bộ kiểm tra tiền điều kiện y lệnh cận lâm sàng chuẩn mực."""

    @staticmethod
    def evaluate(
        encounter: Encounter,
        service_requests: List[Dict[str, Any]],
        timeline: Optional[DerivedTimeline] = None,
    ) -> Dict[str, Any]:
        """Đánh giá toàn diện các tiền điều kiện xét nghiệm/chẩn đoán hình ảnh."""
        tl = timeline or DerivedTimeline.build(encounter)
        prerequisites: List[Dict[str, Any]] = []
        nursing_instructions: List[NursingMARDiffInstruction] = []
        warnings: List[str] = []
        hard_blocks: List[str] = []

        # Tổng hợp xét nghiệm từ timeline, labs và lab_results
        labs_combined = dict(encounter.labs or {})
        labs_combined.update(encounter.lab_results or {})
        for k, trend in getattr(tl, "lab_trends", {}).items():
            if isinstance(trend, dict) and "current" in trend:
                labs_combined[k] = trend["current"]

        active_med_names = [o.item_name.lower() for o in getattr(encounter, "orders", []) if getattr(o, "status", "") == "active"]
        active_med_names += [m.lower() for m in getattr(encounter, "active_medications", [])]
        for tail in getattr(tl, "active_pk_tails", []):
            active_med_names.append(tail.drug_name.lower())

        for req in service_requests:
            code = str(req.get("code", "")).lower()
            name = str(req.get("name", "")).lower()
            req_text = f"{code} {name}"

            # 1. Cấy máu (Blood Culture)
            if any(k in req_text for k in ("blood_culture", "cấy máu", "cay mau", "hemoculture")):
                inst = NursingMARDiffInstruction(
                    instruction_type="PRE_ANTIBIOTIC_DRAW_GATE",
                    reason="Cấy máu 2 vị trí (2 chai kỵ khí + ái khí) BẮT BUỘC thực hiện trước khi truyền liều kháng sinh đầu tiên (< 45 phút) để tránh âm tính giả vi sinh.",
                    action_required="Lấy mẫu cấy máu ngay tại 2 vị trí tĩnh mạch khác nhau trước khi mở đường truyền kháng sinh.",
                    priority="STAT",
                    source_id="src-by-ams-2020",
                )
                nursing_instructions.append(inst)
                prerequisites.append({
                    "test_name": req.get("name", "Cấy máu"),
                    "prerequisite_type": "PRE_ANTIBIOTIC_DRAW_GATE",
                    "status": "ACTION_REQUIRED",
                    "message": "Cấy máu trước liều kháng sinh đầu tiên (< 45 phút) theo Hướng dẫn Quản lý Kháng sinh QĐ 5631/QĐ-BYT.",
                    "source_id": "src-by-ams-2020",
                })

            # 2. Chụp CT có cản quang (Contrast CT)
            if any(k in req_text for k in ("contrast_ct", "ct cản quang", "ct ngực có cản quang", "cắt lớp vi tính cản quang", "chụp mạch", "cta")):
                from core.domain.paraclinical import LOINCCanonicalResolver

                creat_val = LOINCCanonicalResolver.get_value(labs_combined, "creatinine")
                egfr_val = LOINCCanonicalResolver.get_value(labs_combined, "egfr")

                if egfr_val is not None and egfr_val < 45.0:
                    warn = f"Cảnh báo chụp CT có cản quang: eGFR = {egfr_val:.1f} mL/phút (< 45). Nguy cơ tổn thương thận do thuốc cản quang (CIN). Cần bù dịch NaCl 0.9% 1 mL/kg/h trong 6-12h trước và sau chụp."
                    warnings.append(warn)
                    prerequisites.append({
                        "test_name": req.get("name", "CT có cản quang"),
                        "prerequisite_type": "CIN_HYDRATION_PROTOCOL",
                        "status": "HYDRATION_REQUIRED",
                        "message": warn,
                        "source_id": "src-vn-duoc-thu-2022",
                    })
                elif creat_val is not None and creat_val > 130.0 and egfr_val is None:
                    warn = f"Cảnh báo chụp CT có cản quang: Creatinine = {creat_val:.1f} µmol/L (> 130). Nguy cơ tổn thương thận do thuốc cản quang (CIN). Cần đánh giá eGFR và bù dịch."
                    warnings.append(warn)

                # Kiểm tra Metformin
                has_metformin = any("metformin" in m or "glucophage" in m for m in active_med_names)
                if has_metformin:
                    inst = NursingMARDiffInstruction(
                        instruction_type="AUTO_HOLD_DOSE",
                        drug_name="Metformin",
                        reason="Tạm ngưng Metformin 48h khi chụp CT cản quang đường tĩnh mạch do nguy cơ toan acid lactic máu nặng.",
                        action_required="Khóa cữ Metformin trên MAR 48h trước và sau khi tiêm cản quang. Đánh giá lại eGFR trước khi dùng lại.",
                        priority="URGENT",
                        source_id="src-vn-duoc-thu-2022",
                    )
                    nursing_instructions.append(inst)
                    prerequisites.append({
                        "test_name": req.get("name", "CT có cản quang"),
                        "prerequisite_type": "HOLD_METFORMIN_48H",
                        "status": "HOLD_REQUIRED",
                        "message": "Phát hiện bệnh nhân đang dùng Metformin: Bắt buộc tạm ngưng 48h trước và sau chụp CT cản quang.",
                        "source_id": "src-vn-duoc-thu-2022",
                    })

            # 3. Chọc dò / Sinh thiết xâm lấn (Invasive Puncture / Biopsy)
            if any(k in req_text for k in (
                "lumbar_puncture", "chọc dò", "sinh thiết", "biopsy", "paracentesis",
                "thoracentesis", "chọc dịch màng phổi", "chọc dịch màng bụng", "chọc tuỷ"
            )):
                from core.domain.paraclinical import LOINCCanonicalResolver

                inr_val = LOINCCanonicalResolver.get_value(labs_combined, "inr")
                if inr_val is not None and inr_val > 1.5:
                    warn = f"Nguy cơ xuất huyết thủ thuật xâm lấn: INR = {inr_val:.2f} (> 1.5). Cần hiệu chỉnh đông máu (Vitamin K1 / Plasma tươi đông lạnh) trước khi chọc dò."
                    warnings.append(warn)
                    prerequisites.append({
                        "test_name": req.get("name", "Thủ thuật xâm lấn"),
                        "prerequisite_type": "COAGULATION_INR_CHECK",
                        "status": "COAGULOPATHY_WARNING",
                        "message": warn,
                        "source_id": "src-vn-warfarin-guide",
                    })

                plt_val = LOINCCanonicalResolver.get_value(labs_combined, "platelets")
                is_low_plt = plt_val is not None and (plt_val < 50.0 if plt_val <= 1000.0 else plt_val < 50000.0)
                if is_low_plt:
                    warn = f"Nguy cơ xuất huyết thủ thuật xâm lấn: Tiểu cầu = {plt_val} G/L (< 50 G/L). Chống chỉ định tương đối thủ thuật xâm lấn nếu chưa truyền tiểu cầu."
                    warnings.append(warn)
                    prerequisites.append({
                        "test_name": req.get("name", "Thủ thuật xâm lấn"),
                        "prerequisite_type": "THROMBOCYTOPENIA_CHECK",
                        "status": "BLEEDING_RISK_BLOCK",
                        "message": warn,
                        "source_id": "src-vn-duoc-thu-2022",
                    })

                anticoags = [m for m in active_med_names if any(ac in m for ac in (
                    "warfarin", "sintrom", "acenocoumarol", "enoxaparin", "heparin",
                    "rivaroxaban", "apixaban", "dabigatran", "clopidogrel", "ticagrelor"
                ))]
                if anticoags:
                    warn = f"Cảnh báo đuôi PK chống đông/kháng tiểu cầu: Bệnh nhân có thuốc {', '.join(set(anticoags))} đang hoạt tính. Cần tạm ngưng đủ thời gian T1/2 chu phẫu trước can thiệp."
                    warnings.append(warn)
                    prerequisites.append({
                        "test_name": req.get("name", "Thủ thuật xâm lấn"),
                        "prerequisite_type": "ANTICOAGULANT_PK_TAIL",
                        "status": "PK_TAIL_HOLD_REQUIRED",
                        "message": warn,
                        "source_id": "src-vn-duoc-thu-2022",
                    })

        return {
            "safe_to_proceed": len(hard_blocks) == 0,
            "prerequisites": prerequisites,
            "nursing_instructions": nursing_instructions,
            "warnings": warnings,
            "hard_blocks": hard_blocks,
        }

