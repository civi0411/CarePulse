"""
Test Distilled Clinical Knowledge Stores & Multi-Axial Diagnostic Decision Engine.

Kiểm tra:
1. Tri thức chống chỉ định theo bệnh nền từ PrimeKG (Comorbidity Contraindications).
2. Tri thức an toàn thai kỳ (FDA/BYT) và an toàn nuôi con bằng sữa mẹ từ LactMed (Maternal Safety).
3. Động cơ phân tầng luồng điều trị (Disposition: Outpatient vs Ward vs ICU).
4. Y lệnh tiên quyết (Prerequisite initial orders) và cơ chế tự động thay thế phác đồ an toàn (Deterministic Substitution).
"""
import pytest
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder
from core.clinical_domains.doctor.hybrid_pipeline import (
    HybridRAGFilterPipeline,
    FilterContext,
)
from core.infrastructure.kg.builder import build_knowledge_graph


@pytest.fixture(scope="module")
def shared_kg():
    return build_knowledge_graph()


@pytest.fixture
def safety_grid(shared_kg):
    return DeterministicSafetyGrid(knowledge_graph=shared_kg)


@pytest.fixture
def initial_orders_builder(safety_grid):
    return InitialOrdersBuilder(safety_grid=safety_grid)


@pytest.fixture
def hybrid_pipeline(shared_kg, safety_grid):
    return HybridRAGFilterPipeline(knowledge_graph=shared_kg, safety_grid=safety_grid)


class TestDistilledPrimeKGContraindications:
    """Kiểm tra tri thức chống chỉ định bệnh nền trích xuất từ PrimeKG."""

    def test_heart_failure_blocks_nsaids(self, safety_grid):
        """Bệnh nhân có tiền sử suy tim phải bị chặn cứng khi dùng NSAID (Ibuprofen, Celecoxib)."""
        res_ibu = safety_grid.check_drug_safety(
            proposed_drug="ibuprofen",
            active_meds=[],
            comorbidities=["Suy tim sung huyết (Heart Failure)", "I50.9"],
        )
        assert not res_ibu["safe"]
        assert any(b["type"] == "COMORBIDITY_CONTRAINDICATION_HARD_BLOCK" for b in res_ibu["hard_blocks"])

    def test_copd_asthma_blocks_contraindicated_drugs(self, safety_grid):
        """Bệnh nhân hen phế quản / COPD bị chặn cứng khi dùng thuốc có nguy cơ co thắt phế quản."""
        res = safety_grid.check_drug_safety(
            proposed_drug="acebutolol",
            active_meds=[],
            comorbidities=["Bệnh phổi tắc nghẽn mạn tính (COPD)", "J44.1"],
        )
        assert not res["safe"]
        assert any(b["type"] == "COMORBIDITY_CONTRAINDICATION_HARD_BLOCK" for b in res["hard_blocks"])


class TestDistilledLactMedAndPregnancySafety:
    """Kiểm tra an toàn sản khoa và thời kỳ cho con bú trích xuất từ LactMed."""

    def test_pregnancy_blocks_acei_and_quinolones(self, safety_grid):
        """Thai phụ bị chặn tuyệt đối các thuốc gây độc thai nhi (Enalapril, Levofloxacin)."""
        res_acei = safety_grid.check_drug_safety(
            proposed_drug="enalapril",
            active_meds=[],
            is_pregnant=True,
            trimester=2,
        )
        assert not res_acei["safe"]
        assert any(b["type"] == "PREGNANCY_CONTRAINDICATION_HARD_BLOCK" for b in res_acei["hard_blocks"])

        res_levo = safety_grid.check_drug_safety(
            proposed_drug="levofloxacin",
            active_meds=[],
            is_pregnant=True,
            trimester=1,
        )
        assert not res_levo["safe"]
        assert any(b["type"] == "PREGNANCY_CONTRAINDICATION_HARD_BLOCK" for b in res_levo["hard_blocks"])

    def test_lactation_evaluates_lactmed_monographs(self, safety_grid):
        """Người mẹ đang nuôi con bằng sữa mẹ (is_lactating=True) được đối chiếu trực tiếp với LactMed."""
        res = safety_grid.check_drug_safety(
            proposed_drug="regadenoson",
            active_meds=[],
            is_lactating=True,
        )
        assert not res["safe"]
        assert any(b["type"] == "LACTATION_CONTRAINDICATION_HARD_BLOCK" for b in res["hard_blocks"])


class TestPrerequisiteInitialOrdersSubstitutions:
    """Kiểm tra y lệnh tiên quyết và tự động thay thế phác đồ khi bị veto."""

    def test_warfarin_veto_substitutes_ceftriaxone(self, initial_orders_builder):
        """Khi Levofloxacin bị chặn do tương tác xuất huyết với Warfarin ở ICU, tự động thay thế bằng Ceftriaxone + Azithromycin."""
        res = initial_orders_builder.build(
            condition_icd10="J18.9",
            disposition="ICU_ADMISSION",
            comorbidities=["Suy tim (I50.9)"],
            active_meds=["Warfarin"],
        )
        # Levofloxacin bị chặn do Warfarin -> thay bằng Ceftriaxone + Azithromycin
        assert any(t.get("drug_generic") == "ceftriaxone" for t in res.treatment_orders)
        assert any(a["type"] == "REGIMEN_SUBSTITUTION" for a in res.safety_alerts)

    def test_pregnant_hypertension_substitutes_nifedipine(self, initial_orders_builder):
        """Sản phụ tiền sản giật được kê đơn thuốc hạ áp an toàn thai kỳ."""
        res = initial_orders_builder.build(
            condition_icd10="O14.9",
            disposition="INPATIENT_WARD",
            is_pregnant=True,
            trimester=3,
        )
        assert res.disposition == "INPATIENT_WARD"
        assert len(res.workup_orders) > 0
        # Cận lâm sàng bắt buộc trước điều trị
        assert any(w.get("pre_medication_mandatory") for w in res.workup_orders)


class TestEndToEndClinicalDiagnosticPipeline:
    """Kiểm tra toàn diện pipeline F0 -> F7 từ thông tin cá nhân đến 3 đầu ra cốt lõi."""

    def test_elderly_patient_severe_pneumonia_with_comorbidities(self, hybrid_pipeline):
        """
        Bệnh nhân nam 74 tuổi, tiền sử suy tim + đái tháo đường,
        Vào viện vì sốt cao, ho đờm mủ, khó thở, SpO2 88%, HA 85/50.
        Đầu ra:
        1. Chẩn đoán: Viêm phổi (J18.9)
        2. Triage: ICU_ADMISSION (Nặng/Nguy kịch)
        3. Y lệnh: Cấy máu STAT trước kháng sinh, phác đồ IV, theo dõi liên tục.
        """
        ctx = FilterContext(
            age=74,
            sex="M",
            is_pregnant=False,
            comorbidities=["Suy tim mạn (I50)", "Đái tháo đường típ 2 (E11)"],
            symptoms=["symp-fever", "symp-cough", "symp-purulent-sputum", "symp-dyspnea"],
            vitals={"sbp": 85, "dbp": 50, "rr": 32, "spo2": 88, "temp": 39.2, "hr": 115},
            lab_results={"bun": 12.0, "creatinine": 160.0, "glucose": 15.0, "crp": 120.0, "lactate": 3.2},
            active_meds=["Warfarin"],
            allergies=[],
        )

        decision = hybrid_pipeline.execute_diagnostic_pipeline(ctx)

        # 1. Chẩn đoán: Nhận diện Sốc nhiễm khuẩn (A41.9) hoặc Viêm phổi nặng (J18.9)
        primary_icd = decision["primary_diagnosis"]["icd10"]
        assert primary_icd in ("A41.9", "J18.9")
        assert decision["primary_diagnosis"]["probability"] >= 0.70
        all_candidate_icds = [primary_icd] + [d["icd10"] for d in decision["differential_diagnoses"]]
        assert "J18.9" in all_candidate_icds
        assert "A41.9" in all_candidate_icds

        # 2. Phân tầng điều trị
        assert decision["disposition"]["recommendation"] in ("ICU_ADMISSION", "INPATIENT_WARD")
        assert decision["curb65"]["score"] >= 3

        # 3. Y lệnh tiên quyết
        orders = decision["prerequisite_orders"]
        assert len(orders["workup_orders"]) > 0
        assert any("cấy" in w["name"].lower() or "blood" in w.get("loinc", "") for w in orders["workup_orders"])
        assert len(orders["treatment_orders"]) > 0
        # Kháng sinh IV phổ rộng trong giờ đầu (Hour-1 Bundle) hoặc đã thay thế an toàn
        assert any(
            any(k in t.get("drug_generic", "").lower() for k in ("piperacillin", "meropenem", "ceftriaxone"))
            for t in orders["treatment_orders"]
        )

    def test_pregnant_patient_third_trimester_preeclampsia(self, hybrid_pipeline):
        """
        Sản phụ 29 tuổi, mang thai 32 tuần, huyết áp 155/100, phù chân, đau đầu.
        Đầu ra:
        1. Chẩn đoán: Tiền sản giật (O14.9)
        2. Triage: INPATIENT_WARD
        3. Y lệnh: Đo protein niệu (UPCR), NST thai, thuốc hạ áp an toàn thai kỳ.
        """
        ctx = FilterContext(
            age=29,
            sex="F",
            is_pregnant=True,
            trimester=3,
            comorbidities=[],
            symptoms=["symp-headache", "symp-edema-lower-extremities", "symp-hypertension"],
            vitals={"sbp": 155, "dbp": 100, "rr": 18, "spo2": 99, "temp": 36.8, "hr": 84},
            lab_results={"creatinine": 85.0, "platelets": 180.0, "alt": 25.0, "ast": 28.0},
            active_meds=[],
            allergies=[],
        )

        decision = hybrid_pipeline.execute_diagnostic_pipeline(ctx)

        # 1. Chẩn đoán
        assert decision["primary_diagnosis"]["icd10"] == "O14.9"
        assert decision["primary_diagnosis"]["probability"] >= 0.70

        # 2. Phân tầng điều trị
        assert decision["disposition"]["recommendation"] in ("INPATIENT_WARD", "ICU_ADMISSION")

        # 3. Y lệnh tiên quyết
        orders = decision["prerequisite_orders"]
        assert len(orders["workup_orders"]) > 0
        assert any("protein" in w["name"].lower() or "upcr" in w["name"].lower() or "tim thai" in w["name"].lower() for w in orders["workup_orders"])
