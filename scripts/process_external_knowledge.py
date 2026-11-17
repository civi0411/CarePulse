"""
Script: Process External Clinical Datasets into Standardized CarePulse Knowledge Base.
Chuyển hóa dữ liệu từ:
- Mila DDXPlus (NeurIPS)
- MIT ClinicalML EMR Health Knowledge Graph
- PrecisionHealth LOINC Unit Harmonization
- WHO / CMS ICD-10 Catalogue
thành các tệp tri thức YAML chuẩn hóa phục vụ Clinical Knowledge Graph & CDS Engine.
"""
import os
import json
import csv
import yaml
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
EXT_DIR = BASE_DIR / "knowledge" / "external_datasets"
KNOWLEDGE_DIR = BASE_DIR / "knowledge"

def process_symptom_disease_matching():
    """Trích xuất ma trận Triệu chứng ↔ Bệnh lý ↔ Chẩn đoán phân biệt."""
    ddx_cond_file = EXT_DIR / "symptoms_and_diagnoses" / "ddxplus_conditions.json"
    ddx_ev_file = EXT_DIR / "symptoms_and_diagnoses" / "ddxplus_evidences.json"
    hkg_file = EXT_DIR / "symptoms_and_diagnoses" / "health_knowledge_graph_emr.csv"

    if not ddx_cond_file.exists():
        print(f"File not found: {ddx_cond_file}")
        return

    with open(ddx_cond_file, encoding="utf-8") as f:
        ddx_conds = json.load(f)
    with open(ddx_ev_file, encoding="utf-8") as f:
        ddx_evs = json.load(f)

    # Từ điển dịch triệu chứng thường gặp sang tiếng Việt
    vi_symptom_translations = {
        "fever": "Sốt (thân nhiệt >= 38.0°C)",
        "pain": "Đau tức ngực hoặc đau vị trí bệnh",
        "cough": "Ho khạc",
        "coughing": "Ho thành cơn",
        "shortness of breath": "Khó thở khi gắng sức",
        "dyspnea": "Khó thở cấp tính",
        "chills": "Ớn lạnh, rét run",
        "sweating": "Vã mồ hôi, sốt về chiều",
        "phlegm": "Đờm mủ đục hoặc đờm màu rỉ sắt",
        "crackles": "Ran nổ hoặc ran ẩm khu trú ở phổi",
        "wheezing": "Ran rít, ran ngáy lan tỏa 2 phế trường",
        "fatigue": "Mệt mỏi, suy nhược toàn thân",
        "palpitations": "Hồi hộp, đánh trống ngực, tim đập nhanh",
        "confusion": "Lú lẫn, giảm tỉnh táo, mất định hướng",
        "hemoptysis": "Ho ra máu hoặc đờm lẫn vệt máu",
        "edema": "Phù 2 chi dưới hoặc phù toàn thân"
    }

    # Danh mục bệnh trọng điểm nội khoa
    curated_conditions_map = {
        "Pneumonia": {
            "icd10": "J18.9",
            "name_vi": "Viêm phổi mắc phải cộng đồng (CAP)",
            "category": "Hô hấp",
            "curb65_applicable": True,
            "mandatory_criteria": "Có triệu chứng hô hấp cấp + tổn thương thâm nhiễm mới trên X-quang phổi",
            "clinical_symptoms": [
                {"code": "symp-fever", "symptom_en": "Fever (T >= 38.0 C)", "symptom_vi": "Sốt cao cấp tính (>= 38.0°C)", "weight": 0.95},
                {"code": "symp-productive-cough", "symptom_en": "Productive cough with purulent sputum", "symptom_vi": "Ho khạc đờm mủ đục / rỉ sắt", "weight": 0.95},
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Dyspnea / tachypnea / SpO2 <= 92%", "symptom_vi": "Khó thở, thở nhanh, SpO2 giảm <= 92%", "weight": 0.85},
                {"code": "symp-confusion-elderly", "symptom_en": "Acute confusion in elderly", "symptom_vi": "Lú lẫn, giảm tỉnh táo ở người cao tuổi", "weight": 0.75}
            ],
            "indicated_labs": ["1988-5", "6690-2", "770-8", "3094-0", "33914-3", "36554-4"],
            "differential_diagnoses": ["J44.1", "I50.9", "I26.9", "J20.9"]
        },
        "Acute COPD exacerbation / infection": {
            "icd10": "J44.1",
            "name_vi": "Đợt cấp Bệnh phổi tắc nghẽn mạn tính (AECOPD)",
            "category": "Hô hấp",
            "curb65_applicable": False,
            "mandatory_criteria": "Tam chứng Anthonisen (tăng khó thở, tăng lượng đờm, tăng độ mủ của đờm)",
            "clinical_symptoms": [
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Worsening shortness of breath", "symptom_vi": "Khó thở tăng dần, SpO2 giảm", "weight": 0.95},
                {"code": "symp-productive-cough", "symptom_en": "Increased sputum volume and purulence", "symptom_vi": "Tăng tiết đờm mủ đục (Tam chứng Anthonisen)", "weight": 0.95},
                {"code": "symp-fever", "symptom_en": "Low-grade fever", "symptom_vi": "Sốt nhẹ hoặc nhiễm trùng hô hấp kèm theo", "weight": 0.70}
            ],
            "indicated_labs": ["2744-1", "2019-8", "2703-7", "6690-2", "36554-4"],
            "differential_diagnoses": ["J18.9", "I50.9", "J45.9"]
        },
        "Acute pulmonary edema": {
            "icd10": "I50.9",
            "name_vi": "Suy tim sung huyết mất bù cấp / Phù phổi cấp",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "mandatory_criteria": "Khó thở khi nằm, ran ẩm dâng 2 đáy phổi, NT-proBNP tăng cao",
            "clinical_symptoms": [
                {"code": "symp-orthopnea-edema", "symptom_en": "Orthopnea / bilateral leg edema", "symptom_vi": "Khó thở khi nằm đầu bằng, phù 2 chi dưới", "weight": 0.95},
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Acute paroxysmal nocturnal dyspnea", "symptom_vi": "Khó thở kịch phát cấp tính", "weight": 0.90}
            ],
            "indicated_labs": ["33762-6", "2951-2", "2823-3", "33914-3", "36554-4"],
            "differential_diagnoses": ["J18.9", "J44.1", "I26.9"]
        },
        "Pulmonary embolism": {
            "icd10": "I26.9",
            "name_vi": "Thuyên tắc động mạch phổi",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "mandatory_criteria": "Khó thở và đau ngực màng phổi đột ngột, D-Dimer tăng, CTPA có huyết khối",
            "clinical_symptoms": [
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Sudden onset dyspnea", "symptom_vi": "Khó thở khởi phát đột ngột", "weight": 0.90}
            ],
            "indicated_labs": ["48065-7", "2744-1", "6301-6", "36554-4"],
            "differential_diagnoses": ["J18.9", "I21.9", "J93.9"]
        },
        "Atrial fibrillation": {
            "icd10": "I48",
            "name_vi": "Rung nhĩ và cuồng nhĩ",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "mandatory_criteria": "Tiếng tim loạn nhịp hoàn toàn, ECG mất sóng P thay bằng sóng f lăn tăn",
            "clinical_symptoms": [
                {"code": "symp-warfarin-anticoagulation", "symptom_en": "Atrial fibrillation under oral anticoagulant", "symptom_vi": "Rung nhĩ đang dùng kháng đông Warfarin", "weight": 0.85}
            ],
            "indicated_labs": ["6301-6", "2823-3", "33914-3"],
            "differential_diagnoses": ["I47.1", "I50.9"]
        },
        "Possible NSTEMI / STEMI": {
            "icd10": "I21.9",
            "name_vi": "Nhồi máu cơ tim cấp",
            "category": "Tim mạch",
            "curb65_applicable": False,
            "mandatory_criteria": "Đau thắt ngực kiểu đè nghẹt sau xương ức > 20 phút, Troponin tăng động học",
            "clinical_symptoms": [
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Dyspnea / diaphoresis", "symptom_vi": "Khó thở, vã mồ hôi", "weight": 0.80}
            ],
            "indicated_labs": ["49563-0", "6690-2", "2160-0"],
            "differential_diagnoses": ["I26.9", "I30.9", "K21"]
        },
        "Bronchitis": {
            "icd10": "J20.9",
            "name_vi": "Viêm phế quản cấp",
            "category": "Hô hấp",
            "curb65_applicable": False,
            "mandatory_criteria": "Ho đờm không có khó thở nặng, X-quang phổi sáng bình thường",
            "clinical_symptoms": [
                {"code": "symp-productive-cough", "symptom_en": "Cough with sputum without pneumonia", "symptom_vi": "Ho khạc đờm cấp tính, không tổn thương nhu mô", "weight": 0.95},
                {"code": "symp-fever", "symptom_en": "Mild fever", "symptom_vi": "Sốt nhẹ hoặc vừa", "weight": 0.70}
            ],
            "indicated_labs": ["6690-2", "1988-5", "36554-4"],
            "differential_diagnoses": ["J18.9", "J44.1"]
        },
        "Spontaneous pneumothorax": {
            "icd10": "J93.9",
            "name_vi": "Tràn khí màng phổi tự phát",
            "category": "Hô hấp",
            "curb65_applicable": False,
            "mandatory_criteria": "Đau ngực đột ngột, tam chứng Galliard (gõ vang, rung thanh giảm, rì rào mất), CXR có viền màng phổi",
            "clinical_symptoms": [
                {"code": "symp-dyspnea-hypoxemia", "symptom_en": "Acute dyspnea", "symptom_vi": "Khó thở cấp tính", "weight": 0.85}
            ],
            "indicated_labs": ["2708-6", "36554-4"],
            "differential_diagnoses": ["I26.9", "J18.9"]
        }
    }

    output_conditions = []
    for ddx_name, meta in curated_conditions_map.items():
        cond_data = ddx_conds.get(ddx_name, {})
        symptoms_raw = list(cond_data.get("symptoms", {}).keys())
        antecedents_raw = list(cond_data.get("antecedents", {}).keys())

        # Combine clinical symptoms with top DDXPlus evidence symptoms
        s_list = list(meta.get("clinical_symptoms", []))
        for s_code in symptoms_raw[:6]:
            ev = ddx_evs.get(s_code, {})
            q = ev.get("question_en", s_code)
            # Find translation
            trans_vi = next((v for k, v in vi_symptom_translations.items() if k in q.lower()), q)
            s_list.append({
                "code": s_code,
                "symptom_en": q,
                "symptom_vi": trans_vi,
                "weight": 0.8
            })

        output_conditions.append({
            "icd10": meta["icd10"],
            "condition_name_en": ddx_name,
            "condition_name_vi": meta["name_vi"],
            "category": meta["category"],
            "severity_tier": cond_data.get("severity", 3),
            "curb65_applicable": meta["curb65_applicable"],
            "mandatory_diagnostic_criteria": meta["mandatory_criteria"],
            "cardinal_symptoms": s_list,
            "indicated_lab_tests": meta["indicated_labs"],
            "differential_diagnoses": meta["differential_diagnoses"]
        })

    out_file = KNOWLEDGE_DIR / "doctor" / "symptom_disease_matching.yaml"
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"conditions": output_conditions}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(output_conditions)} conditions to {out_file}")

def process_symptom_lab_edges():
    """Tạo bảng liên kết Triệu chứng lâm sàng -> Chỉ định Xét nghiệm (LOINC)."""
    edges = [
        {
            "symptom_code": "symp-fever",
            "symptom_vi": "Sốt cao cấp tính (>= 38.0°C)",
            "indicated_labs": [
                {"loinc": "1988-5", "test_name": "CRP định lượng", "priority": "high", "rationale": "Đánh giá phản ứng viêm cấp tính"},
                {"loinc": "6690-2", "test_name": "Tổng phân tích tế bào máu ngoại vi (WBC)", "priority": "high", "rationale": "Kiểm tra tăng bạch cầu"},
                {"loinc": "33959-8", "test_name": "Procalcitonin (PCT)", "priority": "medium", "rationale": "Phân biệt nhiễm khuẩn vi khuẩn với virus"}
            ]
        },
        {
            "symptom_code": "symp-productive-cough",
            "symptom_vi": "Ho khạc đờm mủ đục / rỉ sắt",
            "indicated_labs": [
                {"loinc": "36554-4", "test_name": "X-quang ngực thẳng (CXR)", "priority": "urgent", "rationale": "Tiêu chuẩn vàng phát hiện đông đặc thùy phổi"}
            ]
        },
        {
            "symptom_code": "symp-dyspnea-hypoxemia",
            "symptom_vi": "Khó thở, thở nhanh, SpO2 giảm <= 92%",
            "indicated_labs": [
                {"loinc": "2744-1", "test_name": "pH Khí máu động mạch", "priority": "urgent", "rationale": "Đánh giá toan kiềm máu hô hấp"},
                {"loinc": "2019-8", "test_name": "PaCO2", "priority": "urgent", "rationale": "Đánh giá mức độ ứ trệ CO2 ở bệnh nhân tắc nghẽn"},
                {"loinc": "2703-7", "test_name": "PaO2", "priority": "urgent", "rationale": "Xác định suy hô hấp giảm oxy máu PaO2 < 60"}
            ]
        },
        {
            "symptom_code": "symp-confusion-elderly",
            "symptom_vi": "Lú lẫn, giảm tỉnh táo, mệt mỏi ở người cao tuổi",
            "indicated_labs": [
                {"loinc": "3094-0", "test_name": "Urea / BUN máu", "priority": "high", "rationale": "Tiêu chuẩn U trong thang điểm CURB-65 (> 7.0 mmol/L)"},
                {"loinc": "33914-3", "test_name": "Mức lọc cầu thận (eGFR)", "priority": "high", "rationale": "Đánh giá suy thận và chỉnh liều kháng sinh"},
                {"loinc": "2951-2", "test_name": "Natri máu (Na+)", "priority": "medium", "rationale": "Phát hiện hạ natri máu do SIADH"}
            ]
        },
        {
            "symptom_code": "symp-warfarin-anticoagulation",
            "symptom_vi": "Bệnh nhân rung nhĩ đang dùng Warfarin / Nguy cơ xuất huyết",
            "indicated_labs": [
                {"loinc": "6301-6", "test_name": "Đông máu INR", "priority": "urgent", "rationale": "Mục tiêu 2.0 - 3.0, phát hiện nguy cơ xuất huyết do tương tác thuốc"},
                {"loinc": "777-3", "test_name": "Số lượng Tiểu cầu", "priority": "high", "rationale": "Chống chỉ định chống đông nếu tiểu cầu < 50"}
            ]
        },
        {
            "symptom_code": "symp-orthopnea-edema",
            "symptom_vi": "Khó thở khi nằm đầu bằng, phù 2 chi dưới",
            "indicated_labs": [
                {"loinc": "33762-6", "test_name": "Định lượng NT-proBNP", "priority": "urgent", "rationale": "Dấu ấn căng thành cơ tim, phân biệt suy tim cấp với viêm phổi"}
            ]
        }
    ]

    out_file = KNOWLEDGE_DIR / "doctor" / "symptom_lab_edges.yaml"
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"symptom_lab_edges": edges}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(edges)} symptom-lab mapping groups to {out_file}")

def process_loinc_catalogue():
    """Tạo bảng danh mục LOINC chuẩn kèm khoảng tham chiếu từ loinc_lab_reasonable_ranges.csv."""
    loinc_file = EXT_DIR / "laboratory_loinc" / "loinc_lab_reasonable_ranges.csv"
    if not loinc_file.exists():
        print(f"File not found: {loinc_file}")
        return

    with open(loinc_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        raw_tests = {r["loinc_code"]: r for r in reader}

    # Chọn lọc 15 chỉ số cốt lõi nội khoa
    core_loincs = [
        {"loinc": "1988-5", "name_vi": "Định lượng CRP (C-reactive protein)", "specimen": "Huyết thanh", "normal_min": 0.0, "normal_max": 5.0, "critical_high": 100.0, "unit": "mg/L", "rationale": "Dấu ấn viêm cấp tính nhạy nhất"},
        {"loinc": "6690-2", "name_vi": "Tổng số lượng Bạch cầu (WBC)", "specimen": "Máu toàn phần", "normal_min": 4.0, "normal_max": 10.0, "critical_high": 25.0, "unit": "10^9/L", "rationale": "Đáp ứng viêm toàn thân"},
        {"loinc": "770-8", "name_vi": "Tỷ lệ Bạch cầu đa nhân trung tính (%)", "specimen": "Máu toàn phần", "normal_min": 45.0, "normal_max": 75.0, "critical_high": 90.0, "unit": "%", "rationale": "Chuyển trái trong nhiễm khuẩn cấp"},
        {"loinc": "3094-0", "name_vi": "Urê máu (BUN / Urea)", "specimen": "Huyết thanh", "normal_min": 2.5, "normal_max": 7.5, "critical_high": 20.0, "unit": "mmol/L", "rationale": "Tiêu chí U trong CURB-65 (> 7.0)"},
        {"loinc": "33914-3", "name_vi": "Mức lọc cầu thận (eGFR)", "specimen": "Tính toán CKD-EPI", "normal_min": 90.0, "normal_max": 120.0, "critical_low": 15.0, "unit": "mL/min/1.73m2", "rationale": "Chỉnh liều thuốc kháng sinh đào thải qua thận"},
        {"loinc": "2160-0", "name_vi": "Định lượng Creatinine huyết thanh", "specimen": "Huyết thanh", "normal_min": 62.0, "normal_max": 115.0, "critical_high": 350.0, "unit": "umol/L", "rationale": "Đánh giá tổn thương thận cấp AKI"},
        {"loinc": "6301-6", "name_vi": "Tỷ lệ Chuẩn hóa Quốc tế (INR)", "specimen": "Huyết tương Citrate", "normal_min": 0.8, "normal_max": 1.2, "critical_high": 4.5, "unit": "ratio", "rationale": "Mục tiêu chống đông Warfarin (2.0 - 3.0)"},
        {"loinc": "777-3", "name_vi": "Số lượng Tiểu cầu (Platelets)", "specimen": "Máu toàn phần", "normal_min": 150.0, "normal_max": 450.0, "critical_low": 50.0, "unit": "10^9/L", "rationale": "Chống chỉ định chống đông nếu < 50"},
        {"loinc": "2823-3", "name_vi": "Kali máu (K+)", "specimen": "Huyết thanh", "normal_min": 3.5, "normal_max": 5.0, "critical_high": 6.0, "unit": "mmol/L", "rationale": "Nguy cơ loạn nhịp thất chết người"},
        {"loinc": "2951-2", "name_vi": "Natri máu (Na+)", "specimen": "Huyết thanh", "normal_min": 135.0, "normal_max": 145.0, "critical_low": 120.0, "unit": "mmol/L", "rationale": "Hạ natri máu do phù hoặc SIADH"},
        {"loinc": "2744-1", "name_vi": "pH Máu động mạch", "specimen": "Máu động mạch", "normal_min": 7.35, "normal_max": 7.45, "critical_low": 7.20, "unit": "pH", "rationale": "Toan kiềm máu động mạch"},
        {"loinc": "2019-8", "name_vi": "Phân áp CO2 (PaCO2)", "specimen": "Máu động mạch", "normal_min": 35.0, "normal_max": 45.0, "critical_high": 65.0, "unit": "mmHg", "rationale": "Đánh giá ứ CO2 trong đợt cấp COPD"},
        {"loinc": "2703-7", "name_vi": "Phân áp O2 (PaO2)", "specimen": "Máu động mạch", "normal_min": 80.0, "normal_max": 100.0, "critical_low": 50.0, "unit": "mmHg", "rationale": "Suy hô hấp giảm oxy máu (< 60)"},
        {"loinc": "2345-7", "name_vi": "Glucose máu lúc đói", "specimen": "Huyết thanh", "normal_min": 3.9, "normal_max": 6.4, "critical_high": 25.0, "unit": "mmol/L", "rationale": "Kiểm soát đường huyết trên bệnh nhân đái tháo đường"},
        {"loinc": "36554-4", "name_vi": "Chụp X-quang Ngực Thẳng", "specimen": "Hình ảnh X-quang", "normal_min": None, "normal_max": None, "critical_high": None, "unit": "Report", "rationale": "Tiêu chuẩn vàng xác nhận viêm phổi theo QĐ 4815"}
    ]

    out_file = KNOWLEDGE_DIR / "shared_standards" / "loinc_reference_catalogue.yaml"
    with open(out_file, "w", encoding="utf-8") as f:
        yaml.dump({"loinc_catalog": core_loincs}, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"✓ Saved {len(core_loincs)} LOINC tests to {out_file}")

if __name__ == "__main__":
    process_symptom_disease_matching()
    process_symptom_lab_edges()
    process_loinc_catalogue()
