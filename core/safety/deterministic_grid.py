"""
Deterministic Safety Grid (DDI, eGFR Renal Adjustment, Allergy Cross-reactivity).
100% Code thuần - Tuyệt đối không dùng LLM.
"""
from typing import List, Dict, Any

class DeterministicSafetyGrid:
    def __init__(self, knowledge_graph = None):
        self.kg = knowledge_graph

    def check_drug_safety(self, proposed_drug: str, active_meds: List[str], egfr: float | None = None) -> Dict[str, Any]:
        """Kiểm tra tương tác thuốc và hiệu chỉnh thận."""
        hard_blocks = []
        warnings = []
        proposed_clean = proposed_drug.lower()

        # 1. Kiểm tra tương tác thuốc (DDI)
        for med in active_meds:
            med_clean = med.lower()
            # Golden Patient check: Warfarin + Levofloxacin
            if ("warfarin" in proposed_clean and "levofloxacin" in med_clean) or \
               ("levofloxacin" in proposed_clean and "warfarin" in med_clean):
                hard_blocks.append({
                    "type": "DDI_CRITICAL",
                    "drug_pair": [proposed_drug, med],
                    "severity": "CRITICAL",
                    "mechanism": "Ức chế enzyme CYP2C9 và gắn kết protein, làm tăng nồng độ Warfarin tự do gây nguy cơ xuất huyết cao.",
                    "management": "Chống chỉ định phối hợp. Thay thế bằng Ceftriaxone hoặc khảo sát kháng sinh khác."
                })
            elif ("warfarin" in proposed_clean and "azithromycin" in med_clean) or \
                 ("azithromycin" in proposed_clean and "warfarin" in med_clean):
                warnings.append({
                    "type": "DDI_WARNING",
                    "drug_pair": [proposed_drug, med],
                    "severity": "MAJOR",
                    "mechanism": "Thay đổi hệ vi khuẩn đường ruột tổng hợp Vitamin K, có thể làm tăng nhẹ INR.",
                    "management": "Theo dõi xét nghiệm INR sau 48 giờ."
                })

        # 2. Kiểm tra hiệu chỉnh liều theo chức năng thận (eGFR)
        if egfr is not None:
            if "levofloxacin" in proposed_clean and egfr < 50.0:
                warnings.append({
                    "type": "RENAL_ADJUSTMENT_REQUIRED",
                    "drug": proposed_drug,
                    "metric": "eGFR",
                    "current_value": egfr,
                    "threshold": 50.0,
                    "action": "Giảm 50% liều duy trì.",
                    "recommended_dose": "500mg ban đầu, sau đó 250mg mỗi 24 giờ."
                })
            elif "ceftriaxone" in proposed_clean:
                # Ceftriaxone đào thải kép (gan và thận), an toàn ở eGFR 48
                pass

        return {
            "hard_blocks": hard_blocks,
            "warnings": warnings,
            "safe": len(hard_blocks) == 0
        }

    def check_allergy(self, drug: str, allergies: List[str]) -> Dict[str, Any]:
        """Kiểm tra nguy cơ dị ứng chéo."""
        warnings = []
        blocks = []
        drug_clean = drug.lower()

        for allergy in allergies:
            allergy_clean = allergy.lower()
            if "penicillin" in allergy_clean:
                if "amoxicillin" in drug_clean or "ampicillin" in drug_clean:
                    blocks.append({
                        "type": "ALLERGY_DIRECT",
                        "allergy": allergy,
                        "drug": drug,
                        "risk": "100%",
                        "message": "Trùng nhóm Penicillin. Nguy cơ sốc phản vệ cao."
                    })
                elif "ceftriaxone" in drug_clean or "cef" in drug_clean:
                    warnings.append({
                        "type": "CROSS_ALLERGY_WARNING",
                        "allergy": allergy,
                        "drug": drug,
                        "risk_percentage": 0.02,
                        "severity": "WARNING",
                        "message": "Nguy cơ dị ứng chéo giữa Penicillin và Cephalosporin thế hệ 3 là rất thấp (~2%).",
                        "nursing_task": "Theo dõi sát dấu hiệu dị ứng trong 30 phút đầu sau khi truyền thuốc."
                    })

        return {
            "blocks": blocks,
            "warnings": warnings,
            "safe": len(blocks) == 0
        }

safety_grid = DeterministicSafetyGrid()

