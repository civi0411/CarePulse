"""
Vietnamese Hospital LOINC Reference Catalogue & Panic Bounds (ISO 15189 / Thông tư 35/2016/TT-BYT).
Định nghĩa danh mục xét nghiệm chuẩn Bộ Y tế Việt Nam:
1. Đơn vị đo lường chuẩn SI (mmol/L, µmol/L, G/L, g/L).
2. Hai lớp ngưỡng:
   - Sanity Bounds: Lọc lỗi nhập liệu / Mẫu hủy / Giá trị bất khả thi sinh học.
   - Clinical Bounds: Khoảng tham chiếu sinh lý (normal_min/max) và Ngưỡng báo động đỏ phòng xét nghiệm (critical_low/high / Panic Lab Values).
"""

CORE_CLINICAL_PANELS = {
    # 1. Dấu ấn Viêm & Nhiễm khuẩn (Inflammation & Sepsis)
    "1988-5": {
        "name_vi": "Định lượng CRP (C-reactive protein)",
        "name_en": "C-reactive protein in Serum/Plasma",
        "panel": "INFLAMMATION_SEPSIS",
        "unit": "mg/L",
        "sanity_bounds": {"min_reasonable": 0.0, "max_reasonable": 500.0},
        "clinical_bounds": {"normal_min": 0.0, "normal_max": 5.0, "critical_low": None, "critical_high": 100.0},
        "clinical_rationale": "Dấu ấn viêm cấp tính nhạy nhất, theo dõi đáp ứng điều trị kháng sinh"
    },
    "33959-8": {
        "name_vi": "Định lượng Procalcitonin (PCT)",
        "name_en": "Procalcitonin in Serum/Plasma",
        "panel": "INFLAMMATION_SEPSIS",
        "unit": "ng/mL",
        "sanity_bounds": {"min_reasonable": 0.0, "max_reasonable": 100.0},
        "clinical_bounds": {"normal_min": 0.0, "normal_max": 0.05, "critical_low": None, "critical_high": 2.0},
        "clinical_rationale": "Phân biệt nhiễm khuẩn vi khuẩn với virus, hướng dẫn chỉ định và ngừng kháng sinh"
    },
    "2524-7": {
        "name_vi": "Định lượng Acid Lactic (Lactate máu)",
        "name_en": "Lactate in Blood",
        "panel": "INFLAMMATION_SEPSIS",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 0.2, "max_reasonable": 30.0},
        "clinical_bounds": {"normal_min": 0.5, "normal_max": 2.0, "critical_low": None, "critical_high": 4.0},
        "clinical_rationale": "Đánh giá giảm tưới máu mô và chuyển hóa kỵ khí trong sốc nhiễm khuẩn (Tiêu chuẩn Sepsis-3)"
    },

    # 2. Huyết học (Hematology)
    "6690-2": {
        "name_vi": "Tổng số lượng Bạch cầu (WBC)",
        "name_en": "Leukocytes count in Blood",
        "panel": "HEMATOLOGY",
        "unit": "G/L",
        "sanity_bounds": {"min_reasonable": 0.2, "max_reasonable": 100.0},
        "clinical_bounds": {"normal_min": 4.0, "normal_max": 10.0, "critical_low": 2.0, "critical_high": 25.0},
        "clinical_rationale": "Phản ứng viêm toàn thân; < 2.0 G/L báo động giảm bạch cầu hạt nguy cơ nhiễm trùng cơ hội"
    },
    "770-8": {
        "name_vi": "Tỷ lệ Bạch cầu đa nhân trung tính (NEU %)",
        "name_en": "Neutrophils/Leukocytes in Blood",
        "panel": "HEMATOLOGY",
        "unit": "%",
        "sanity_bounds": {"min_reasonable": 0.0, "max_reasonable": 100.0},
        "clinical_bounds": {"normal_min": 45.0, "normal_max": 75.0, "critical_low": None, "critical_high": 90.0},
        "clinical_rationale": "Chuyển trái (tăng tỷ lệ neutrophil) phản ánh tình trạng nhiễm khuẩn cấp"
    },
    "718-7": {
        "name_vi": "Định lượng Hemoglobin (Huyết sắc tố)",
        "name_en": "Hemoglobin in Blood",
        "panel": "HEMATOLOGY",
        "unit": "g/L",
        "sanity_bounds": {"min_reasonable": 20.0, "max_reasonable": 250.0},
        "clinical_bounds": {"normal_min": 120.0, "normal_max": 170.0, "critical_low": 70.0, "critical_high": 200.0},
        "clinical_rationale": "< 70 g/L là ngưỡng báo động đỏ cần chỉ định truyền khối hồng cầu cấp"
    },
    "4544-3": {
        "name_vi": "Thể tích khối hồng cầu (Hematocrit - Hct)",
        "name_en": "Hematocrit in Blood",
        "panel": "HEMATOLOGY",
        "unit": "%",
        "sanity_bounds": {"min_reasonable": 10.0, "max_reasonable": 75.0},
        "clinical_bounds": {"normal_min": 37.0, "normal_max": 50.0, "critical_low": 20.0, "critical_high": 60.0},
        "clinical_rationale": "Đánh giá cô đặc máu trong sốc sốt xuất huyết hoặc mất máu cấp"
    },
    "777-3": {
        "name_vi": "Số lượng Tiểu cầu (Platelets - PLT)",
        "name_en": "Platelets count in Blood",
        "panel": "HEMATOLOGY",
        "unit": "G/L",
        "sanity_bounds": {"min_reasonable": 5.0, "max_reasonable": 2000.0},
        "clinical_bounds": {"normal_min": 150.0, "normal_max": 450.0, "critical_low": 50.0, "critical_high": 1000.0},
        "clinical_rationale": "< 50 G/L chống chỉ định thuốc chống đông; < 20 G/L nguy cơ xuất huyết não tự nhiên"
    },

    # 3. Chức năng Thận & Chuyển hóa (Renal & Metabolic)
    "3094-0": {
        "name_vi": "Định lượng Urê máu (BUN / Urea)",
        "name_en": "Urea nitrogen in Serum/Plasma",
        "panel": "RENAL_METABOLIC",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 0.5, "max_reasonable": 60.0},
        "clinical_bounds": {"normal_min": 2.5, "normal_max": 7.5, "critical_low": None, "critical_high": 20.0},
        "clinical_rationale": "Tiêu chí U trong CURB-65 (> 7.0 mmol/L); > 20 mmol/L nguy cơ hội chứng ure huyết cao"
    },
    "2160-0": {
        "name_vi": "Định lượng Creatinine huyết thanh",
        "name_en": "Creatinine in Serum/Plasma",
        "panel": "RENAL_METABOLIC",
        "unit": "µmol/L",
        "sanity_bounds": {"min_reasonable": 15.0, "max_reasonable": 1800.0},
        "clinical_bounds": {"normal_min": 62.0, "normal_max": 115.0, "critical_low": None, "critical_high": 350.0},
        "clinical_rationale": "Đánh giá tổn thương thận cấp AKI (KDIGO) và theo dõi độc tính thận của thuốc"
    },
    "33914-3": {
        "name_vi": "Mức lọc cầu thận ước tính (eGFR theo CKD-EPI)",
        "name_en": "Glomerular filtration rate estimated",
        "panel": "RENAL_METABOLIC",
        "unit": "mL/min/1.73m2",
        "sanity_bounds": {"min_reasonable": 2.0, "max_reasonable": 160.0},
        "clinical_bounds": {"normal_min": 90.0, "normal_max": 120.0, "critical_low": 15.0, "critical_high": None},
        "clinical_rationale": "Cơ sở chỉnh liều kháng sinh thải qua thận (Levofloxacin, Cefepime, Vancomycin)"
    },
    "2823-3": {
        "name_vi": "Điện giải đồ - Kali máu (K+)",
        "name_en": "Potassium in Serum/Plasma",
        "panel": "RENAL_METABOLIC",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 1.5, "max_reasonable": 10.0},
        "clinical_bounds": {"normal_min": 3.5, "normal_max": 5.0, "critical_low": 2.8, "critical_high": 6.0},
        "clinical_rationale": "Báo động đỏ loạn nhịp tim; K+ < 2.8 gây xoắn đỉnh, K+ > 6.0 gây rung thất ngừng tim"
    },
    "2951-2": {
        "name_vi": "Điện giải đồ - Natri máu (Na+)",
        "name_en": "Sodium in Serum/Plasma",
        "panel": "RENAL_METABOLIC",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 90.0, "max_reasonable": 185.0},
        "clinical_bounds": {"normal_min": 135.0, "normal_max": 145.0, "critical_low": 120.0, "critical_high": 160.0},
        "clinical_rationale": "Rối loạn áp lực thẩm thấu; Na+ < 120 mmol/L gây phù não, co giật hôn mê"
    },
    "2075-0": {
        "name_vi": "Điện giải đồ - Clo máu (Cl-)",
        "name_en": "Chloride in Serum/Plasma",
        "panel": "RENAL_METABOLIC",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 60.0, "max_reasonable": 150.0},
        "clinical_bounds": {"normal_min": 98.0, "normal_max": 106.0, "critical_low": 80.0, "critical_high": 125.0},
        "clinical_rationale": "Tính khoảng trống Anion (Anion Gap) phân biệt toan chuyển hóa"
    },
    "17861-6": {
        "name_vi": "Định lượng Canxi toàn phần",
        "name_en": "Calcium in Serum/Plasma",
        "panel": "RENAL_METABOLIC",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 1.0, "max_reasonable": 5.0},
        "clinical_bounds": {"normal_min": 2.15, "normal_max": 2.55, "critical_low": 1.60, "critical_high": 3.20},
        "clinical_rationale": "Đánh giá rối loạn chuyển hóa canxi, viêm tụy cấp, cơn Tetany"
    },
    "2345-7": {
        "name_vi": "Định lượng Glucose máu lúc đói",
        "name_en": "Glucose in Serum/Plasma",
        "panel": "ENDOCRINE",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 1.0, "max_reasonable": 55.0},
        "clinical_bounds": {"normal_min": 3.9, "normal_max": 6.4, "critical_low": 2.8, "critical_high": 25.0},
        "clinical_rationale": "< 2.8 mmol/L hạ đường huyết nguy hiểm; > 25.0 mmol/L nguy cơ toan ceton DKA hoặc tăng ALTT HHS"
    },

    # 4. Chức năng Gan & Mật (Hepatic & Biliary)
    "1920-8": {
        "name_vi": "Hoạt độ AST (GOT)",
        "name_en": "Aspartate aminotransferase in Serum/Plasma",
        "panel": "HEPATIC",
        "unit": "U/L",
        "sanity_bounds": {"min_reasonable": 5.0, "max_reasonable": 5000.0},
        "clinical_bounds": {"normal_min": 10.0, "normal_max": 40.0, "critical_low": None, "critical_high": 1000.0},
        "clinical_rationale": "Tổn thương hủy hoại tế bào gan cấp tính do thuốc, virus hoặc độc chất"
    },
    "1742-6": {
        "name_vi": "Hoạt độ ALT (GPT)",
        "name_en": "Alanine aminotransferase in Serum/Plasma",
        "panel": "HEPATIC",
        "unit": "U/L",
        "sanity_bounds": {"min_reasonable": 5.0, "max_reasonable": 5000.0},
        "clinical_bounds": {"normal_min": 10.0, "normal_max": 40.0, "critical_low": None, "critical_high": 1000.0},
        "clinical_rationale": "Đặc hiệu cao cho tổn thương nhu mô gan"
    },
    "1975-2": {
        "name_vi": "Định lượng Bilirubin toàn phần",
        "name_en": "Bilirubin.total in Serum/Plasma",
        "panel": "HEPATIC",
        "unit": "µmol/L",
        "sanity_bounds": {"min_reasonable": 2.0, "max_reasonable": 700.0},
        "clinical_bounds": {"normal_min": 5.0, "normal_max": 17.1, "critical_low": None, "critical_high": 150.0},
        "clinical_rationale": "Đánh giá vàng da tan máu, vàng da tắc mật hoặc suy tế bào gan"
    },
    "1751-7": {
        "name_vi": "Định lượng Albumin huyết thanh",
        "name_en": "Albumin in Serum/Plasma",
        "panel": "HEPATIC",
        "unit": "g/L",
        "sanity_bounds": {"min_reasonable": 10.0, "max_reasonable": 60.0},
        "clinical_bounds": {"normal_min": 35.0, "normal_max": 50.0, "critical_low": 20.0, "critical_high": None},
        "clinical_rationale": "Tiêu chí A trong thang điểm SMART-COP (< 35 g/L); phản ánh áp lực keo máu"
    },

    # 5. Tim mạch & Đông máu (Cardiac & Coagulation)
    "49563-0": {
        "name_vi": "Định lượng Troponin T siêu nhạy (hs-cTnT)",
        "name_en": "Troponin T.cardiac in Serum/Plasma by High sensitivity",
        "panel": "CARDIAC",
        "unit": "ng/L",
        "sanity_bounds": {"min_reasonable": 1.0, "max_reasonable": 10000.0},
        "clinical_bounds": {"normal_min": 0.0, "normal_max": 14.0, "critical_low": None, "critical_high": 100.0},
        "clinical_rationale": "Tiêu chuẩn vàng xác định hoại tử cơ tim trong nhồi máu cơ tim cấp (NSTEMI / STEMI)"
    },
    "33762-6": {
        "name_vi": "Định lượng NT-proBNP",
        "name_en": "N-terminal proBNP in Serum/Plasma",
        "panel": "CARDIAC",
        "unit": "pg/mL",
        "sanity_bounds": {"min_reasonable": 10.0, "max_reasonable": 35000.0},
        "clinical_bounds": {"normal_min": 0.0, "normal_max": 125.0, "critical_low": None, "critical_high": 1800.0},
        "clinical_rationale": "Phân biệt khó thở do suy tim sung huyết cấp với khó thở do bệnh lý phế quản phổi"
    },
    "6301-6": {
        "name_vi": "Tỷ lệ chuẩn hóa quốc tế (INR)",
        "name_en": "INR in Blood by Coagulation assay",
        "panel": "COAGULATION",
        "unit": "Ratio",
        "sanity_bounds": {"min_reasonable": 0.5, "max_reasonable": 15.0},
        "clinical_bounds": {"normal_min": 0.8, "normal_max": 1.2, "critical_low": None, "critical_high": 4.5},
        "clinical_rationale": "Theo dõi dùng thuốc chống đông kháng Vitamin K (Warfarin); INR > 4.5 nguy cơ xuất huyết đe dọa tính mạng"
    },
    "3173-2": {
        "name_vi": "Thời gian Thromboplastin một phần hoạt hóa (aPTT)",
        "name_en": "aPTT in Blood by Coagulation assay",
        "panel": "COAGULATION",
        "unit": "giây",
        "sanity_bounds": {"min_reasonable": 15.0, "max_reasonable": 150.0},
        "clinical_bounds": {"normal_min": 25.0, "normal_max": 35.0, "critical_low": None, "critical_high": 70.0},
        "clinical_rationale": "Theo dõi điều trị Heparin tiêu chuẩn không phân đoạn"
    },
    "48065-7": {
        "name_vi": "Định lượng D-Dimer",
        "name_en": "D-dimer FEU in Platelet poor plasma",
        "panel": "COAGULATION",
        "unit": "ng/mL",
        "sanity_bounds": {"min_reasonable": 50.0, "max_reasonable": 20000.0},
        "clinical_bounds": {"normal_min": 0.0, "normal_max": 500.0, "critical_low": None, "critical_high": 2000.0},
        "clinical_rationale": "Giá trị dự đoán âm tính cao để loại trừ thuyên tắc phổi (PE) và huyết khối tĩnh mạch sâu (DVT)"
    },

    # 6. Khí máu động mạch (Arterial Blood Gas - ABG)
    "2744-1": {
        "name_vi": "pH Máu động mạch",
        "name_en": "pH of Arterial blood",
        "panel": "ARTERIAL_BLOOD_GAS",
        "unit": "pH",
        "sanity_bounds": {"min_reasonable": 6.80, "max_reasonable": 7.80},
        "clinical_bounds": {"normal_min": 7.35, "normal_max": 7.45, "critical_low": 7.20, "critical_high": 7.60},
        "clinical_rationale": "Tiêu chí P trong SMART-COP (pH < 7.35); pH < 7.20 gây ức chế cơ tim và giãn mạch sốc"
    },
    "2019-8": {
        "name_vi": "Phân áp CO2 máu động mạch (PaCO2)",
        "name_en": "Carbon dioxide partial pressure in Arterial blood",
        "panel": "ARTERIAL_BLOOD_GAS",
        "unit": "mmHg",
        "sanity_bounds": {"min_reasonable": 10.0, "max_reasonable": 130.0},
        "clinical_bounds": {"normal_min": 35.0, "normal_max": 45.0, "critical_low": 20.0, "critical_high": 65.0},
        "clinical_rationale": "Đánh giá suy hô hấp tăng CO2 máu ở bệnh nhân COPD và chỉ định thở máy không xâm nhập BiPAP"
    },
    "2703-7": {
        "name_vi": "Phân áp O2 máu động mạch (PaO2)",
        "name_en": "Oxygen partial pressure in Arterial blood",
        "panel": "ARTERIAL_BLOOD_GAS",
        "unit": "mmHg",
        "sanity_bounds": {"min_reasonable": 20.0, "max_reasonable": 300.0},
        "clinical_bounds": {"normal_min": 80.0, "normal_max": 100.0, "critical_low": 50.0, "critical_high": None},
        "clinical_rationale": "PaO2 < 60 mmHg xác định suy hô hấp giảm oxy máu; < 50 mmHg cần đặt nội khí quản thở máy"
    },
    "1960-4": {
        "name_vi": "Bicarbonate máu động mạch (HCO3-)",
        "name_en": "Bicarbonate in Arterial blood",
        "panel": "ARTERIAL_BLOOD_GAS",
        "unit": "mmol/L",
        "sanity_bounds": {"min_reasonable": 5.0, "max_reasonable": 50.0},
        "clinical_bounds": {"normal_min": 22.0, "normal_max": 26.0, "critical_low": 12.0, "critical_high": 38.0},
        "clinical_rationale": "Đánh giá mức độ bù trừ thận trong toan kiềm chuyển hóa"
    },
    "2708-6": {
        "name_vi": "Độ bão hòa Oxy máu động mạch (SaO2 / SpO2)",
        "name_en": "Oxygen saturation in Blood",
        "panel": "ARTERIAL_BLOOD_GAS",
        "unit": "%",
        "sanity_bounds": {"min_reasonable": 40.0, "max_reasonable": 100.0},
        "clinical_bounds": {"normal_min": 95.0, "normal_max": 100.0, "critical_low": 90.0, "critical_high": None},
        "clinical_rationale": "Chỉ số sinh tồn thiết yếu; SpO2 < 90% là chỉ định thở oxy liệu pháp khẩn cấp"
    },

    # 7. Chẩn đoán hình ảnh (Imaging)
    "36554-4": {
        "name_vi": "Chụp X-quang Ngực Thẳng (CXR)",
        "name_en": "Chest X-ray PA view",
        "panel": "IMAGING",
        "unit": "Bản ghi",
        "sanity_bounds": {"min_reasonable": None, "max_reasonable": None},
        "clinical_bounds": {"normal_min": None, "normal_max": None, "critical_low": None, "critical_high": None},
        "clinical_rationale": "Tiêu chuẩn vàng bắt buộc để xác nhận tổn thương đông đặc thùy phổi trong viêm phổi mắc phải cộng đồng"
    }
}

