"""
Clinical NLP Symptom Extractor & Entity Linker (Medical NegEx & Lexicon Matching).
Chuyển hóa văn bản ghi chú lâm sàng tự do của Bác sĩ thành các mã Evidence/Symptom chuẩn hóa trong Knowledge Graph:
1. Lexicon-based Fast Matching: Đối chiếu từ điển đồng nghĩa y khoa tiếng Việt & tiếng Anh.
2. Clinical NegEx Algorithm: Nhận diện chính xác triệu chứng phủ định ("không sốt", "chưa từng đau ngực", "phủ nhận khó thở").
3. Qualifier & Time Extractor: Bóc tách thời gian khởi phát ("3 ngày nay", "đột ngột") và mức độ nặng ("dữ dội", "nhẹ").
4. KG Entity Linker: Ánh xạ thực thể trích xuất trực tiếp về node Knowledge Graph.
"""
import re
import logging
from pathlib import Path
import yaml
from typing import Dict, Any, List, Set, Tuple, Optional
from dataclasses import dataclass, field

logger = logging.getLogger("ClinicalNLP")

@dataclass
class ExtractedEntity:
    raw_term: str
    canonical_id: str
    evidence_code: str
    is_negated: bool = False
    duration: Optional[str] = None
    severity: Optional[str] = None
    confidence: float = 1.0

@dataclass
class ClinicalNLPResult:
    positive_symptoms: List[str] = field(default_factory=list)
    negated_symptoms: List[str] = field(default_factory=list)
    positive_antecedents: List[str] = field(default_factory=list)
    entities: List[ExtractedEntity] = field(default_factory=list)
    raw_text: str = ""


def _load_clinical_lexicon() -> Dict[str, Tuple[str, str, str]]:
    """Tải từ điển triệu chứng từ knowledge/doctor/symptom_lexicon.yaml."""
    lex_file = Path(__file__).resolve().parents[3] / "knowledge" / "doctor" / "symptom_lexicon.yaml"
    if lex_file.exists():
        try:
            with open(lex_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                raw_dict = data.get("lexicon", {})
                return {k: tuple(v) for k, v in raw_dict.items()}
        except Exception as e:
            logger.warning("Không thể nạp symptom_lexicon.yaml: %s", e)
    return {}


def _load_medical_acronyms() -> Dict[str, str]:
    """Tải từ điển viết tắt y khoa từ knowledge/shared_standards/medical_acronyms.yaml."""
    acr_file = Path(__file__).resolve().parents[3] / "knowledge" / "shared_standards" / "medical_acronyms.yaml"
    if acr_file.exists():
        try:
            with open(acr_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                return {k.strip().lower(): str(v).strip().lower() for k, v in data.get("acronyms", {}).items()}
        except Exception as e:
            logger.warning("Không thể nạp medical_acronyms.yaml: %s", e)
    return {}


MEDICAL_ACRONYMS: Dict[str, str] = _load_medical_acronyms()
_ACRONYM_PATTERN = (
    re.compile(r'\b(' + '|'.join(re.escape(k) for k in sorted(MEDICAL_ACRONYMS.keys(), key=lambda x: -len(x))) + r')\b', re.IGNORECASE)
    if MEDICAL_ACRONYMS else None
)


def expand_medical_acronyms(text: str) -> str:
    """Mở rộng các từ viết tắt y khoa thông dụng tiếng Việt sang dạng đầy đủ."""
    if not text or not _ACRONYM_PATTERN:
        return text
    return _ACRONYM_PATTERN.sub(lambda m: MEDICAL_ACRONYMS.get(m.group(0).lower(), m.group(0)), text)


# Từ điển đồng nghĩa lâm sàng cốt lõi tiếng Việt & tiếng Anh
CLINICAL_LEXICON: Dict[str, Tuple[str, str, str]] = _load_clinical_lexicon() or {
    # Thuật ngữ: (canonical_id, evidence_code, kind)
    # 1. Triệu chứng Sốt / Viêm
    "sốt cao": ("symp-fever", "E_91", "SYMPTOM"),
    "sốt": ("symp-fever", "E_91", "SYMPTOM"),
    "nóng sốt": ("symp-fever", "E_91", "SYMPTOM"),
    "thân nhiệt tăng": ("symp-fever", "E_91", "SYMPTOM"),
    "rét run": ("symp-fever", "E_91", "SYMPTOM"),
    "ớn lạnh": ("symp-fever", "E_91", "SYMPTOM"),
    "fever": ("symp-fever", "E_91", "SYMPTOM"),
    "febrile": ("symp-fever", "E_91", "SYMPTOM"),
    "chills": ("symp-fever", "E_91", "SYMPTOM"),

    # 2. Triệu chứng Ho & Đờm
    "ho khạc đờm mủ": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "ho khạc đờm đục": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "ho khạc đờm rỉ sắt": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "ho khạc đờm": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "ho có đờm": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "đờm mủ": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "đờm đục": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "đờm rỉ sắt": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "productive cough": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "purulent sputum": ("symp-productive-cough", "E_77", "SYMPTOM"),
    "ho khan": ("symp-cough", "E_201", "SYMPTOM"),
    "ho húng hắng": ("symp-cough", "E_201", "SYMPTOM"),
    "ho thành cơn": ("symp-cough", "E_201", "SYMPTOM"),
    "ho": ("symp-cough", "E_201", "SYMPTOM"),
    "cough": ("symp-cough", "E_201", "SYMPTOM"),

    # 3. Triệu chứng Hô hấp & Khó thở
    "khó thở khi gắng sức": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "khó thở khi nằm": ("symp-orthopnea-edema", "E_118", "SYMPTOM"),
    "khó thở khi nằm đầu bằng": ("symp-orthopnea-edema", "E_118", "SYMPTOM"),
    "khó thở kịch phát về đêm": ("symp-orthopnea-edema", "E_118", "SYMPTOM"),
    "khó thở cấp": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "khó thở": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "thở dốc": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "thở hụt hơi": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "thở nhanh": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "hụt hơi": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "tím tái": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "shortness of breath": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "dyspnea": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),
    "orthopnea": ("symp-orthopnea-edema", "E_118", "SYMPTOM"),
    "tachypnea": ("symp-dyspnea-hypoxemia", "E_66", "SYMPTOM"),

    # 4. Triệu chứng Đau ngực & Tim mạch
    "đau ngực tăng khi hít sâu": ("symp-pleuritic-pain", "E_220", "SYMPTOM"),
    "đau ngực kiểu màng phổi": ("symp-pleuritic-pain", "E_220", "SYMPTOM"),
    "đau nhói ngực khi hít sâu": ("symp-pleuritic-pain", "E_220", "SYMPTOM"),
    "đau thắt ngực": ("symp-crushing-chest-pain", "E_53", "SYMPTOM"),
    "đè nghẹt sau xương ức": ("symp-crushing-chest-pain", "E_53", "SYMPTOM"),
    "đau đè nghẹt sau xương ức": ("symp-crushing-chest-pain", "E_53", "SYMPTOM"),
    "đau tức ngực": ("symp-chest-pain", "E_53", "SYMPTOM"),
    "đau ngực": ("symp-chest-pain", "E_53", "SYMPTOM"),
    "tức ngực": ("symp-chest-pain", "E_53", "SYMPTOM"),
    "nặng ngực": ("symp-chest-pain", "E_53", "SYMPTOM"),
    "chest pain": ("symp-chest-pain", "E_53", "SYMPTOM"),
    "chest tightness": ("symp-chest-pain", "E_53", "SYMPTOM"),
    "angina": ("symp-crushing-chest-pain", "E_53", "SYMPTOM"),
    "pleuritic chest pain": ("symp-pleuritic-pain", "E_220", "SYMPTOM"),

    # 5. Triệu chứng Tuần hoàn & Phù
    "hồi hộp": ("symp-palpitations", "E_144", "SYMPTOM"),
    "đánh trống ngực": ("symp-palpitations", "E_144", "SYMPTOM"),
    "tim đập nhanh": ("symp-palpitations", "E_144", "SYMPTOM"),
    "mạch không đều": ("symp-palpitations", "E_144", "SYMPTOM"),
    "loạn nhịp tim": ("symp-palpitations", "E_144", "SYMPTOM"),
    "palpitations": ("symp-palpitations", "E_144", "SYMPTOM"),
    "phù 2 chi dưới": ("symp-orthopnea-edema", "E_151", "SYMPTOM"),
    "phù chân": ("symp-orthopnea-edema", "E_151", "SYMPTOM"),
    "phù mắt cá": ("symp-orthopnea-edema", "E_151", "SYMPTOM"),
    "sưng phù": ("symp-orthopnea-edema", "E_151", "SYMPTOM"),
    "edema": ("symp-orthopnea-edema", "E_151", "SYMPTOM"),
    "swelling": ("symp-orthopnea-edema", "E_151", "SYMPTOM"),

    # 6. Triệu chứng Thần kinh & Toàn thân
    "lú lẫn": ("symp-confusion-elderly", "E_159", "SYMPTOM"),
    "mất định hướng": ("symp-confusion-elderly", "E_159", "SYMPTOM"),
    "giảm tỉnh táo": ("symp-confusion-elderly", "E_159", "SYMPTOM"),
    "mê sảng": ("symp-confusion-elderly", "E_159", "SYMPTOM"),
    "confusion": ("symp-confusion-elderly", "E_159", "SYMPTOM"),
    "mệt mỏi": ("symp-fatigue", "E_147", "SYMPTOM"),
    "suy nhược": ("symp-fatigue", "E_147", "SYMPTOM"),
    "kiệt sức": ("symp-fatigue", "E_147", "SYMPTOM"),
    "fatigue": ("symp-fatigue", "E_147", "SYMPTOM"),
    "khàn tiếng": ("symp-hoarseness", "E_49", "SYMPTOM"),
    "mất giọng": ("symp-hoarseness", "E_49", "SYMPTOM"),
    "đau họng": ("symp-sore-throat", "E_48", "SYMPTOM"),
    "rát họng": ("symp-sore-throat", "E_48", "SYMPTOM"),
    "sore throat": ("symp-sore-throat", "E_48", "SYMPTOM"),

    # 7. Tiền sử Bệnh nền & Yếu tố nguy cơ (Antecedents)
    "tiền sử hút thuốc": ("ant-smoking", "E_204", "ANTECEDENT_RISK"),
    "hút thuốc lá": ("ant-smoking", "E_204", "ANTECEDENT_RISK"),
    "hút thuốc lào": ("ant-smoking", "E_204", "ANTECEDENT_RISK"),
    "smoking": ("ant-smoking", "E_204", "ANTECEDENT_RISK"),
    "tiền sử copd": ("ant-copd", "E_78", "ANTECEDENT_RISK"),
    "bệnh phổi tắc nghẽn mạn tính": ("ant-copd", "E_78", "ANTECEDENT_RISK"),
    "copd": ("ant-copd", "E_78", "ANTECEDENT_RISK"),
    "tiền sử hen": ("ant-asthma", "E_79", "ANTECEDENT_RISK"),
    "hen suyễn": ("ant-asthma", "E_79", "ANTECEDENT_RISK"),
    "hen phế quản": ("ant-asthma", "E_79", "ANTECEDENT_RISK"),
    "asthma": ("ant-asthma", "E_79", "ANTECEDENT_RISK"),
    "tiền sử tăng huyết áp": ("ant-htn", "E_95", "ANTECEDENT_RISK"),
    "tăng huyết áp": ("ant-htn", "E_95", "ANTECEDENT_RISK"),
    "hypertension": ("ant-htn", "E_95", "ANTECEDENT_RISK"),
    "tiền sử đái tháo đường": ("ant-diabetes", "E_106", "ANTECEDENT_RISK"),
    "đái tháo đường": ("ant-diabetes", "E_106", "ANTECEDENT_RISK"),
    "tiểu đường": ("ant-diabetes", "E_106", "ANTECEDENT_RISK"),
    "diabetes": ("ant-diabetes", "E_106", "ANTECEDENT_RISK"),
    "tiền sử rung nhĩ": ("ant-afib", "I48", "ANTECEDENT_RISK"),
    "rung nhĩ": ("ant-afib", "I48", "ANTECEDENT_RISK"),
    "atrial fibrillation": ("ant-afib", "I48", "ANTECEDENT_RISK"),
    "tiền sử suy tim": ("ant-heart-failure", "E_118", "ANTECEDENT_RISK"),
    "suy tim": ("ant-heart-failure", "E_118", "ANTECEDENT_RISK"),
    "heart failure": ("ant-heart-failure", "E_118", "ANTECEDENT_RISK")
}

# Regex nhận diện mệnh đề phủ định (NegEx triggers)
NEGATION_REGEX = re.compile(
    r'\b(không có|không|chưa từng|chưa có|không thấy|phủ nhận|chưa bao giờ|âm tính|loại trừ|không hề|no|denies|without|never had|rules out|negative for)\b',
    re.IGNORECASE
)

# Regex phân tách mệnh đề (Clause Splitters)
CLAUSE_SPLIT_REGEX = re.compile(
    r'[,;.\n]|\b(nhưng|tuy nhiên|song|nhưng lại|whereas|however|but)\b',
    re.IGNORECASE
)

# Regex nhận diện thời gian và mức độ
TIME_REGEX = re.compile(r'(\d+\s*(?:ngày|tuần|tháng|giờ|h|day|days|week|weeks))\b', re.IGNORECASE)
SEVERITY_REGEX = re.compile(r'\b(dữ dội|nặng|rất nặng|cấp tính|đột ngột|nhẹ|vừa|severe|acute|mild|moderate)\b', re.IGNORECASE)

class ClinicalNLPExtractor:
    """Bộ bóc tách và chuẩn hóa thực thể triệu chứng y khoa."""

    def __init__(self, custom_lexicon: Optional[Dict[str, Tuple[str, str, str]]] = None):
        self.lexicon = custom_lexicon or CLINICAL_LEXICON
        # Sắp xếp các cụm từ theo chiều dài giảm dần để ưu tiên cụm từ dài nhất trước (Longest Match First)
        self.sorted_terms = sorted(self.lexicon.keys(), key=lambda x: -len(x))
        if self.sorted_terms:
            self._term_pattern = re.compile(r'\b(' + '|'.join(re.escape(t) for t in self.sorted_terms) + r')\b')
        else:
            self._term_pattern = None

    def extract(self, text: str) -> ClinicalNLPResult:
        """Bóc tách triệu chứng, phát hiện phủ định và chuẩn hóa mã KG."""
        if not text or not text.strip():
            return ClinicalNLPResult(raw_text=text)

        positive_symptoms = []
        negated_symptoms = []
        positive_antecedents = []
        entities = []
        seen_codes: Set[str] = set()

        # 1. Phân chia văn bản thành các phân đoạn mệnh đề lâm sàng (đã mở rộng từ viết tắt y khoa)
        expanded_text = expand_medical_acronyms(text)
        clauses = CLAUSE_SPLIT_REGEX.split(expanded_text)

        for clause in clauses:
            if not clause:
                continue
            clause_clean = clause.strip().lower()
            if not clause_clean:
                continue

            # Kiểm tra xem mệnh đề có chứa từ ngữ phủ định hay không
            is_negated_clause = bool(NEGATION_REGEX.search(clause_clean))

            # Tìm thời gian và mức độ nếu có
            duration_match = TIME_REGEX.search(clause_clean)
            duration = duration_match.group(0) if duration_match else None
            severity_match = SEVERITY_REGEX.search(clause_clean)
            severity = severity_match.group(0) if severity_match else None

            # 2. Duyệt từ điển theo cơ chế Longest Match First qua precompiled regex đơn
            if self._term_pattern:
                matched_positions: List[Tuple[int, int]] = []
                for match in self._term_pattern.finditer(clause_clean):
                    term = match.group(0)
                    start, end = match.span()
                    if term not in self.lexicon:
                        continue
                    matched_positions.append((start, end))
                    canonical_id, ev_code, kind = self.lexicon[term]

                    entity = ExtractedEntity(
                        raw_term=term,
                        canonical_id=canonical_id,
                        evidence_code=ev_code,
                        is_negated=is_negated_clause,
                        duration=duration,
                        severity=severity,
                        confidence=0.98
                    )
                    entities.append(entity)

                    # Phân loại vào danh sách positive / negated
                    if is_negated_clause:
                        if ev_code not in negated_symptoms:
                            negated_symptoms.append(ev_code)
                    else:
                        if kind == "ANTECEDENT_RISK":
                            if ev_code not in positive_antecedents:
                                positive_antecedents.append(ev_code)
                        else:
                            if ev_code not in positive_symptoms:
                                positive_symptoms.append(ev_code)
                            if canonical_id not in positive_symptoms:
                                positive_symptoms.append(canonical_id)

        return ClinicalNLPResult(
            positive_symptoms=positive_symptoms,
            negated_symptoms=negated_symptoms,
            positive_antecedents=positive_antecedents,
            entities=entities,
            raw_text=text
        )

# Global default instance
clinical_nlp_extractor = ClinicalNLPExtractor()
NLPResult = ClinicalNLPResult


# -----------------------------------------------------------------------------
# Precompiled Regexes for NarrativeClinicalIntakeEngine (< 15ms latency target)
# -----------------------------------------------------------------------------
_INTAKE_BP_RE = re.compile(r'\b(?:HA|huyết áp|BP|blood pressure)[:\s]*(\d{2,3})\s*[/xX_]\s*(\d{2,3})\s*(?:mmHg)?\b', re.IGNORECASE)
_INTAKE_HR_RE = re.compile(r'\b(?:mạch|HR|nhịp tim|pulse)[:\s]*(\d{2,3})\s*(?:l/p|lần/phút|bpm|nhịp/phút)?\b', re.IGNORECASE)
_INTAKE_TEMP_RE = re.compile(r'\b(?:nhiệt độ|thân nhiệt|temp|t)[:\s]*(\d{2}(?:[.,]\d+)?)\s*(?:°C|C|độ C)?\b', re.IGNORECASE)
_INTAKE_SPO2_RE = re.compile(r'\b(?:SpO2|spo2|O2 sat)[:\s]*(\d{2,3})\s*%(?!\w)', re.IGNORECASE)
_INTAKE_RR_RE = re.compile(r'\b(?:nhịp thở|thở|RR|respiratory rate)[:\s]*(\d{1,2})\s*(?:l/p|lần/phút|cpm|bpm)?\b', re.IGNORECASE)

_INTAKE_CREAT_RE = re.compile(r'\b(?:creatinine|cr|creat)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:umol/L|µmol/L|mg/dL)?\b', re.IGNORECASE)
_INTAKE_EGFR_RE = re.compile(r'\b(?:eGFR|GFR)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:ml/min(?:/1\.73m2)?)?\b', re.IGNORECASE)
_INTAKE_GLUCOSE_RE = re.compile(r'\b(?:glucose|đường huyết|đường máu)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:mmol/L|mg/dL)?\b', re.IGNORECASE)
_INTAKE_K_RE = re.compile(r'\b(?:kali|K\+|potassium)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:mmol/L|mEq/L)?\b', re.IGNORECASE)
_INTAKE_NA_RE = re.compile(r'\b(?:natri|Na\+|sodium)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:mmol/L|mEq/L)?\b', re.IGNORECASE)
_INTAKE_HB_RE = re.compile(r'\b(?:Hb|Hgb|hemoglobin)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:g/dL|g/L)?\b', re.IGNORECASE)
_INTAKE_PLT_RE = re.compile(r'\b(?:tiểu cầu|PLT|platelets)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:G/L|k/uL|x10\^9/L)?\b', re.IGNORECASE)
_INTAKE_INR_RE = re.compile(r'\b(?:INR)[:\s]*(\d+(?:[.,]\d+)?)\b', re.IGNORECASE)
_INTAKE_LACTATE_RE = re.compile(r'\b(?:lactate)[:\s]*(\d+(?:[.,]\d+)?)\s*(?:mmol/L)?\b', re.IGNORECASE)

_COMORBIDITY_PATTERNS: List[Tuple[str, str]] = [
    (r'\b(tăng huyết áp|hypertension|tiền sử tha)\b', "Tăng huyết áp"),
    (r'\b(đái tháo đường|tiểu đường|diabetes|tiền sử đtđ)\b', "Đái tháo đường"),
    (r'\b(suy tim|heart failure)\b', "Suy tim"),
    (r'\b(xơ gan|cirrhosis)\b', "Xơ gan"),
    (r'\b(suy thận mạn|bệnh thận mạn|ckd|chronic kidney disease)\b', "Bệnh thận mạn"),
    (r'\b(bệnh phổi tắc nghẽn mạn tính|copd)\b', "COPD"),
    (r'\b(hen phế quản|hen suyễn|asthma)\b', "Hen phế quản"),
    (r'\b(gút|gout)\b', "Gút"),
    (r'\b(rung nhĩ|atrial fibrillation|afib)\b', "Rung nhĩ"),
    (r'\b(tai biến mạch máu não|đột quỵ cũ|tai biến cũ|stroke)\b', "Tai biến mạch máu não"),
    (r'\b(loét dạ dày|loét dạ dày tá tràng|viêm dạ dày|viêm loét dạ dày)\b', "Loét dạ dày tá tràng"),
]

_ALLERGY_LINE_RE = re.compile(r'(?:dị ứng|tiền sử dị ứng|allergy|allergic to)[:\s]*([^\n;.]+)', re.IGNORECASE)
_COMMON_ALLERGENS = ["penicillin", "amoxicillin", "ampicillin", "ciprofloxacin", "aspirin", "paracetamol", "cephalosporin", "nsaid", "sulfa", "cotrimoxazole"]

_COMMON_HOME_MEDS = [
    "metformin", "glimepiride", "gliclazide", "insulin",
    "amlodipine", "losartan", "enalapril", "captopril", "telmisartan", "bisoprolol", "metoprolol",
    "aspirin", "clopidogrel", "warfarin", "rivaroxaban", "dabigatran", "apixaban",
    "atorvastatin", "rosuvastatin", "simvastatin",
    "allopurinol", "febuxostat", "colchicine",
    "furosemide", "spironolactone",
    "omeprazole", "pantoprazole", "esomeprazole",
    "salbutamol", "budesonide", "formoterol",
]


class NarrativeClinicalIntakeEngine:
    """Bộ bóc tách bệnh án tự do đa chuyên khoa (Multi-Specialty Narrative Intake Engine).
    
    Phân tích toàn diện ghi chú lâm sàng tự do trong < 15ms:
    - Triệu chứng khẳng định & phủ định (NegEx).
    - Sinh hiệu nội dòng (inline vitals: BP, HR, Temp, SpO2, RR).
    - Cận lâm sàng nội dòng (inline labs: Creatinine, eGFR, Glucose, K, Na, Hb, PLT, INR, Lactate).
    - Tiền sử bệnh nền (Comorbidities).
    - Dị ứng thuốc (Allergies).
    - Thuốc ngoại trú đang dùng (Home Medications).
    """

    def __init__(self, extractor: Optional[ClinicalNLPExtractor] = None):
        self.extractor = extractor or clinical_nlp_extractor

    def parse_note(self, free_text: str) -> Dict[str, Any]:
        """Phân tích văn bản ghi chú bệnh án tự do sang cấu trúc dữ liệu lâm sàng chuẩn hoá."""
        text = str(free_text or "").strip()
        if not text:
            return {
                "positive_symptoms": [],
                "negated_symptoms": [],
                "inline_vitals": {},
                "inline_labs": {},
                "comorbidities": [],
                "allergies": [],
                "home_medications_atc": [],
                "raw_text": "",
            }

        # 1. Bóc tách triệu chứng qua ClinicalNLPExtractor (tự động mở rộng viết tắt + NegEx)
        expanded_input = expand_medical_acronyms(text)
        nlp_res = self.extractor.extract(expanded_input)

        # 2. Sinh hiệu nội dòng (Inline Vitals)
        vitals: Dict[str, Any] = {}
        bp_m = _INTAKE_BP_RE.search(text)
        if bp_m:
            vitals["sbp"] = int(bp_m.group(1))
            vitals["dbp"] = int(bp_m.group(2))
        hr_m = _INTAKE_HR_RE.search(text)
        if hr_m:
            vitals["hr"] = int(hr_m.group(1))
        temp_m = _INTAKE_TEMP_RE.search(text)
        if temp_m:
            vitals["temp"] = float(temp_m.group(1).replace(",", "."))
        spo2_m = _INTAKE_SPO2_RE.search(text)
        if spo2_m:
            vitals["spo2"] = int(spo2_m.group(1))
        rr_m = _INTAKE_RR_RE.search(text)
        if rr_m:
            vitals["rr"] = int(rr_m.group(1))

        # 3. Cận lâm sàng nội dòng (Inline Labs)
        labs: Dict[str, float] = {}
        for lab_key, rgx in [
            ("creatinine", _INTAKE_CREAT_RE),
            ("egfr", _INTAKE_EGFR_RE),
            ("glucose", _INTAKE_GLUCOSE_RE),
            ("k", _INTAKE_K_RE),
            ("na", _INTAKE_NA_RE),
            ("hb", _INTAKE_HB_RE),
            ("platelets", _INTAKE_PLT_RE),
            ("inr", _INTAKE_INR_RE),
            ("lactate", _INTAKE_LACTATE_RE),
        ]:
            m = rgx.search(text)
            if m:
                try:
                    labs[lab_key] = float(m.group(1).replace(",", "."))
                except ValueError:
                    pass

        # 4. Tiền sử bệnh nền (Comorbidities)
        text_lower = text.lower()
        comorbidities: List[str] = []
        for pat, label in _COMORBIDITY_PATTERNS:
            if re.search(pat, text_lower):
                if label not in comorbidities:
                    comorbidities.append(label)

        # 5. Dị ứng thuốc (Allergies)
        allergies: List[str] = []
        allergy_m = _ALLERGY_LINE_RE.search(text)
        if allergy_m:
            allergy_snippet = allergy_m.group(1).lower()
            for ag in _COMMON_ALLERGENS:
                if ag in allergy_snippet:
                    cap = ag.capitalize()
                    if cap not in allergies:
                        allergies.append(cap)
            if not allergies:
                # Lấy trực tiếp từ ngắn được ghi nhận
                cand = allergy_m.group(1).strip()
                if cand and cand.lower() not in ("không", "chưa phát hiện", "không rõ", "none", "no"):
                    allergies.append(cand.title())
        else:
            for ag in _COMMON_ALLERGENS:
                if f"dị ứng {ag}" in text_lower or f"allergic to {ag}" in text_lower:
                    cap = ag.capitalize()
                    if cap not in allergies:
                        allergies.append(cap)

        # 6. Thuốc ngoại trú (Home Medications)
        home_meds: List[str] = []
        for drug in _COMMON_HOME_MEDS:
            if re.search(rf"\b{re.escape(drug)}\b", text_lower):
                cap_drug = drug.capitalize()
                if cap_drug not in home_meds:
                    home_meds.append(cap_drug)

        return {
            "positive_symptoms": nlp_res.positive_symptoms,
            "negated_symptoms": nlp_res.negated_symptoms,
            "inline_vitals": vitals,
            "inline_labs": labs,
            "comorbidities": comorbidities,
            "allergies": allergies,
            "home_medications_atc": home_meds,
            "raw_text": text,
        }


narrative_clinical_intake_engine = NarrativeClinicalIntakeEngine()

