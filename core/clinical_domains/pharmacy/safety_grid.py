"""
Deterministic Safety Grid (DDI, eGFR Renal Adjustment, Allergy Cross-reactivity).
100% Code thuần - Tuyệt đối không dùng LLM.
Tự động nạp toàn bộ quy tắc từ knowledge/pharmacist/ (hoặc Knowledge Graph).
"""
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

logger = logging.getLogger("DeterministicSafetyGrid")


class DeterministicSafetyGrid:
    def __init__(self, knowledge_graph=None, base_path: str = "knowledge"):
        self.kg = knowledge_graph
        self.base_path = Path(base_path)
        self.ddi_rules: List[Dict[str, Any]] = []
        self.renal_rules: List[Dict[str, Any]] = []
        self.allergy_classes: Dict[str, str] = {}  # drug -> class
        self.cross_reactions: List[Dict[str, Any]] = []
        self._load_knowledge_rules()

    def _load_knowledge_rules(self) -> None:
        """Nạp các quy tắc DDI, Chỉnh liều thận và Dị ứng từ YAML."""
        # 1. DDI Rules
        ddi_file = self.base_path / "pharmacist/drug_interactions.yaml"
        if not ddi_file.exists():
            ddi_file = self.base_path / "root2/medication_safety_rules/drug_interactions.yaml"
        if ddi_file.exists():
            try:
                with open(ddi_file, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    self.ddi_rules = data.get("interactions", [])
            except Exception as e:
                logger.warning(f"Không thể đọc DDI rules từ {ddi_file}: {e}")

        # 2. Renal Adjustments
        renal_file = self.base_path / "pharmacist/renal_adjustments.yaml"
        if not renal_file.exists():
            renal_file = self.base_path / "root2/medication_safety_rules/renal_adjustments.yaml"
        if renal_file.exists():
            try:
                with open(renal_file, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    self.renal_rules = data.get("adjustments", [])
            except Exception as e:
                logger.warning(f"Không thể đọc Renal rules từ {renal_file}: {e}")

        # 3. Allergy Taxonomy & Cross-Reactivity
        allergy_file = self.base_path / "pharmacist/allergy_taxonomy.yaml"
        if not allergy_file.exists():
            allergy_file = self.base_path / "root2/medication_safety_rules/allergy_taxonomy.yaml"
        if allergy_file.exists():
            try:
                with open(allergy_file, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    for c in data.get("classes", []):
                        drug = c.get("drug", "").lower()
                        d_class = c.get("drug_class", "").lower()
                        if drug and d_class:
                            self.allergy_classes[drug] = d_class
                    self.cross_reactions = data.get("cross_reactions", [])
            except Exception as e:
                logger.warning(f"Không thể đọc Allergy rules từ {allergy_file}: {e}")

    def check_drug_safety(self, proposed_drug: str, active_meds: List[str], egfr: float | None = None) -> Dict[str, Any]:
        """Kiểm tra tương tác thuốc và hiệu chỉnh thận tất định."""
        hard_blocks = []
        warnings = []
        proposed_clean = proposed_drug.lower()

        # 1. Kiểm tra tương tác thuốc (DDI) dựa trên catalog
        for med in active_meds:
            med_clean = med.lower()
            matched_rule = None

            for rule in self.ddi_rules:
                d_a = rule.get("drug_a", "").lower()
                d_b = rule.get("drug_b", "").lower()
                if (d_a in proposed_clean and d_b in med_clean) or (d_b in proposed_clean and d_a in med_clean):
                    matched_rule = rule
                    break

            # Fallback hardcoded matching nếu YAML chưa được nạp
            if not matched_rule:
                if ("warfarin" in proposed_clean and "levofloxacin" in med_clean) or \
                   ("levofloxacin" in proposed_clean and "warfarin" in med_clean):
                    matched_rule = {
                        "severity": "CRITICAL",
                        "mechanism": "Ức chế enzyme CYP2C9 và gắn kết protein, làm tăng nồng độ Warfarin tự do gây nguy cơ xuất huyết cao.",
                        "management_advice": "Chống chỉ định phối hợp. Thay thế bằng Ceftriaxone hoặc khảo sát kháng sinh khác."
                    }
                elif ("warfarin" in proposed_clean and "azithromycin" in med_clean) or \
                     ("azithromycin" in proposed_clean and "warfarin" in med_clean):
                    matched_rule = {
                        "severity": "MAJOR",
                        "mechanism": "Thay đổi hệ vi khuẩn đường ruột tổng hợp Vitamin K, có thể làm tăng nhẹ INR.",
                        "management_advice": "Cho phép dùng phối hợp nếu cần, nhưng BẮT BUỘC chỉ định kiểm tra INR sau 48 giờ."
                    }

            if matched_rule:
                sev = matched_rule.get("severity", "MAJOR")
                if sev == "CRITICAL":
                    hard_blocks.append({
                        "type": "DDI_CRITICAL",
                        "drug_pair": [proposed_drug, med],
                        "severity": "CRITICAL",
                        "mechanism": matched_rule.get("mechanism", ""),
                        "management": matched_rule.get("management_advice", "Chống chỉ định phối hợp.")
                    })
                else:
                    warnings.append({
                        "type": "DDI_WARNING",
                        "drug_pair": [proposed_drug, med],
                        "severity": sev,
                        "mechanism": matched_rule.get("mechanism", ""),
                        "management": matched_rule.get("management_advice", "Theo dõi sát tương tác thuốc.")
                    })
            else:
                # 1b. Đối chiếu bảng 633 cặp chống chỉ định QĐ 5948/QĐ-BYT (data/pharmacist/lookup/qd5948_ccd.json)
                try:
                    from core.clinical_domains.pharmacy.rag import contraindicated, drugs
                    pair_text = f"{proposed_drug}\n{med}"
                    contra = contraindicated.lookup(drugs.detect(pair_text), pair_text)
                    if contra:
                        for p in contra.get("pairs", []):
                            hard_blocks.append({
                                "type": "DDI_CRITICAL",
                                "drug_pair": [proposed_drug, med],
                                "severity": "CRITICAL",
                                "source_id": contra.get("source_id", "S-BYT-5948-2021"),
                                "mechanism": f"{p.get('mechanism', '')} {p.get('consequence', '')}".strip(),
                                "management": p.get("management", "Chống chỉ định phối hợp theo QĐ 5948/QĐ-BYT.")
                            })
                except Exception:
                    pass

        # 2. Kiểm tra hiệu chỉnh liều theo chức năng thận (eGFR)
        if egfr is not None:
            matched_renal = None
            for r in self.renal_rules:
                r_drug = r.get("drug", "").lower()
                if r_drug in proposed_clean:
                    thresh = float(r.get("threshold", 0.0))
                    if egfr < thresh:
                        matched_renal = r
                        break

            # Fallback nếu chưa nạp YAML
            if not matched_renal and "levofloxacin" in proposed_clean and egfr < 50.0:
                matched_renal = {
                    "drug": proposed_drug,
                    "threshold": 50.0,
                    "action": "Giảm 50% liều duy trì.",
                    "new_dose": "500mg ban đầu, sau đó 250mg mỗi 24 giờ."
                }

            if matched_renal:
                warnings.append({
                    "type": "RENAL_ADJUSTMENT_REQUIRED",
                    "drug": proposed_drug,
                    "metric": "eGFR",
                    "current_value": egfr,
                    "threshold": float(matched_renal.get("threshold", 50.0)),
                    "action": matched_renal.get("action", "Cần hiệu chỉnh liều."),
                    "recommended_dose": matched_renal.get("new_dose", "")
                })

        return {
            "hard_blocks": hard_blocks,
            "warnings": warnings,
            "safe": len(hard_blocks) == 0
        }

    def check_allergy(self, drug: str, allergies: List[str]) -> Dict[str, Any]:
        """Kiểm tra nguy cơ dị ứng chéo và dị ứng trực tiếp."""
        warnings = []
        blocks = []
        drug_clean = drug.lower()

        # Tìm class của thuốc đề xuất
        drug_class = self.allergy_classes.get(drug_clean)
        if not drug_class:
            for d, c in self.allergy_classes.items():
                if d in drug_clean or drug_clean in d:
                    drug_class = c
                    break

        for allergy in allergies:
            allergy_clean = allergy.lower()
            # Tìm class của dị nguyên (allergy)
            allergy_class = self.allergy_classes.get(allergy_clean, allergy_clean)

            # 1. Trùng nhóm trực tiếp
            is_direct = False
            if drug_class and allergy_class and drug_class == allergy_class:
                is_direct = True
            elif allergy_clean in drug_clean:
                is_direct = True

            if is_direct:
                blocks.append({
                    "type": "ALLERGY_DIRECT",
                    "allergy": allergy,
                    "drug": drug,
                    "risk": "100%",
                    "message": f"Trùng nhóm {allergy_class or allergy}. Nguy cơ sốc phản vệ cao."
                })
                continue

            # 2. Dị ứng chéo qua taxonomy cross_reactions
            matched_cross = None
            for cr in self.cross_reactions:
                s_cls = cr.get("source_class", "").lower()
                t_cls = cr.get("target_class", "").lower()
                if (s_cls == allergy_class and t_cls == drug_class) or (t_cls == allergy_class and s_cls == drug_class):
                    matched_cross = cr
                    break

            if matched_cross:
                sev = matched_cross.get("severity", "WARNING")
                if sev == "CRITICAL":
                    blocks.append({
                        "type": "ALLERGY_DIRECT",
                        "allergy": allergy,
                        "drug": drug,
                        "risk": f"{int(matched_cross.get('risk_percentage', 1.0) * 100)}%",
                        "message": matched_cross.get("clinical_note", "Dị ứng nhóm nghiêm trọng.")
                    })
                else:
                    warnings.append({
                        "type": "CROSS_ALLERGY_WARNING",
                        "allergy": allergy,
                        "drug": drug,
                        "risk_percentage": float(matched_cross.get("risk_percentage", 0.02)),
                        "severity": "WARNING",
                        "message": matched_cross.get("clinical_note", "Nguy cơ dị ứng chéo thấp."),
                        "nursing_task": "Theo dõi sát dấu hiệu dị ứng trong 30 phút đầu sau khi truyền thuốc."
                    })
            else:
                # Fallback Penicillin -> Cephalosporin
                if "penicillin" in allergy_clean and ("ceftriaxone" in drug_clean or "cef" in drug_clean):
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
