"""
Bayesian Differential Diagnosis Engine (BayesianDDxEngine).

Thực hiện suy luận chẩn đoán phân biệt bằng toán học xác suất Bayes định lượng:
1. Pre-Test Probability & Prior Odds: Tính toán từ tầng phổ biến bệnh lý (Prevalence Tier).
2. Likelihood Ratios (LR+ / LR-):
   - Triệu chứng dương tính (S+): nhân LR+ (độ nhạy / (1 - độ đặc hiệu))
   - Triệu chứng phủ định (S-): nhân LR- ((1 - độ nhạy) / độ đặc hiệu) -> RULE-OUT
   - Dấu ấn Cận lâm sàng (CLS): Troponin, D-Dimer, Lipase, NT-proBNP, PCT, CXR/CT FIND_*
3. Naive Bayes Correlation Dampening (alpha = 0.75):
   - Kiểm soát tương quan giữa các triệu chứng cùng nhóm để tránh bùng nổ xác suất giả tạo.
4. Must-Not-Miss Safety Pinning:
   - Các bệnh cấp cứu nguy hiểm (STEMI, PE, Tràn khí áp lực, Xuất huyết não, Phản vệ, Sepsis)
     được ghim an toàn nếu chưa có xét nghiệm loại trừ hợp lệ.
5. Active Discriminating Workup Selector (Entropy Information Gain):
   - Tính mức độ giảm độ hỗn loạn (Entropy Reduction) để đề xuất 1-3 xét nghiệm phân tách mạnh nhất.
"""
from __future__ import annotations

from functools import lru_cache
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import yaml
from pydantic import BaseModel, Field


class BayesianEvidenceItem(BaseModel):
    """Một bằng chứng lâm sàng kèm tỷ số hợp lý (Likelihood Ratio)."""
    code: str
    name: str
    evidence_type: str  # "SYMPTOM_POSITIVE", "SYMPTOM_NEGATED", "LAB_RESULT", "IMAGING_FINDING"
    likelihood_ratio: float
    is_rule_in: bool = False
    is_rule_out: bool = False
    rationale: str = ""


class BayesianBeliefItem(BaseModel):
    """Trạng thái niềm tin xác suất Bayes cho một chẩn đoán bệnh lý."""
    icd10: str
    condition_name_vi: str
    prior_probability: float
    posterior_probability: float
    pre_test_odds: float
    post_test_odds: float
    is_must_not_miss: bool = False
    rule_out_satisfied: bool = False
    evidence_chain: List[BayesianEvidenceItem] = Field(default_factory=list)


class BayesianBeliefState(BaseModel):
    """Tập hợp trạng thái niềm tin xác suất trên các chẩn đoán phân biệt."""
    encounter_id: str = ""
    timestamp: str = ""
    candidates: List[BayesianBeliefItem] = Field(default_factory=list)
    top_diagnosis: Optional[BayesianBeliefItem] = None
    entropy: float = 0.0

    def get_candidate(self, icd10: str) -> Optional[BayesianBeliefItem]:
        for c in self.candidates:
            if c.icd10.upper() == icd10.upper():
                return c
        return None


_REPO_ROOT = Path(__file__).resolve().parents[3]


@lru_cache(maxsize=1)
def _load_bayesian_yaml() -> Dict[str, Any]:
    path = _REPO_ROOT / "knowledge" / "doctor" / "bayesian_lr_catalogue.yaml"
    if path.exists():
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {}


@lru_cache(maxsize=1)
def load_lr_catalogue() -> Dict[str, Dict[str, Tuple[float, float]]]:
    """Nạp bảng Likelihood Ratios từ SSOT knowledge/doctor/bayesian_lr_catalogue.yaml."""
    raw = _load_bayesian_yaml().get("conditions", {})
    catalogue: Dict[str, Dict[str, Tuple[float, float]]] = {}
    for icd, entry in raw.items():
        ev_map: Dict[str, Tuple[float, float]] = {}
        for k, pair in (entry.get("evidence_lr") or {}).items():
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                ev_map[str(k)] = (float(pair[0]), float(pair[1]))
        catalogue[str(icd).upper()] = ev_map
    return catalogue


@lru_cache(maxsize=1)
def load_must_not_miss_icds() -> Set[str]:
    """Nạp tập mã ICD-10 tối khẩn từ bayesian_lr_catalogue.yaml và icd10_catalogue.yaml."""
    icds: Set[str] = {"I21.0", "I21.1", "I21.2", "I21.3", "I21.4", "I26.0", "J93.0", "I60.9", "T78.2", "K22.3"}
    for icd, entry in (_load_bayesian_yaml().get("conditions") or {}).items():
        if entry.get("must_not_miss"):
            icds.add(str(icd).upper())
    icd_path = _REPO_ROOT / "knowledge" / "shared_standards" / "icd10_catalogue.yaml"
    if icd_path.exists():
        data = yaml.safe_load(icd_path.read_text(encoding="utf-8")) or {}
        for cat in data.get("categories", []) or []:
            for item in cat.get("codes", []) or []:
                if item.get("must_not_miss") and item.get("icd10"):
                    icds.add(str(item["icd10"]).upper())
    return icds


DEFAULT_LR_CATALOGUE: Dict[str, Dict[str, Tuple[float, float]]] = load_lr_catalogue()
MUST_NOT_MISS_ICDS: Set[str] = load_must_not_miss_icds()


class BayesianDDxEngine:
    """Động cơ tính toán xác suất chẩn đoán phân biệt theo định lý Bayes."""

    def __init__(
        self,
        lr_catalogue: Optional[Dict[str, Dict[str, Tuple[float, float]]]] = None,
        correlation_dampening: float = 0.75,
        floor_must_not_miss: float = 0.05,
    ):
        self.lr_catalogue = lr_catalogue or DEFAULT_LR_CATALOGUE
        self.correlation_dampening = correlation_dampening
        self.floor_must_not_miss = floor_must_not_miss

    def _get_base_prior(self, icd10: str, category: str = "") -> float:
        """Xác định xác suất tiền nghiệm (Pre-test Probability) theo phân tầng dịch tễ."""
        if icd10.startswith("J18") or icd10.startswith("K21") or icd10.startswith("E11"):
            return 0.20  # Bệnh thường gặp phòng khám/nội trú
        if icd10.startswith("I21") or icd10.startswith("I50") or icd10.startswith("K85"):
            return 0.12  # Bệnh cấp tính nội khoa
        if icd10 in MUST_NOT_MISS_ICDS:
            return 0.08  # Bệnh cấp cứu nguy hiểm
        return 0.05      # Mặt bệnh trung bình

    def compute_posteriors(
        self,
        candidate_conditions: List[Dict[str, Any]],
        positive_findings: List[str],
        negated_findings: Optional[List[str]] = None,
        lab_findings: Optional[Dict[str, Any]] = None,
        imaging_findings: Optional[List[str]] = None,
    ) -> BayesianBeliefState:
        """
        Tính toán xác suất hậu nghiệm cho danh sách bệnh lý ứng viên.
        
        Args:
            candidate_conditions: Danh sách dict [{'icd10': ..., 'name_vi': ...}]
            positive_findings: Danh sách triệu chứng dương tính (S+)
            negated_findings: Danh sách triệu chứng phủ định (S-)
            lab_findings: Dict các giá trị cận lâm sàng hoặc cờ (vd: {'lab_troponin_high_5x': True})
            imaging_findings: Danh sách mã FIND_* chẩn đoán hình ảnh
        """
        negated = set(negated_findings or [])
        positives = set(positive_findings)
        labs = dict(lab_findings or {})
        imaging = set(imaging_findings or [])

        belief_items: List[BayesianBeliefItem] = []

        for cand in candidate_conditions:
            icd = str(cand.get("icd10") or "").strip().upper()
            name_vi = cand.get("name_vi") or cand.get("condition_name_vi") or icd
            prior = float(cand.get("prior_probability", self._get_base_prior(icd)))
            prior = max(0.01, min(0.90, prior))

            pre_odds = prior / (1.0 - prior)
            post_odds = pre_odds

            evidence_chain: List[BayesianEvidenceItem] = []
            disease_lrs = self.lr_catalogue.get(icd, {})
            disease_lrs_ci = {k.lower(): v for k, v in disease_lrs.items()}

            # 1. Áp dụng triệu chứng dương tính (S+)
            for item in positives:
                clean_item = item.strip().lower()
                if clean_item in disease_lrs_ci:
                    lr_pos, _ = disease_lrs_ci[clean_item]
                    effective_lr = lr_pos ** self.correlation_dampening
                    post_odds *= effective_lr
                    evidence_chain.append(
                        BayesianEvidenceItem(
                            code=clean_item,
                            name=f"Triệu chứng (+): {clean_item}",
                            evidence_type="SYMPTOM_POSITIVE",
                            likelihood_ratio=round(lr_pos, 2),
                            is_rule_in=lr_pos >= 5.0,
                            rationale=f"Tăng khả năng mắc bệnh với LR+ = {lr_pos:.2f}"
                        )
                    )

            # 2. Áp dụng triệu chứng phủ định (S-) -> RULE-OUT
            for item in negated:
                clean_item = item.strip().lower()
                if clean_item in disease_lrs_ci:
                    _, lr_neg = disease_lrs_ci[clean_item]
                    effective_lr = lr_neg ** self.correlation_dampening
                    post_odds *= effective_lr
                    evidence_chain.append(
                        BayesianEvidenceItem(
                            code=clean_item,
                            name=f"Triệu chứng phủ định (-): {clean_item}",
                            evidence_type="SYMPTOM_NEGATED",
                            likelihood_ratio=round(lr_neg, 2),
                            is_rule_out=lr_neg <= 0.1,
                            rationale=f"Giảm khả năng mắc bệnh với LR- = {lr_neg:.2f}"
                        )
                    )

            # 3. Áp dụng cận lâm sàng (Lab findings - định lượng + định tính)
            for lab_key, lab_val in labs.items():
                lk = str(lab_key).strip().lower()
                if lab_val and lk in disease_lrs_ci:
                    lr_val, lr_neg = disease_lrs_ci[lk]
                    is_pos = lab_val is True or str(lab_val).upper() in ("POSITIVE", "DƯƠNG TÍNH", "POS", "TRUE", "1")
                    chosen_lr = lr_val if is_pos else lr_neg
                    post_odds *= chosen_lr
                    evidence_chain.append(
                        BayesianEvidenceItem(
                            code=lab_key,
                            name=f"Xét nghiệm: {lab_key}",
                            evidence_type="LAB_RESULT",
                            likelihood_ratio=round(chosen_lr, 2),
                            is_rule_in=chosen_lr >= 10.0,
                            is_rule_out=chosen_lr <= 0.05,
                            rationale=f"Dấu ấn cận lâm sàng với LR = {chosen_lr:.2f}"
                        )
                    )

            # 4. Áp dụng chẩn đoán hình ảnh (Imaging FIND_*)
            for f_code in imaging:
                fk = str(f_code).strip().lower()
                if fk in disease_lrs_ci:
                    lr_img, _ = disease_lrs_ci[fk]
                    post_odds *= lr_img
                    evidence_chain.append(
                        BayesianEvidenceItem(
                            code=f_code,
                            name=f"Hình ảnh: {f_code}",
                            evidence_type="IMAGING_FINDING",
                            likelihood_ratio=round(lr_img, 2),
                            is_rule_in=lr_img >= 15.0,
                            rationale=f"Tổn thương cấu trúc điển hình với LR = {lr_img:.2f}"
                        )
                    )

            # Tính xác suất hậu nghiệm
            raw_posterior = post_odds / (1.0 + post_odds)

            # Must-not-miss pinning
            is_mnm = icd in MUST_NOT_MISS_ICDS or cand.get("must_not_miss", False)
            rule_out_satisfied = any(e.is_rule_out for e in evidence_chain)
            if is_mnm and not rule_out_satisfied and raw_posterior < self.floor_must_not_miss:
                raw_posterior = self.floor_must_not_miss

            posterior = round(max(0.005, min(0.99, raw_posterior)), 3)

            belief_items.append(
                BayesianBeliefItem(
                    icd10=icd,
                    condition_name_vi=name_vi,
                    prior_probability=prior,
                    posterior_probability=posterior,
                    pre_test_odds=round(pre_odds, 4),
                    post_test_odds=round(post_odds, 4),
                    is_must_not_miss=is_mnm,
                    rule_out_satisfied=rule_out_satisfied,
                    evidence_chain=evidence_chain,
                )
            )

        # Chuẩn hóa tổng xác suất về 1.0 trên tập ứng viên cạnh tranh
        total_p = sum(b.posterior_probability for b in belief_items)
        if total_p > 0:
            for b in belief_items:
                b.posterior_probability = round(b.posterior_probability / total_p, 3)

        # Sắp xếp giảm dần theo xác suất hậu nghiệm
        belief_items.sort(key=lambda x: (x.posterior_probability, x.is_must_not_miss), reverse=True)

        # Tính entropy hệ thống H = - sum(p * log2(p))
        entropy = 0.0
        for b in belief_items:
            p = b.posterior_probability
            if p > 0.001:
                entropy -= p * math.log2(p)

        top_diag = belief_items[0] if belief_items else None

        return BayesianBeliefState(
            candidates=belief_items,
            top_diagnosis=top_diag,
            entropy=round(entropy, 3)
        )

    def select_discriminating_workups(
        self,
        belief_state: BayesianBeliefState,
        available_workup_tests: List[Dict[str, Any]],
        top_n: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Chọn 1-3 xét nghiệm có khả năng phân tách cao nhất (Information Gain).
        Ưu tiên xét nghiệm có thể Rule-In Top 1 hoặc Rule-Out Must-Not-Miss bệnh nguy hiểm.
        """
        if not belief_state.candidates:
            return []

        top_candidates = belief_state.candidates[:3]
        top_icds = {c.icd10 for c in top_candidates}

        ranked_tests = []
        for test in available_workup_tests:
            t_code = str(test.get("code") or test.get("loinc") or test.get("test_name") or "")
            t_name = test.get("name") or test.get("test_name") or t_code
            power_score = 0.0

            # Quét xem xét nghiệm này có trong LR catalogue của các bệnh Top đầu không
            for c in top_candidates:
                lrs = self.lr_catalogue.get(c.icd10, {})
                for k, (lr_pos, lr_neg) in lrs.items():
                    if t_code.lower() in k.lower() or any(part in k.lower() for part in t_name.lower().split()):
                        # Độ phân tách = hiệu giữa log(LR+) và log(LR-)
                        power = math.log10(max(1.0, lr_pos)) + math.log10(max(1.0, 1.0 / max(0.01, lr_neg)))
                        power_score += power * c.posterior_probability

            if power_score > 0:
                ranked_tests.append({
                    "test_code": t_code,
                    "test_name": t_name,
                    "modality": test.get("modality", "blood_lab"),
                    "priority": "STAT" if any(c.is_must_not_miss for c in top_candidates) else "ROUTINE",
                    "discriminating_power": round(power_score, 2),
                    "rationale": f"Phân tách mạnh nhất giữa các chẩn đoán hàng đầu: {', '.join(top_icds)}"
                })

        ranked_tests.sort(key=lambda x: x["discriminating_power"], reverse=True)
        return ranked_tests[:top_n]


# Singleton instance
bayesian_ddx_engine = BayesianDDxEngine()
