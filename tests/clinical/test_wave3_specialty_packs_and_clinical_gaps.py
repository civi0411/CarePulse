"""
Tests for Wave 3: Clinical Gap Closure & 7 Dynamic Specialty Packs.
- Pregabalin / Gabapentin 4-tier renal adjustment
- NSAIDs hard block when eGFR < 45
- Warfarin + NSAID critical DDI hard block
- Triple Whammy (ACEi + Diuretic + NSAID) critical hard block
- 7 Dynamic Specialty Hubs (internal_medicine, geriatrics, surgery, cardiology, icu_critical_care, pediatrics, obgyn)
"""

from pathlib import Path
import pytest
import yaml

from core.clinical_domains.doctor.department_hub import DepartmentHubService
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid


@pytest.fixture
def hub_service():
    return DepartmentHubService()


@pytest.fixture
def safety_grid():
    return DeterministicSafetyGrid()


def test_seven_specialty_packs_exist_and_valid():
    """Kiểm tra sự hiện diện và tính hợp lệ của 7 tệp Specialty Packs trong knowledge/specialty_packs/."""
    packs_dir = Path(__file__).resolve().parents[2] / "knowledge" / "specialty_packs"
    expected_packs = [
        "internal_medicine.yaml",
        "geriatrics.yaml",
        "surgery.yaml",
        "cardiology.yaml",
        "icu_critical_care.yaml",
        "pediatrics.yaml",
        "obgyn.yaml",
    ]
    for pack_name in expected_packs:
        path = packs_dir / pack_name
        assert path.exists(), f"Thiếu tệp {pack_name} trong {packs_dir}"
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
            assert data is not None
            assert "specialty_id" in data
            assert "display_name_vi" in data
            assert "priority_icd10" in data
            assert len(data["priority_icd10"]) > 0


def test_hub_service_loads_all_seven_specialty_packs(hub_service):
    """Kiểm tra DepartmentHubService nạp tự động đầy đủ 7 Specialty Hubs từ YAML."""
    hubs = hub_service.list_hubs()
    hub_ids = {h.department_id for h in hubs}

    expected_ids = {
        "internal_medicine",
        "geriatrics",
        "surgery",
        "cardiology",
        "icu_critical_care",
        "pediatrics",
        "obgyn",
    }
    for eid in expected_ids:
        assert eid in hub_ids, f"Hub {eid} chưa được nạp vào DepartmentHubService"

    # Kiểm tra aliases
    assert hub_service.get_hub("internal_medicine_general") is not None
    assert hub_service.get_hub("icu") is not None
    assert hub_service.get_hub("geriatric_medicine") is not None


def test_specialty_packs_disease_clusters(hub_service):
    """Kiểm tra các cụm bệnh quan trọng được nạp từ các Hub chuyên khoa."""
    clusters = hub_service._clusters
    assert "CLUSTER_CKM_SYNDROME" in clusters
    assert "CLUSTER_GERIATRIC_POLYPHARMACY" in clusters
    assert "CLUSTER_SURGICAL_EMERGENCY" in clusters
    assert "CLUSTER_CARDIOVASCULAR" in clusters
    assert "CLUSTER_SEPSIS_MULTIORGAN_FAILURE" in clusters
    assert "CLUSTER_PEDIATRIC_RESPIRATORY" in clusters
    assert "CLUSTER_PREECLAMPSIA_METABOLIC" in clusters


def test_pregabalin_and_gabapentin_renal_adjustments(safety_grid):
    """Kiểm tra Pregabalin và Gabapentin kích hoạt hiệu chỉnh liều khi eGFR < 60."""
    # eGFR = 35 (bậc 2)
    res_preg = safety_grid.check_drug_safety(proposed_drug="Pregabalin 150mg", active_meds=[], egfr=35.0)
    assert res_preg["safe"] is True  # Không hard block mà yêu cầu hiệu chỉnh
    assert len(res_preg["warnings"]) >= 1
    assert any(w["type"] == "RENAL_ADJUSTMENT_REQUIRED" and "pregabalin" in w["drug"].lower() for w in res_preg["warnings"])

    res_gab = safety_grid.check_drug_safety(proposed_drug="Gabapentin 300mg", active_meds=[], egfr=25.0)
    assert res_gab["safe"] is True
    assert len(res_gab["warnings"]) >= 1
    assert any(w["type"] == "RENAL_ADJUSTMENT_REQUIRED" and "gabapentin" in w["drug"].lower() for w in res_gab["warnings"])


def test_nsaids_hard_block_on_low_egfr(safety_grid):
    """Kiểm tra Meloxicam, Celecoxib, Ibuprofen bị HARD BLOCK khi eGFR < 45."""
    # Meloxicam với eGFR = 30 -> Hard block
    res_mel = safety_grid.check_drug_safety(proposed_drug="Meloxicam 7.5mg", active_meds=[], egfr=30.0)
    assert res_mel["safe"] is False
    assert len(res_mel["hard_blocks"]) >= 1
    assert any(hb["type"] == "RENAL_CONTRAINDICATION_HARD_BLOCK" for hb in res_mel["hard_blocks"])

    # Celecoxib với eGFR = 40 -> Hard block
    res_cel = safety_grid.check_drug_safety(proposed_drug="Celecoxib 200mg", active_meds=[], egfr=40.0)
    assert res_cel["safe"] is False
    assert len(res_cel["hard_blocks"]) >= 1

    # Ibuprofen với eGFR = 35 -> Hard block
    res_ibu = safety_grid.check_drug_safety(proposed_drug="Ibuprofen 400mg", active_meds=[], egfr=35.0)
    assert res_ibu["safe"] is False
    assert len(res_ibu["hard_blocks"]) >= 1

    # Diclofenac với eGFR = 40 -> Hard block
    res_dic = safety_grid.check_drug_safety(proposed_drug="Diclofenac 50mg", active_meds=[], egfr=40.0)
    assert res_dic["safe"] is False
    assert len(res_dic["hard_blocks"]) >= 1
    assert any(hb["type"] == "RENAL_CONTRAINDICATION_HARD_BLOCK" for hb in res_dic["hard_blocks"])


def test_warfarin_and_nsaid_critical_ddi(safety_grid):
    """Kiểm tra Warfarin phối hợp cùng Meloxicam, Celecoxib hoặc Diclofenac bị CRITICAL HARD BLOCK."""
    res_wm = safety_grid.check_drug_safety(proposed_drug="Meloxicam 7.5mg", active_meds=["Warfarin 2mg"])
    assert res_wm["safe"] is False
    assert len(res_wm["hard_blocks"]) >= 1
    assert any("warfarin" in str(hb).lower() and "meloxicam" in str(hb).lower() for hb in res_wm["hard_blocks"])

    res_wc = safety_grid.check_drug_safety(proposed_drug="Celecoxib 200mg", active_meds=["Warfarin 2mg"])
    assert res_wc["safe"] is False
    assert len(res_wc["hard_blocks"]) >= 1
    assert any("warfarin" in str(hb).lower() and "celecoxib" in str(hb).lower() for hb in res_wc["hard_blocks"])

    res_wd = safety_grid.check_drug_safety(proposed_drug="Diclofenac 50mg", active_meds=["Warfarin 2mg"])
    assert res_wd["safe"] is False
    assert len(res_wd["hard_blocks"]) >= 1
    assert any("warfarin" in str(hb).lower() and "diclofenac" in str(hb).lower() for hb in res_wd["hard_blocks"])


def test_triple_whammy_critical_hard_block(safety_grid):
    """Kiểm tra phối hợp 3 thuốc Triple Whammy (Enalapril + Furosemide + NSAID: Meloxicam, Diclofenac) bị CRITICAL HARD BLOCK."""
    res_tw1 = safety_grid.check_drug_safety(
        proposed_drug="Meloxicam 7.5mg",
        active_meds=["Enalapril 5mg", "Furosemide 40mg"]
    )
    assert res_tw1["safe"] is False
    assert len(res_tw1["hard_blocks"]) >= 1
    assert any(hb["type"] == "DDI_TRIPLE_WHAMMY_CRITICAL" for hb in res_tw1["hard_blocks"])

    res_tw2 = safety_grid.check_drug_safety(
        proposed_drug="Diclofenac 50mg",
        active_meds=["Enalapril 5mg", "Furosemide 40mg"]
    )
    assert res_tw2["safe"] is False
    assert len(res_tw2["hard_blocks"]) >= 1
    assert any(hb["type"] == "DDI_TRIPLE_WHAMMY_CRITICAL" for hb in res_tw2["hard_blocks"])
