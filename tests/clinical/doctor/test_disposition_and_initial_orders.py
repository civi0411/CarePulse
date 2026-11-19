"""
Unit & Integration Tests for CarePulse Clinical Triage, Disposition Engine & Prerequisite Orders.
Kiểm tra:
1. Nạp và xác thực 10 thẻ bệnh chuẩn hóa (Disease Cards).
2. Đánh giá phân tầng điều trị chính xác (Ngoại trú, Nội trú, ICU).
3. Thiết lập y lệnh tiên quyết: Cận lâm sàng bắt buộc trước điều trị, Thuốc kinh nghiệm tuyến 1, và Giám sát điều dưỡng.
4. Tích hợp Lưới an toàn tiền định: Chặn tương tác Warfarin và thay thế phác đồ an toàn.
5. Làm giàu Knowledge Graph với các cạnh REQUIRES_PREREQUISITE_WORKUP và RECOMMENDS_INITIAL_ORDER.
"""
from __future__ import annotations

import pytest

from core.clinical_domains.doctor.disposition import (
    DispositionEngine,
    load_disease_card,
)
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder
from core.clinical_domains.doctor.hybrid_pipeline import (
    FilterContext,
    get_hybrid_pipeline,
)
from core.infrastructure.kg.builder import build_knowledge_graph


def test_load_all_ten_disease_cards():
    """Kiểm tra toàn bộ 10 thẻ bệnh chuẩn hóa đều nạp thành công và có cấu trúc hợp lệ."""
    expected_codes = [
        "J18.9", "O14.9", "O24.4", "N17.9", "E87.5",
        "I21.9", "I26.9", "A41.9", "N39.0", "E10.1"
    ]
    for code in expected_codes:
        card = load_disease_card(code)
        assert card is not None, f"Không nạp được Disease Card cho {code}"
        assert card["condition_icd10"] == code
        assert "condition_name_vi" in card
        assert "disposition_criteria" in card
        assert "prerequisite_workup" in card
        assert "candidate_orders" in card
        assert "evidence" in card
        assert len(card["evidence"]) >= 1


def test_disposition_cap_curb65_triage():
    """Kiểm tra phân tầng điều trị Viêm phổi cộng đồng (J18.9) theo CURB-65."""
    engine = DispositionEngine()

    # Ca 1: Trẻ tuổi, sinh hiệu bình thường, Urea bình thường -> CURB-65 = 0 -> NGOẠI TRÚ
    out_dec = engine.evaluate(
        condition_icd10="J18.9",
        vitals={"rr": 18, "sbp": 120, "dbp": 80, "spo2": 97},
        labs={"urea": 4.5},
        age=35,
        symptoms=["symp-cough", "symp-fever"],
    )
    assert out_dec.recommendation == "OUTPATIENT"
    assert out_dec.severity_tier == "LOW"

    # Ca 2: Cao tuổi (70t), Urea 8.5 mmol/L -> CURB-65 = 2 -> NỘI TRÚ
    ward_dec = engine.evaluate(
        condition_icd10="J18.9",
        vitals={"rr": 22, "sbp": 115, "dbp": 75, "spo2": 93},
        labs={"urea": 8.5},
        age=70,
        symptoms=["symp-cough", "symp-fever", "symp-dyspnea"],
    )
    assert ward_dec.recommendation == "INPATIENT_WARD"
    assert ward_dec.severity_tier == "MODERATE"

    # Ca 3: Lú lẫn, thở nhanh 32 l/p, SpO2 87% -> CURB-65 >= 3 hoặc Cờ đỏ suy hô hấp -> ICU
    icu_dec = engine.evaluate(
        condition_icd10="J18.9",
        vitals={"rr": 34, "sbp": 85, "dbp": 55, "spo2": 86, "gcs": 13},
        labs={"urea": 12.0},
        age=75,
        symptoms=["symp-cough", "symp-fever", "symp-confusion"],
    )
    assert icu_dec.recommendation == "ICU_ADMISSION"
    assert icu_dec.severity_tier in ["HIGH", "CRITICAL"]


def test_disposition_pre_eclampsia_triage():
    """Kiểm tra phân tầng điều trị Tiền sản giật (O14.9)."""
    engine = DispositionEngine()

    # Tiền sản giật nhẹ -> Bắt buộc nhập viện khoa Sản theo dõi (INPATIENT_WARD)
    ward_dec = engine.evaluate(
        condition_icd10="O14.9",
        vitals={"sbp": 145, "dbp": 95},
        labs={"platelets": 180},
        is_pregnant=True,
        symptoms=["symp-edema"],
    )
    assert ward_dec.recommendation == "INPATIENT_WARD"

    # Tiền sản giật có dấu hiệu nặng (HA >= 160/110, đau đầu dữ dội) -> ICU_ADMISSION
    icu_dec = engine.evaluate(
        condition_icd10="O14.9",
        vitals={"sbp": 175, "dbp": 115},
        labs={"platelets": 85},
        is_pregnant=True,
        symptoms=["symp-headache", "symp-visual-disturbance"],
    )
    assert icu_dec.recommendation == "ICU_ADMISSION"
    assert icu_dec.severity_tier == "CRITICAL"


def test_disposition_hyperkalemia_and_ami_critical():
    """Kiểm tra phân tầng Tăng Kali máu và Nhồi máu cơ tim cấp."""
    engine = DispositionEngine()

    # K+ = 6.8 mmol/L -> Cờ đỏ cấp cứu tối cấp -> ICU
    k_dec = engine.evaluate(
        condition_icd10="E87.5",
        labs={"potassium": 6.8},
        symptoms=["symp-muscle-weakness"],
    )
    assert k_dec.recommendation == "ICU_ADMISSION"
    assert k_dec.severity_tier == "CRITICAL"

    # Nhồi máu cơ tim I21.9 -> Bắt buộc ICU / Cathlab
    ami_dec = engine.evaluate(
        condition_icd10="I21.9",
        symptoms=["symp-retrosternal-chest-pain"],
    )
    assert ami_dec.recommendation == "ICU_ADMISSION"


def test_initial_orders_builder_prerequisites_and_nursing():
    """Kiểm tra khởi tạo y lệnh tiên quyết cận lâm sàng và giám sát điều dưỡng."""
    builder = InitialOrdersBuilder()
    res = builder.build(condition_icd10="J18.9", disposition="INPATIENT_WARD")

    assert res.condition_icd10 == "J18.9"
    assert res.disposition == "INPATIENT_WARD"

    # Phải có cấy máu được gắn cờ pre_medication_mandatory
    bc_order = next((w for w in res.workup_orders if w.get("loinc") == "600-7"), None)
    assert bc_order is not None, "Thiếu y lệnh cấy máu 2 vị trí"
    assert bc_order.get("pre_medication_mandatory") is True

    # Phải có phác đồ kháng sinh Ceftriaxone đường tĩnh mạch
    ceft_order = next((t for t in res.treatment_orders if "ceftriaxone" in t.get("drug_generic", "").lower()), None)
    assert ceft_order is not None, "Thiếu y lệnh Ceftriaxone IV"
    assert ceft_order.get("route") == "IV"

    # Phải có y lệnh điều dưỡng theo dõi SpO2
    assert "oxygen_goal" in res.nursing_orders
    assert "94%" in res.nursing_orders["oxygen_goal"]


def test_initial_orders_builder_warfarin_safety_substitution():
    """Kiểm tra phanh an toàn tự động thay thế Levofloxacin khi bệnh nhân dùng Warfarin."""
    builder = InitialOrdersBuilder()

    # Giả lập ca nặng ở ICU nhưng đang dùng Warfarin
    res = builder.build(
        condition_icd10="J18.9",
        disposition="ICU_ADMISSION",
        active_meds=["warfarin"],
    )

    # Levofloxacin phải bị chặn bởi lưới an toàn DeterministicSafetyGrid
    vetoed_names = [v["drug"].lower() for v in res.vetoed_drugs]
    assert any("levofloxacin" in vn for vn in vetoed_names), "Levofloxacin phải bị veto khi bệnh nhân dùng Warfarin"

    # Phải có phác đồ thay thế an toàn Ceftriaxone + Azithromycin
    treatment_names = [t.get("drug_generic", "").lower() for t in res.treatment_orders]
    assert any("ceftriaxone" in tn for tn in treatment_names), "Phải tự động bổ sung Ceftriaxone thay thế"
    assert any("azithromycin" in tn for tn in treatment_names), "Phải tự động bổ sung Azithromycin thay thế"

    # Phải có thông báo thay thế an toàn trong alerts
    assert any("REGIMEN_SUBSTITUTION" == a.get("type") for a in res.safety_alerts)


def test_knowledge_graph_enriched_with_disease_cards():
    """Kiểm tra Knowledge Graph tự động nạp các cạnh tiên quyết từ Disease Cards."""
    G = build_knowledge_graph()
    assert G.number_of_nodes() >= 580, f"Node count thấp: {G.number_of_nodes()}"
    assert G.number_of_edges() >= 790, f"Edge count thấp: {G.number_of_edges()}"

    # Cạnh REQUIRES_PREREQUISITE_WORKUP từ J18.9 đến LOINC 600-7 (Cấy máu)
    workup_edges = [
        (u, v, d) for u, v, d in G.edges(data=True)
        if u == "J18.9" and v == "600-7" and d.get("relation") == "REQUIRES_PREREQUISITE_WORKUP"
    ]
    assert len(workup_edges) >= 1, "Thiếu cạnh J18.9 -> 600-7 REQUIRES_PREREQUISITE_WORKUP"
    assert workup_edges[0][2].get("priority") == "STAT"

    # Cạnh RECOMMENDS_INITIAL_ORDER từ J18.9 đến ceftriaxone
    order_edges = [
        (u, v, d) for u, v, d in G.edges(data=True)
        if u == "J18.9" and "ceftriaxone" in v and d.get("relation") == "RECOMMENDS_INITIAL_ORDER"
    ]
    assert len(order_edges) >= 1, "Thiếu cạnh J18.9 -> ceftriaxone RECOMMENDS_INITIAL_ORDER"


def test_hybrid_pipeline_e2e_disposition_and_initial_orders():
    """Kiểm tra thực thi hoàn chỉnh HybridRAGFilterPipeline sinh đầy đủ disposition và y lệnh tiên quyết."""
    pipeline = get_hybrid_pipeline()
    ctx = FilterContext(
        patient_id="patient-demo-01",
        age=68,
        sex="M",
        symptoms=["symp-fever", "symp-cough", "symp-purulent-sputum"],
        vitals={"rr": 24, "sbp": 125, "dbp": 78, "spo2": 93},
        lab_results={"urea": 8.2, "egfr": 48.0},
        active_meds=["warfarin"],
    )

    result = pipeline.execute_diagnostic_pipeline(ctx)

    assert "disposition" in result, "Thiếu trường disposition trong kết quả pipeline"
    assert result["disposition"]["recommendation"] == "INPATIENT_WARD"
    assert "prerequisite_orders" in result, "Thiếu trường prerequisite_orders trong kết quả pipeline"
    assert len(result["prerequisite_orders"]["workup_orders"]) >= 1
    assert len(result["prerequisite_orders"]["treatment_orders"]) >= 1
    assert "nursing_orders" in result["prerequisite_orders"]
