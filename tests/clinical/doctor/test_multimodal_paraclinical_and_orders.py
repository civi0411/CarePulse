"""
Unit and Integration Tests for Multi-Modal Paraclinical Investigations and Indication-Driven Orders.
Kiểm tra toàn diện hệ thống Cận Lâm Sàng đa mô thức theo chỉ định:
1. Máu (CBC, CRP, Sinh hóa, Khí máu ABG, Troponin)
2. Nước tiểu & Thận (Tổng phân tích 10 thông số, UPCR, Tỷ trọng)
3. Vi sinh & Kháng sinh đồ (Nhuộm Gram, Nuôi cấy, Định danh, AST MIC S/I/R)
4. Chẩn đoán hình ảnh (X-quang ngực thẳng CXR, Siêu âm Doppler, Siêu âm thai, Siêu âm bụng)
5. Thăm dò chức năng (Điện tâm đồ ECG 12 chuyển đạo, Nội soi EGD)
6. Chuỗi liên kết chỉ định (ServiceRequest -> DiagnosticReport / AST).
"""
import pytest
from core.domain.encounter import (
    Encounter,
    LabValue,
    ServiceRequest,
    DiagnosticReport,
    MicrobiologyAST,
)
from core.infrastructure.repositories.sqlite_encounter_repo import sqlite_encounter_repository
from core.agents.blackboard import EncounterBlackboard
from core.clinical_domains.nursing.ward.service import WardService
from core.clinical_domains.nursing.ward.chat import CaseTools


def test_domain_multimodal_entities():
    """Kiểm tra tính hợp lệ của các Entity cận lâm sàng đa mô thức."""
    sr = ServiceRequest(
        request_id="req-test-cxr",
        encounter_id="enc-test",
        service_code="36554-4",
        service_name="X-quang ngực thẳng PA",
        modality="imaging",
        category="Chẩn đoán hình ảnh",
        priority="STAT",
        clinical_indication="Sốt, ho đờm đục, rale ẩm đáy phổi",
        ordered_by="BS. Test",
        status="REPORTED"
    )
    assert sr.priority == "STAT"
    assert sr.modality == "imaging"

    dr = DiagnosticReport(
        report_id="rep-test-cxr",
        encounter_id="enc-test",
        request_id="req-test-cxr",
        modality="imaging",
        report_title="Kết quả X-quang ngực",
        findings="Thâm nhiễm đông đặc phế nang thùy dưới phổi phải, có phế quản hơi đồ",
        impression="Viêm phổi thùy dưới phổi phải",
        performer_name="BS. CĐHA",
        data_json={"consolidation": True}
    )
    assert dr.impression == "Viêm phổi thùy dưới phổi phải"
    assert dr.data_json["consolidation"] is True

    ast = MicrobiologyAST(
        organism_name="Streptococcus pneumoniae",
        specimen="Đờm",
        colony_count="> 10^5 CFU/mL",
        antibiotic_name="Ceftriaxone",
        mic_value=0.5,
        interpretation="S"
    )
    assert ast.interpretation == "S"
    assert ast.mic_value == 0.5

    lab = LabValue(
        code="2888-6",
        name="Protein niệu",
        text_value="3+ (3.0 g/L)",
        value=3.0,
        unit="g/L",
        flag="critical",
        modality="urine_lab",
        specimen="Nước tiểu giữa dòng"
    )
    assert lab.modality == "urine_lab"
    assert lab.text_value == "3+ (3.0 g/L)"


def test_sqlite_repository_loads_multimodal_data():
    """Kiểm tra SqliteEncounterRepository nạp đầy đủ cận lâm sàng đa mô thức của ca Nguyễn Văn An."""
    sqlite_encounter_repository.clear_cache()
    enc = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    assert enc is not None
    assert enc.patient_name == "Nguyễn Văn An"

    # 1. Kiểm tra Service Requests
    assert len(enc.service_requests) >= 4
    modalities = {sr.modality for sr in enc.service_requests}
    assert "imaging" in modalities
    assert "functional" in modalities
    assert "microbiology" in modalities
    assert "blood_lab" in modalities

    # Kiểm tra chỉ định cấy máu STAT trước kháng sinh
    bc_req = next((sr for sr in enc.service_requests if "Cấy máu" in sr.service_name), None)
    assert bc_req is not None
    assert bc_req.priority == "STAT"
    assert "trước" in bc_req.clinical_indication.lower()

    # 2. Kiểm tra Diagnostic Reports
    assert len(enc.diagnostic_reports) >= 2
    img_reports = enc.get_imaging_reports()
    assert len(img_reports) >= 1
    assert "phổi" in img_reports[0].findings.lower()
    assert "viêm phổi" in img_reports[0].impression.lower()

    func_reports = enc.get_functional_reports()
    assert len(func_reports) >= 1
    assert "rung nhĩ" in func_reports[0].impression.lower()
    assert func_reports[0].data_json.get("qtc_ms") is not None

    # 3. Kiểm tra Microbiology AST
    assert len(enc.microbiology_ast) >= 4
    clarithro = next((a for a in enc.microbiology_ast if a.antibiotic_name == "Clarithromycin"), None)
    assert clarithro is not None
    assert clarithro.interpretation == "R"  # Kháng macrolide

    ceftri = next((a for a in enc.microbiology_ast if a.antibiotic_name == "Ceftriaxone"), None)
    assert ceftri is not None
    assert ceftri.interpretation == "S"  # Nhạy Ceftriaxone


def test_urinalysis_and_preeclampsia_dataset():
    """Kiểm tra xét nghiệm nước tiểu và chẩn đoán thai kỳ ở sản phụ Tiền sản giật."""
    sqlite_encounter_repository.clear_cache()
    enc = sqlite_encounter_repository.get_by_id("enc-V2611-0205-01")
    assert enc is not None
    assert enc.is_pregnant is True

    # Kiểm tra UPCR và Protein niệu
    urine_labs = enc.get_urinalysis_labs()
    assert "upcr" in urine_labs or "34534-8" in urine_labs
    upcr_val = urine_labs.get("upcr") or urine_labs.get("34534-8", {}).get("value")
    assert float(upcr_val) >= 0.3  # Tiêu chuẩn chẩn đoán tiền sản giật (UPCR >= 0.3)

    # Kiểm tra Siêu âm thai Doppler và Non-Stress Test
    assert len(enc.diagnostic_reports) >= 2
    fetal_us = next((dr for dr in enc.diagnostic_reports if "Siêu âm Thai" in dr.report_title), None)
    assert fetal_us is not None
    assert "Doppler" in fetal_us.findings

    nst = next((dr for dr in enc.diagnostic_reports if "Monitoring" in dr.report_title or "NST" in dr.report_title), None)
    assert nst is not None
    assert "Reactive" in nst.impression


def test_acute_coronary_and_dka_multimodal():
    """Kiểm tra ca Nhồi máu cơ tim (ECG, Troponin) và ca Nhiễm toan ceton DKA (Khí máu ABG, Ceton)."""
    sqlite_encounter_repository.clear_cache()

    # Ca Nhồi máu cơ tim
    enc_mi = sqlite_encounter_repository.get_by_id("enc-V2611-0208-01")
    assert enc_mi is not None
    ecg_report = next((dr for dr in enc_mi.diagnostic_reports if "Điện tâm đồ" in dr.report_title), None)
    assert ecg_report is not None
    assert "NSTEMI" in ecg_report.impression or "thiếu máu cơ tim" in ecg_report.impression.lower()
    assert enc_mi.lab_results.get("troponin_i") is not None or "67151-1" in enc_mi.lab_results

    # Ca DKA
    enc_dka = sqlite_encounter_repository.get_by_id("enc-V2611-0210-01")
    assert enc_dka is not None
    abg_report = next((dr for dr in enc_dka.diagnostic_reports if "Khí máu" in dr.report_title), None)
    assert abg_report is not None
    assert "toan chuyển hóa" in abg_report.impression.lower() or "dka" in abg_report.impression.lower()
    assert abg_report.data_json.get("anion_gap") > 12


def test_ward_chat_paraclinical_routing():
    """Kiểm tra định tuyến câu hỏi tự nhiên về Cận lâm sàng trong Ward Chat."""
    ward = WardService()
    tools = CaseTools(ward, "ca-01")

    # Kiểm tra nhận diện cụm từ
    assert CaseTools.route("Cho tôi xem kết quả X-quang phổi của bệnh nhân") == "paraclinical"
    assert CaseTools.route("Điện tim ECG ghi nhận điều gì?") == "paraclinical"
    assert CaseTools.route("Kháng sinh đồ và vi sinh cấy đờm ra con gì?") == "paraclinical"
    assert CaseTools.route("Các chỉ định cận lâm sàng đã làm") == "paraclinical"

    # Kiểm tra phản hồi
    res = tools.answer("paraclinical")
    assert res["kind"] == "case"
    assert res["view"] == "paraclinical"
    assert "Khoa Xét nghiệm" in res["headline"] or "Cận lâm sàng" in res["headline"]
    assert len(res["service_requests"]) >= 4
    assert len(res["diagnostic_reports"]) >= 2
    assert len(res["microbiology_ast"]) >= 4
    assert len(res["blood_labs"]) >= 5


def test_blackboard_preserves_multimodal_data():
    """Kiểm tra EncounterBlackboard nạp và giữ nguyên vẹn dữ liệu cận lâm sàng đa mô thức."""
    sqlite_encounter_repository.clear_cache()
    enc = sqlite_encounter_repository.get_by_id("enc-V2611-0042-01")
    bb = EncounterBlackboard.from_encounter(enc)

    assert len(bb.service_requests) == len(enc.service_requests)
    assert len(bb.diagnostic_reports) == len(enc.diagnostic_reports)
    assert len(bb.microbiology_ast) == len(enc.microbiology_ast)

