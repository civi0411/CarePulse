"""Clinical NLP Router."""
from fastapi import APIRouter
from pydantic import BaseModel

from core.clinical_domains.doctor.nlp import clinical_nlp_extractor

router = APIRouter(prefix="/api/v1/clinical/nlp", tags=["clinical-nlp"])


class NLPExtractRequest(BaseModel):
    text: str


@router.post("/extract")
def extract_clinical_nlp(req: NLPExtractRequest):
    """Bóc tách thực thể triệu chứng tự do và phủ định (Medical NegEx)."""
    res = clinical_nlp_extractor.extract(req.text)
    return {
        "raw_text": req.text,
        "positive_symptoms": res.positive_symptoms,
        "negated_symptoms": res.negated_symptoms,
        "positive_antecedents": res.positive_antecedents,
        "entities": [
            {
                "raw_term": e.raw_term,
                "canonical_id": e.canonical_id,
                "evidence_code": e.evidence_code,
                "is_negated": e.is_negated,
                "duration": e.duration,
                "severity": e.severity,
                "confidence": e.confidence
            }
            for e in res.entities
        ]
    }

