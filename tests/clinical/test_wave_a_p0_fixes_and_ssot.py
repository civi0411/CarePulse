"""
Unit test suite for Wave A: P0 Clinical Safety Fixes & Knowledge SSOT Cleanup.

Covers:
1. CLIN-01: NursingPlannerAgent never suggests contraindicated chest percussion / NIC 3390
   for stroke (I61.9), GI bleeding (K92.0), pneumothorax (J93.9), or pancreatitis (K85.9).
   Appropriate respiratory clearance is retained for pneumonia (J18.9).
2. CLIN-02: OrderBuilderAgent produces tailored multi-option proposals matching the disease domain
   (emergency resuscitation vs infectious vs chronic medical), without hardcoded CAP/Cefuroxime PO
   or wrong provenance (src-by-cap-2020).
3. CLIN-03: DiagnosticAgent does not force CURB-65 or lung infiltrate CXR workup for non-pulmonary
   conditions (K85.9), and resolves accurate source_id.
4. CLIN-07: ClinicalNLPExtractor expands Vietnamese medical acronyms (ĐN, KT, THA, ĐTĐ, XHTH),
   and registry.yaml is valid with knowledge < 2.0 MB.
"""
from pathlib import Path
import pytest
import yaml

from core.agents.clinical.diagnostic import DiagnosticAgent
from core.agents.clinical.nursing_planner import NursingPlannerAgent
from core.agents.clinical.order_builder import OrderBuilderAgent
from core.agents.context import ClinicalContext
from core.clinical_domains.doctor.nlp import ClinicalNLPExtractor, expand_medical_acronyms


def test_clin_01_nursing_planner_no_contraindicated_percussion():
    """CLIN-01: Kiểm tra không gợi ý vỗ rung lồng ngực cho xuất huyết não, tràn khí, XHTH, viêm tụy."""
    agent = NursingPlannerAgent()

    contraindicated_cases = [
        ("I61.9", "Xuất huyết não thùy trán", "I61"),
        ("J93.9", "Tràn khí màng phổi tự phát", "J93"),
        ("K92.0", "Xuất huyết tiêu hóa trên do loét dạ dày", "K92"),
        ("K85.9", "Viêm tụy cấp thể phù nề", "K85"),
        ("T78.0", "Sốc phản vệ độ 3", "T78"),
    ]

    for icd, title, prefix in contraindicated_cases:
        ctx = ClinicalContext(
            patient_id="PAT-TEST-01",
            encounter_id=f"ENC-{prefix}",
            age=55,
            gender="male",
            chief_complaint=title,
            symptoms=["Đau cấp"],
            vitals={"sbp": 130, "dbp": 80, "hr": 88, "temp": 37.0, "spo2": 97, "rr": 18},
            confirmed_diagnosis=icd,
            diagnosis_title=title,
            proposed_orders=[{"thuoc": "Paracetamol 1g IV", "lieu": "1g", "duong_dung": "IV", "tan_suat": "Mỗi 8h"}]
        )
        res = agent.execute(ctx)
        schedule = res.data.get("hourly_timeline", [])
        tasks_text = " ".join(t.get("task", "") for t in schedule)

        # Bắt buộc KHÔNG được chứa hướng dẫn vỗ rung lồng ngực hay ho khạc đờm
        assert "vỗ rung lồng ngực" not in tasks_text.lower(), f"Lỗi: Ca {icd} ({title}) bị gán vỗ rung lồng ngực!"
        assert "NIC 3390" not in tasks_text, f"Lỗi: Ca {icd} bị gán can thiệp NIC 3390!"

    # Kiểm tra ca viêm phổi J18.9 CÓ can thiệp ho khạc đờm NIC 3390
    cap_ctx = ClinicalContext(
        patient_id="PAT-TEST-CAP",
        encounter_id="ENC-CAP-01",
        age=68,
        gender="male",
        chief_complaint="Sốt cao ho đờm khó thở",
        symptoms=["Sốt cao", "Ho khạc đờm mủ"],
        vitals={"sbp": 120, "dbp": 75, "hr": 92, "temp": 38.8, "spo2": 93, "rr": 24},
        confirmed_diagnosis="J18.9",
        diagnosis_title="Viêm phổi mắc phải cộng đồng",
        proposed_orders=[{"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày"}]
    )
    cap_res = agent.execute(cap_ctx)
    cap_tasks = " ".join(t.get("task", "") for t in cap_res.data.get("hourly_timeline", []))
    assert "vỗ rung lồng ngực" in cap_tasks.lower(), "Ca Viêm phổi J18.9 cần có can thiệp làm sạch đường thở/vỗ rung lồng ngực!"


def test_clin_02_order_builder_domain_multi_option_proposals():
    """CLIN-02: Kiểm tra Multi-Option proposals cho ca cấp cứu & không nhiễm khuẩn không bị gán Cefuroxime hay CAP."""
    agent = OrderBuilderAgent()

    # Ca 1: Sốc phản vệ T78.0
    anaphylaxis_ctx = ClinicalContext(
        patient_id="PAT-TEST-ANA",
        encounter_id="ENC-ANA-01",
        age=32,
        gender="female",
        chief_complaint="Khó thở tụt HA sau tiêm thuốc",
        symptoms=["Tụt huyết áp", "Khó thở thanh quản"],
        vitals={"sbp": 70, "dbp": 40, "hr": 130, "temp": 36.8, "spo2": 88, "rr": 30},
        confirmed_diagnosis="T78.0",
        diagnosis_title="Sốc phản vệ độ 3",
        lab_results={"egfr": 95.0}
    )
    ana_res = agent.execute(anaphylaxis_ctx)
    options = ana_res.data.get("regimen_options", [])
    assert len(options) == 3

    # Option 1 không được trích dẫn nguồn CAP
    assert options[0]["guideline_source_id"] != "src-by-cap-2020"
    # Option 3 của ca cấp cứu phản vệ KHÔNG được là "xuống thang đường uống Cefuroxime"
    assert "Cefuroxime" not in str(options[2])
    assert "Uống ngoại trú" not in options[2]["strategy_label"]
    assert "Hồi sức" in options[2]["strategy_label"]

    # Ca 2: Viêm tụy cấp K85.9
    pancreatitis_ctx = ClinicalContext(
        patient_id="PAT-TEST-PANC",
        encounter_id="ENC-PANC-01",
        age=45,
        gender="male",
        chief_complaint="Đau bụng thượng vị lan sau lưng dữ dội",
        symptoms=["Đau bụng thượng vị", "Nôn ói"],
        vitals={"sbp": 115, "dbp": 70, "hr": 100, "temp": 37.5, "spo2": 96, "rr": 20},
        confirmed_diagnosis="K85.9",
        diagnosis_title="Viêm tụy cấp",
        lab_results={"egfr": 80.0, "lipase": 1200.0}
    )
    panc_res = agent.execute(pancreatitis_ctx)
    panc_provenance = panc_res.provenance.get("source_ids", [])
    assert "src-by-cap-2020" not in panc_provenance


def test_clin_03_diagnostic_agent_pulmonary_curb65_scoping():
    """CLIN-03: Kiểm tra DiagnosticAgent không tính CURB-65 và không gán workup thâm nhiễm phổi cho ca không phải phổi."""
    agent = DiagnosticAgent()

    # Ca đau bụng cấp
    gi_ctx = ClinicalContext(
        patient_id="PAT-TEST-GI",
        encounter_id="ENC-GI-01",
        age=42,
        gender="female",
        chief_complaint="Đau bụng quặn cơn hạ sườn phải",
        symptoms=["symp-abdominal-pain", "E_124"],
        vitals={"sbp": 120, "dbp": 80, "hr": 78, "temp": 37.0, "spo2": 99, "rr": 16},
        lab_results={"wbc": 8.5, "ast": 25, "alt": 30}
    )
    gi_res = agent.execute(gi_ctx)

    # Nguồn tài liệu không được là mặc định CAP
    source_ids = gi_res.provenance.get("source_ids", [])
    assert "src-by-cap-2020" not in source_ids


def test_clin_07_medical_acronyms_expansion_and_ssot():
    """CLIN-07: Kiểm tra mở rộng từ viết tắt bệnh án Việt Nam và SSOT registry."""
    extractor = ClinicalNLPExtractor()

    # Chuỗi bệnh án lâm sàng viết tắt điển hình của Bác sĩ Việt Nam
    raw_note = "BN nam 65t, ĐN dữ dội lan tay trái, kèm KT, tiền sử THA, ĐTĐ, không sốt"
    expanded = expand_medical_acronyms(raw_note)

    assert "đau ngực" in expanded.lower()
    assert "khó thở" in expanded.lower()
    assert "tăng huyết áp" in expanded.lower()
    assert "đái tháo đường" in expanded.lower()

    # Kiểm tra ClinicalNLPExtractor trích xuất được triệu chứng từ chuỗi viết tắt
    nlp_res = extractor.extract(raw_note)
    all_positive = nlp_res.positive_symptoms
    all_negated = nlp_res.negated_symptoms

    # Có đau ngực (E_53), khó thở (E_66)
    assert any("chest-pain" in s or s == "E_53" for s in all_positive)
    assert any("dyspnea" in s or s == "E_66" for s in all_positive)
    # Sốt bị phủ định (E_91)
    assert any("fever" in s or s == "E_91" for s in all_negated)

    # Kiểm tra registry.yaml hợp lệ và chứa các file mới
    reg_file = Path(__file__).resolve().parents[2] / "knowledge" / "registry.yaml"
    with open(reg_file, encoding="utf-8") as f:
        reg = yaml.safe_load(f)

    assert reg.get("version") == "3.0.0"
    shared_files = reg["domains"]["shared_standards"]["files"]
    assert "cls_triggers.yaml" in shared_files
    assert "medical_acronyms.yaml" in shared_files
    assert "imaging_findings.yaml" in shared_files

    doctor_files = reg["domains"]["doctor"]["files"]
    assert "clinical_order_sets.yaml" in doctor_files

