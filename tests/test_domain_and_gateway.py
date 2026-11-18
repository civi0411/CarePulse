"""
Tests for Phase 2: Domain Models, Unified PII Redactor, and LLM Gateway.
"""
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    LabValue,
    VitalSigns,
)
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.llm.gateway import MockLLMGateway


def test_domain_encounter_models():
    vitals = VitalSigns(temp=38.5, hr=102, sbp=120, dbp=80, rr=24, spo2=94)
    assert vitals.temp == 38.5
    assert vitals.to_dict()["hr"] == 102

    lab = LabValue(code="1988-5", name="CRP", value=86.0, unit="mg/L", flag="high")
    assert lab.name == "CRP"
    assert lab.flag == "high"

    diag = ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi", is_primary=True, probability=0.88, source_id="src-by-cap-2020")
    assert diag.icd10 == "J18.9"

    order = ClinicalOrder(item_name="Ceftriaxone 2g IV", dose="2g", route="IV")
    assert order.item_name == "Ceftriaxone 2g IV"

    enc = Encounter(
        encounter_id="enc-001",
        patient_id="V2611-0042",
        patient_name="Nguyễn Văn An",
        age=67,
        vitals=vitals.to_dict(),
        primary_diagnosis=diag,
        orders=[order]
    )
    assert enc.patient_name == "Nguyễn Văn An"
    assert len(enc.orders) == 1


def test_llm_gateway_airlock_redaction():
    """Kiểm tra Bất biến số 4: LLM Gateway tự động khử PII trước khi gọi mô hình."""
    captured = {}

    class TestSpyGateway(MockLLMGateway):
        def _do_generate(self, prompt: str, system_prompt: str) -> str:
            captured["prompt"] = prompt
            captured["system"] = system_prompt
            return "ok"

    gateway = TestSpyGateway()
    raw_prompt = "Bệnh nhân Trần Thị Lan, SĐT 0912345678, CCCD 012345678901, cần tư vấn đơn thuốc"
    raw_system = "Hỗ trợ khám cho bệnh nhân Lê Văn Hoàng tại phòng khám"

    res = gateway.generate(prompt=raw_prompt, system_prompt=raw_system)
    assert res == "ok"
    # Kiểm tra Airlock đã che giấu PII
    assert "Trần Thị Lan" not in captured["prompt"]
    assert "0912345678" not in captured["prompt"]
    assert "012345678901" not in captured["prompt"]
    assert "Lê Văn Hoàng" not in captured["system"]

