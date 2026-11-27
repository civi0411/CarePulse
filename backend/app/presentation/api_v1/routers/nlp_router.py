"""Clinical NLP Router."""
from fastapi import APIRouter
from pydantic import BaseModel

from core.agents.clinical_facades import nlp_facade

router = APIRouter(prefix="/api/v1/clinical/nlp", tags=["5. Đồ thị Tri thức & NLP Lâm sàng"])


class NLPExtractRequest(BaseModel):
    text: str


@router.post("/extract")
def extract_clinical_nlp(req: NLPExtractRequest):
    """Bóc tách thực thể triệu chứng tự do và phủ định (Medical NegEx)."""
    return nlp_facade.extract(req.text)

