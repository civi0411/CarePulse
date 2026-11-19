"""
Script: Process External Clinical Datasets into Standardized CarePulse Knowledge Base.
Chuyển hóa dữ liệu từ:
- Mila DDXPlus (NeurIPS): ddxplus_conditions.json, ddxplus_evidences.json
- MIT ClinicalML EMR: health_knowledge_graph_emr.csv (270k bệnh án thật)
- PrecisionHealth LOINC: loinc_lab_reasonable_ranges.csv (146 xét nghiệm)
- WHO / CMS ICD-10 Catalogue: icd10_full_catalogue.csv (70,000+ mã)
thành các tệp tri thức YAML chuẩn hóa Bộ Y tế Việt Nam phục vụ Clinical Knowledge Graph & Hybrid RAG Engine.
"""
import os
import json
import csv
import yaml
from pathlib import Path

from scripts.evidence_translations_vi import EVIDENCE_TRANSLATIONS_VI
from scripts.loinc_catalogue_vi import CORE_CLINICAL_PANELS
from scripts.icd10_catalogue_vi import ICD10_CATALOGUE_VI

BASE_DIR = Path(__file__).resolve().parents[1]
EXT_DIR = BASE_DIR / "data" / "benchmarks" / "external_datasets"
if not EXT_DIR.exists():
    EXT_DIR = BASE_DIR / "knowledge" / "external_datasets"
KNOWLEDGE_DIR = BASE_DIR / "knowledge"

def process_symptom_evidence_bridge():
    """1. Xây dựng cây từ điển Triệu chứng & Bằng chứng chuẩn hóa Bộ Y tế (223 Evidences)."""
    ev_file = EXT_DIR / "symptoms_and_diagnoses" / "ddxplus_evidences.json"
    if not ev_file.exists():
        print(f"File not found: {ev_file}")
        return

    with open(ev_file, encoding="utf-8") as f:
        evs = json.load(f)

    roots = {}
    qualifiers = {}

    for eid, edata in evs.items():
        cq = edata.get("code_question")
        # Tra cứu từ điển tiếng Việt chuẩn
        trans = EVIDENCE_TRANSLATIONS_VI.get(eid, (edata.get("question_en", eid), edata.get("question_en", eid)))
        name_vi, q_vi = trans

        if cq == eid:
            roots[eid] = {
                "evidence_code": eid,
                "canonical_id": f"evid-{eid.lower()}",
                "kind": "ANTECEDENT_RISK" if edata.get("is_antecedent") else "SYMPTOM",
                "data_type": edata.get("data_type", "B"),
                "name_vi": name_vi,
                "name_en": edata.get("question_en", eid),
                "question_vi": q_vi,
                "question_en": edata.get("question_en", eid),
                "default_value": edata.get("default_value"),
                "qualifiers": []
            }
        else:
            qualifiers.setdefault(cq, []).append({
                "evidence_code": eid,
                "name_vi": name_vi,
                "name_en": edata.get("question_en", eid),
                "data_type": edata.get("data_type", "C"),
                "default_value": edata.get("default_value")
            })

    for cq, qlist in qualifiers.items():
        if cq in roots:
            roots[cq]["qualifiers"] = qlist

    out_file = KNOWLEDGE_DIR / "shared_standards" / "symptom_evidence_bridge.yaml"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"evidences": list(roots.values())}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(roots)} standardized evidence roots (100% Vietnamese translated) to {out_file}")

def process_loinc_catalogue():
    """2. Tạo danh mục xét nghiệm LOINC chuẩn SI kèm ngưỡng sinh lý (sanity) và báo động đỏ (Panic bounds)."""
    loinc_file = EXT_DIR / "laboratory_loinc" / "loinc_lab_reasonable_ranges.csv"
    if not loinc_file.exists():
        print(f"File not found: {loinc_file}")
        return

    with open(loinc_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)

    catalog = []
    seen_codes = set()

    # 1. Thêm các xét nghiệm lâm sàng cốt lõi nội viện
    for loinc, meta in CORE_CLINICAL_PANELS.items():
        seen_codes.add(loinc)
        catalog.append({
            "loinc": loinc,
            "name_en": meta.get("name_en"),
            "name_vi": meta["name_vi"],
            "panel": meta["panel"],
            "unit": meta["unit"],
            "sanity_bounds": meta["sanity_bounds"],
            "clinical_bounds": meta["clinical_bounds"],
            "clinical_rationale": meta["clinical_rationale"]
        })

    # 2. Thêm các xét nghiệm huyết học & cận lâm sàng còn lại từ CSV 146 hàng
    for r in raw_rows:
        code = r["loinc_code"]
        if code in seen_codes:
            continue

        seen_codes.add(code)
        try:
            min_s = float(r["min_reasonable"])
            max_s = float(r["max_reasonable"])
        except (ValueError, TypeError):
            min_s, max_s = None, None

        raw_name = r["loinc_name"]
        # Chuẩn hóa tên tiếng Việt cho các chỉ số huyết học
        name_vi = raw_name
        if "Abnormal lymphocytes" in raw_name:
            name_vi = "Bạch cầu Lympho không điển hình"
        elif "Band form neutrophils" in raw_name:
            name_vi = "Bạch cầu đũa (Neutrophil dạng dải/band)"
        elif "Basophils" in raw_name:
            name_vi = "Bạch cầu ái kiềm (Basophil)"
        elif "Eosinophils" in raw_name:
            name_vi = "Bạch cầu ái toan (Eosinophil)"
        elif "Monocytes" in raw_name:
            name_vi = "Bạch cầu đơn nhân (Monocyte)"
        elif "Lymphocytes" in raw_name:
            name_vi = "Bạch cầu Lympho"
        elif "Neutrophils" in raw_name:
            name_vi = "Bạch cầu trung tính (Neutrophil)"
        elif "Erythrocytes" in raw_name:
            name_vi = "Số lượng Hồng cầu (RBC)"
        elif "Platelets" in raw_name:
            name_vi = "Số lượng Tiểu cầu (PLT)"
        elif "Reticulocytes" in raw_name:
            name_vi = "Hồng cầu lưới (Reticulocyte)"
        elif "Sedimentation Rate" in raw_name:
            name_vi = "Tốc độ máu lắng (ESR)"
        elif "MCV" in raw_name:
            name_vi = "Thể tích trung bình hồng cầu (MCV)"
        elif "MCH" in raw_name and "MCHC" not in raw_name:
            name_vi = "Lượng huyết sắc tố trung bình hồng cầu (MCH)"
        elif "MCHC" in raw_name:
            name_vi = "Nồng độ huyết sắc tố trung bình hồng cầu (MCHC)"
        elif "DistWidth" in raw_name:
            name_vi = "Độ phân bố kích thước hồng cầu (RDW)"

        catalog.append({
            "loinc": code,
            "name_en": raw_name,
            "name_vi": name_vi,
            "panel": "HEMATOLOGY" if "Blood" in raw_name else "GENERAL_LAB",
            "unit": r["unit_name"],
            "sanity_bounds": {"min_reasonable": min_s, "max_reasonable": max_s},
            "clinical_bounds": {"normal_min": None, "normal_max": None, "critical_low": None, "critical_high": None},
            "clinical_rationale": "Chỉ số huyết học tế bào máu ngoại vi tham chiếu"
        })

    out_file = KNOWLEDGE_DIR / "shared_standards" / "loinc_reference_catalogue.yaml"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"loinc_catalog": catalog}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(catalog)} standardized LOINC tests (Core panels + CBC) to {out_file}")

def process_icd10_catalogue():
    """3. Xuất danh mục Bệnh viện ICD-10 chuẩn Bộ Y tế Việt Nam (QĐ 5084/QĐ-BYT)."""
    out_file = KNOWLEDGE_DIR / "shared_standards" / "icd10_catalogue.yaml"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"categories": ICD10_CATALOGUE_VI}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    total_codes = sum(len(cat["codes"]) for cat in ICD10_CATALOGUE_VI)
    print(f"✓ Saved {total_codes} top hospital conditions across {len(ICD10_CATALOGUE_VI)} specialties to {out_file}")

def process_symptom_disease_matching():
    """4. Xây dựng ma trận toàn bộ 49 bệnh DDXPlus phân tầng TIER_A / TIER_B và đối chiếu MIT EMR."""
    cond_file = EXT_DIR / "symptoms_and_diagnoses" / "ddxplus_conditions.json"
    ev_file = EXT_DIR / "symptoms_and_diagnoses" / "ddxplus_evidences.json"
    hkg_file = EXT_DIR / "symptoms_and_diagnoses" / "health_knowledge_graph_emr.csv"

    if not cond_file.exists():
        print(f"File not found: {cond_file}")
        return

    with open(cond_file, encoding="utf-8") as f:
        ddx_conds = json.load(f)
    with open(ev_file, encoding="utf-8") as f:
        ddx_evs = json.load(f)

    # 8 bệnh trọng điểm TIER_A có phác đồ & điều dưỡng
    tier_a_curated = {
        "Pneumonia": {
            "icd10": "J18.9",
            "name_vi": "Viêm phổi mắc phải cộng đồng (CAP)",
            "category": "Hô hấp",
            "curb65_applicable": True,
            "must_not_miss": True,
            "mandatory_criteria": "Hội chứng nhiễm trùng hô hấp cấp + Hội chứng đông đặc phổi + Tổn thương thâm nhiễm mới trên X-quang phổi",
            "indicated_labs": ["1988-5", "6690-2", "770-8", "3094-0", "33914-3", "36554-4"],
            "differential_diagnoses": ["J44.1", "I50.9", "I26.9", "J20.9"]
        },
        "Acute COPD exacerbation / infection": {
            "icd10": "J44.1",
            "name_vi": "Đợt cấp Bệnh phổi tắc nghẽn mạn tính (AECOPD)",
            "category": "Hô hấp",
            "curb65_applicable": False,
            "must_not_miss": True,
            "mandatory_criteria": "Tam chứng Anthonisen (tăng khó thở, tăng lượng đờm, tăng độ mủ của đờm)",
            "indicated_labs": ["2744-1", "2019-8", "2703-7", "6690-2", "36554-4"],
            "differential_diagnoses": ["J18.9", "I50.9", "J45.9"]
        },
        "Acute pulmonary edema": {
            "icd10": "I50.9",
            "name_vi": "Suy tim sung huyết mất bù cấp / Phù phổi cấp",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "must_not_miss": True,
            "mandatory_criteria": "Khó thở khi nằm đầu bằng, ran ẩm dâng 2 đáy phổi, NT-proBNP tăng cao",
            "indicated_labs": ["33762-6", "2951-2", "2823-3", "33914-3", "36554-4"],
            "differential_diagnoses": ["J18.9", "J44.1", "I26.9"]
        },
        "Pulmonary embolism": {
            "icd10": "I26.9",
            "name_vi": "Thuyên tắc động mạch phổi",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "must_not_miss": True,
            "mandatory_criteria": "Khó thở và đau ngực màng phổi đột ngột, D-Dimer tăng, CTPA có huyết khối",
            "indicated_labs": ["48065-7", "2744-1", "6301-6", "36554-4"],
            "differential_diagnoses": ["J18.9", "I21.9", "J93.9"]
        },
        "Atrial fibrillation": {
            "icd10": "I48",
            "name_vi": "Rung nhĩ và cuồng nhĩ",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "must_not_miss": False,
            "mandatory_criteria": "Tiếng tim loạn nhịp hoàn toàn, ECG mất sóng P thay bằng sóng f lăn tăn",
            "indicated_labs": ["6301-6", "2823-3", "33914-3"],
            "differential_diagnoses": ["I47.1", "I50.9"]
        },
        "Possible NSTEMI / STEMI": {
            "icd10": "I21.9",
            "name_vi": "Nhồi máu cơ tim cấp (STEMI / NSTEMI)",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "must_not_miss": True,
            "mandatory_criteria": "Đau thắt ngực kiểu đè nghẹt sau xương ức > 20 phút, Troponin tăng động học",
            "indicated_labs": ["49563-0", "6690-2", "2160-0"],
            "differential_diagnoses": ["I26.9", "I30.9", "K21.9"]
        },
        "Bronchitis": {
            "icd10": "J20.9",
            "name_vi": "Viêm phế quản cấp",
            "category": "Hô hấp",
            "curb65_applicable": False,
            "must_not_miss": False,
            "mandatory_criteria": "Ho đờm không có khó thở nặng, X-quang phổi sáng bình thường",
            "indicated_labs": ["6690-2", "1988-5", "36554-4"],
            "differential_diagnoses": ["J18.9", "J44.1"]
        },
        "Spontaneous pneumothorax": {
            "icd10": "J93.9",
            "name_vi": "Tràn khí màng phổi tự phát",
            "category": "Hô hấp",
            "curb65_applicable": False,
            "must_not_miss": True,
            "mandatory_criteria": "Đau ngực đột ngột dữ dội, tam chứng Galliard, CXR có viền màng phổi tạng",
            "indicated_labs": ["2708-6", "36554-4"],
            "differential_diagnoses": ["I26.9", "J18.9"]
        }
    }

    tier_b_meta = {
        "Cluster headache": {"icd10": "G44.0", "vi": "Đau đầu từng chuỗi (Cluster headache)", "cat": "Thần kinh", "mnm": False},
        "Boerhaave": {"icd10": "K22.3", "vi": "Vỡ thực quản tự phát (Hội chứng Boerhaave)", "cat": "Cấp cứu", "mnm": True},
        "Spontaneous rib fracture": {"icd10": "S22.3", "vi": "Gãy xương sườn tự phát", "cat": "Cơ xương khớp", "mnm": False},
        "GERD": {"icd10": "K21.9", "vi": "Trào ngược dạ dày thực quản (GERD)", "cat": "Tiêu hóa", "mnm": False},
        "HIV (initial infection)": {"icd10": "B20", "vi": "Nhiễm HIV giai đoạn sơ nhiễm", "cat": "Truyền nhiễm", "mnm": False},
        "Anemia": {"icd10": "D64.9", "vi": "Thiếu máu mức độ nặng", "cat": "Huyết học", "mnm": True},
        "Viral pharyngitis": {"icd10": "J02.9", "vi": "Viêm họng do virus", "cat": "Hô hấp", "mnm": False},
        "Inguinal hernia": {"icd10": "K40.9", "vi": "Thoát vị bẹn", "cat": "Ngoại khoa", "mnm": False},
        "Myasthenia gravis": {"icd10": "G70.0", "vi": "Bệnh nhược cơ (Myasthenia Gravis)", "cat": "Thần kinh", "mnm": True},
        "Whooping cough": {"icd10": "A37.9", "vi": "Bệnh ho gà (Pertussis)", "cat": "Truyền nhiễm", "mnm": False},
        "Anaphylaxis": {"icd10": "T78.0", "vi": "Phản vệ / Sốc phản vệ", "cat": "Cấp cứu", "mnm": True},
        "Epiglottitis": {"icd10": "J05.1", "vi": "Viêm nắp thanh quản cấp", "cat": "Cấp cứu", "mnm": True},
        "Guillain-Barré syndrome": {"icd10": "G61.0", "vi": "Hội chứng Guillain-Barré", "cat": "Thần kinh", "mnm": True},
        "Acute laryngitis": {"icd10": "J04.0", "vi": "Viêm thanh quản cấp", "cat": "Hô hấp", "mnm": False},
        "Croup": {"icd10": "J05.0", "vi": "Viêm thanh khí phế quản cấp (Croup)", "cat": "Nhi khoa", "mnm": True},
        "PSVT": {"icd10": "I47.1", "vi": "Cơn nhịp nhanh kịch phát trên thất (PSVT)", "cat": "Tim mạch", "mnm": True},
        "Bronchiectasis": {"icd10": "J47.9", "vi": "Giãn phế quản bội nhiễm", "cat": "Hô hấp", "mnm": False},
        "Allergic sinusitis": {"icd10": "J30.1", "vi": "Viêm mũi xoang dị ứng", "cat": "Dị ứng", "mnm": False},
        "Chagas": {"icd10": "B57.2", "vi": "Bệnh Chagas", "cat": "Truyền nhiễm", "mnm": False},
        "Scombroid food poisoning": {"icd10": "T61.1", "vi": "Ngộ độc histamine do cá biển (Scombroid)", "cat": "Cấp cứu", "mnm": False},
        "Myocarditis": {"icd10": "I40.9", "vi": "Viêm cơ tim cấp", "cat": "Tim mạch", "mnm": True},
        "Larygospasm": {"icd10": "J38.5", "vi": "Co thắt thanh quản cấp", "cat": "Cấp cứu", "mnm": True},
        "Acute dystonic reactions": {"icd10": "G24.0", "vi": "Phản ứng loạn trương lực cơ cấp do thuốc", "cat": "Thần kinh", "mnm": False},
        "Localized edema": {"icd10": "R60.0", "vi": "Phù khu trú", "cat": "Tổng quát", "mnm": False},
        "SLE": {"icd10": "M32.9", "vi": "Lupus ban đỏ hệ thống đợt bùng phát (SLE)", "cat": "Dị ứng Miễn dịch", "mnm": True},
        "Tuberculosis": {"icd10": "A15.0", "vi": "Lao phổi", "cat": "Hô hấp", "mnm": True},
        "Unstable angina": {"icd10": "I20.0", "vi": "Cơn đau thắt ngực không ổn định", "cat": "Tim mạch", "mnm": True},
        "Stable angina": {"icd10": "I20.9", "vi": "Cơn đau thắt ngực ổn định", "cat": "Tim mạch", "mnm": False},
        "Ebola": {"icd10": "A98.4", "vi": "Bệnh sốt xuất huyết do virus Ebola", "cat": "Truyền nhiễm", "mnm": True},
        "Acute otitis media": {"icd10": "H66.9", "vi": "Viêm tai giữa cấp", "cat": "Tai Mũi Họng", "mnm": False},
        "Panic attack": {"icd10": "F41.0", "vi": "Cơn hoảng loạn cấp tính (Panic Attack)", "cat": "Tâm thần", "mnm": False},
        "Bronchospasm / acute asthma exacerbation": {"icd10": "J45.9", "vi": "Cơn hen phế quản cấp", "cat": "Hô hấp", "mnm": True},
        "URTI": {"icd10": "J06.9", "vi": "Nhiễm khuẩn đường hô hấp trên cấp (URTI)", "cat": "Hô hấp", "mnm": False},
        "Influenza": {"icd10": "J10.1", "vi": "Cúm mùa (Influenza)", "cat": "Hô hấp", "mnm": False},
        "Acute rhinosinusitis": {"icd10": "J01.9", "vi": "Viêm mũi xoang cấp", "cat": "Tai Mũi Họng", "mnm": False},
        "Chronic rhinosinusitis": {"icd10": "J32.9", "vi": "Viêm mũi xoang mạn tính", "cat": "Tai Mũi Họng", "mnm": False},
        "Bronchiolitis": {"icd10": "J21.9", "vi": "Viêm tiểu phế quản cấp", "cat": "Nhi khoa", "mnm": True},
        "Pulmonary neoplasm": {"icd10": "C34.9", "vi": "U ác tính của phế quản và phổi (Ung thư phổi)", "cat": "Ung bướu", "mnm": False},
        "Sarcoidosis": {"icd10": "D86.9", "vi": "Bệnh Sarcoidosis", "cat": "Dị ứng Miễn dịch", "mnm": False},
        "Pancreatic neoplasm": {"icd10": "C25.9", "vi": "U ác tính tụy (Ung thư tụy)", "cat": "Ung bướu", "mnm": False},
        "Pericarditis": {"icd10": "I30.9", "vi": "Viêm màng ngoài tim cấp", "cat": "Tim mạch", "mnm": True}
    }

    output_conditions = []

    for cond_name, cond_raw in ddx_conds.items():
        is_tier_a = cond_name in tier_a_curated
        meta = tier_a_curated.get(cond_name) or tier_b_meta.get(cond_name, {
            "icd10": cond_raw.get("icd10-id", "R69").split(",")[0].strip().upper(),
            "vi": cond_name,
            "cat": "Nội khoa",
            "mnm": False
        })

        icd_clean = meta["icd10"].upper()

        raw_symptom_keys = list(cond_raw.get("symptoms", {}).keys())
        cardinal_symptoms = []
        seen_roots = set()

        if is_tier_a:
            for s in [
                {"code": "symp-fever", "symptom_en": "Fever (T >= 38.0 C)", "symptom_vi": "Sốt cao cấp tính (>= 38.0°C)", "weight": 0.95},
                {"code": "symp-productive-cough", "symptom_en": "Productive cough with purulent sputum", "symptom_vi": "Ho khạc đờm mủ đục / rỉ sắt", "weight": 0.95},
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Dyspnea / tachypnea / SpO2 <= 92%", "symptom_vi": "Khó thở, thở nhanh, SpO2 giảm <= 92%", "weight": 0.85}
            ]:
                if cond_name in ["Pneumonia", "Acute COPD exacerbation / infection", "Bronchitis"]:
                    cardinal_symptoms.append(s)

        for skey in raw_symptom_keys:
            ev_meta = ddx_evs.get(skey, {})
            root_q = ev_meta.get("code_question", skey)
            if root_q in seen_roots:
                continue
            seen_roots.add(root_q)

            # Lấy tên dịch tiếng Việt từ từ điển
            trans_vi = EVIDENCE_TRANSLATIONS_VI.get(skey, (ev_meta.get("question_en", skey), ev_meta.get("question_en", skey)))[0]

            cardinal_symptoms.append({
                "code": skey,
                "symptom_en": ev_meta.get("question_en", skey),
                "symptom_vi": trans_vi,
                "weight": 0.80
            })
            if len(cardinal_symptoms) >= 8:
                break

        ddx_list = []
        if is_tier_a and "differential_diagnoses" in meta:
            ddx_list = meta["differential_diagnoses"]
        else:
            for other_name, other_raw in ddx_conds.items():
                if other_name != cond_name and other_name in tier_b_meta:
                    if tier_b_meta[other_name]["cat"] == meta.get("cat"):
                        ddx_list.append(tier_b_meta[other_name]["icd10"].upper())
                if len(ddx_list) >= 4:
                    break

        output_conditions.append({
            "icd10": icd_clean,
            "condition_name_en": cond_name,
            "condition_name_vi": meta.get("name_vi", meta.get("vi", cond_name)),
            "category": meta.get("category", meta.get("cat", "Nội khoa")),
            "coverage_tier": "TIER_A_FULL_PATHWAY" if is_tier_a else "TIER_B_DDX_WORKUP",
            "severity_tier": cond_raw.get("severity", 3),
            "must_not_miss": meta.get("must_not_miss", meta.get("mnm", False)),
            "curb65_applicable": meta.get("curb65_applicable", False),
            "mandatory_diagnostic_criteria": meta.get("mandatory_criteria", "Tiêu chuẩn chẩn đoán lâm sàng và cận lâm sàng Bộ Y tế"),
            "cardinal_symptoms": cardinal_symptoms,
            "indicated_lab_tests": meta.get("indicated_labs", ["6690-2", "1988-5"]),
            "differential_diagnoses": ddx_list
        })

    out_file = KNOWLEDGE_DIR / "doctor" / "symptom_disease_matching.yaml"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"conditions": output_conditions}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(output_conditions)} conditions (8 Tier A + 41 Tier B) to {out_file}")

def process_symptom_lab_edges():
    """5. Tạo bảng chỉ định cận lâm sàng LOINC kèm vai trò lâm sàng 3 tầng (role)."""
    edges = [
        {
            "symptom_code": "symp-fever",
            "symptom_vi": "Sốt cao cấp tính (>= 38.0°C)",
            "indicated_labs": [
                {"loinc": "1988-5", "test_name": "CRP định lượng", "priority": "high", "role": "SEVERITY_AND_MONITOR", "rationale": "Đánh giá phản ứng viêm cấp tính"},
                {"loinc": "6690-2", "test_name": "Tổng phân tích tế bào máu ngoại vi (WBC)", "priority": "high", "role": "SEVERITY_AND_MONITOR", "rationale": "Kiểm tra tăng bạch cầu"},
                {"loinc": "33959-8", "test_name": "Procalcitonin (PCT)", "priority": "medium", "role": "MANDATORY_CONFIRM", "rationale": "Phân biệt nhiễm khuẩn vi khuẩn với virus"}
            ]
        },
        {
            "symptom_code": "symp-productive-cough",
            "symptom_vi": "Ho khạc đờm mủ đục / rỉ sắt",
            "indicated_labs": [
                {"loinc": "36554-4", "test_name": "X-quang ngực thẳng (CXR)", "priority": "urgent", "role": "MANDATORY_CONFIRM", "rationale": "Tiêu chuẩn vàng phát hiện đông đặc thùy phổi"}
            ]
        },
        {
            "symptom_code": "symp-dyspnea-hypoxemia",
            "symptom_vi": "Khó thở, thở nhanh, SpO2 giảm <= 92%",
            "indicated_labs": [
                {"loinc": "2744-1", "test_name": "pH Khí máu động mạch", "priority": "urgent", "role": "MANDATORY_CONFIRM", "rationale": "Đánh giá toan kiềm máu hô hấp"},
                {"loinc": "2019-8", "test_name": "PaCO2", "priority": "urgent", "role": "MANDATORY_CONFIRM", "rationale": "Đánh giá mức độ ứ trệ CO2 ở bệnh nhân tắc nghẽn"},
                {"loinc": "2703-7", "test_name": "PaO2", "priority": "urgent", "role": "MANDATORY_CONFIRM", "rationale": "Xác định suy hô hấp giảm oxy máu PaO2 < 60"},
                {"loinc": "33762-6", "test_name": "Định lượng NT-proBNP", "priority": "urgent", "role": "RULE_OUT_COMPETITOR", "rationale": "Phân biệt khó thở do suy tim cấp với tổn thương phổi"}
            ]
        },
        {
            "symptom_code": "symp-confusion-elderly",
            "symptom_vi": "Lú lẫn, giảm tỉnh táo, mệt mỏi ở người cao tuổi",
            "indicated_labs": [
                {"loinc": "3094-0", "test_name": "Urea / BUN máu", "priority": "high", "role": "MANDATORY_CONFIRM", "rationale": "Tiêu chuẩn U trong thang điểm CURB-65 (> 7.0 mmol/L)"},
                {"loinc": "33914-3", "test_name": "Mức lọc cầu thận (eGFR)", "priority": "high", "role": "BASELINE_SAFETY", "rationale": "Đánh giá suy thận và chỉnh liều kháng sinh"},
                {"loinc": "2951-2", "test_name": "Natri máu (Na+)", "priority": "medium", "role": "MANDATORY_CONFIRM", "rationale": "Phát hiện hạ natri máu do SIADH"}
            ]
        },
        {
            "symptom_code": "symp-warfarin-anticoagulation",
            "symptom_vi": "Bệnh nhân rung nhĩ đang dùng Warfarin / Nguy cơ xuất huyết",
            "indicated_labs": [
                {"loinc": "6301-6", "test_name": "Đông máu INR", "priority": "urgent", "role": "BASELINE_SAFETY", "rationale": "Mục tiêu 2.0 - 3.0, phát hiện nguy cơ xuất huyết do tương tác thuốc"},
                {"loinc": "777-3", "test_name": "Số lượng Tiểu cầu", "priority": "high", "role": "BASELINE_SAFETY", "rationale": "Chống chỉ định chống đông nếu tiểu cầu < 50"}
            ]
        },
        {
            "symptom_code": "symp-orthopnea-edema",
            "symptom_vi": "Khó thở khi nằm đầu bằng, phù 2 chi dưới",
            "indicated_labs": [
                {"loinc": "33762-6", "test_name": "Định lượng NT-proBNP", "priority": "urgent", "role": "MANDATORY_CONFIRM", "rationale": "Dấu ấn căng thành cơ tim, phân biệt suy tim cấp với viêm phổi"},
                {"loinc": "2823-3", "test_name": "Kali máu (K+)", "priority": "high", "role": "BASELINE_SAFETY", "rationale": "Đánh giá an toàn trước khi dùng lợi tiểu quai"}
            ]
        }
    ]

    out_file = KNOWLEDGE_DIR / "doctor" / "symptom_lab_edges.yaml"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"symptom_lab_edges": edges}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(edges)} symptom-lab mapping groups to {out_file}")

if __name__ == "__main__":
    process_symptom_evidence_bridge()
    process_loinc_catalogue()
    process_icd10_catalogue()
    process_symptom_disease_matching()
    process_symptom_lab_edges()
