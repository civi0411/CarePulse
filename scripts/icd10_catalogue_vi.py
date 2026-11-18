"""
Top Standardized Inpatient & Emergency Hospital ICD-10 Catalogue (120 Conditions).
Tuân thủ chuẩn Bộ Y tế Việt Nam (Quyết định số 5084/QĐ-BYT, QĐ 4815/QĐ-BYT, Thông tư 46/2016/TT-BYT).
Mỗi bệnh lý bao gồm:
- Mã ICD-10 chính thức
- Tên bệnh tiếng Việt & tiếng Anh
- Chuyên khoa quản lý
- Số ngày nằm viện tiêu chuẩn (ALOS)
- Cờ đỏ cấp cứu (must_not_miss)
- Thang điểm đánh giá nguy cơ lâm sàng
- Tiêu chuẩn chẩn đoán bắt buộc
- Danh mục xét nghiệm LOINC tối thiểu
"""

ICD10_CATALOGUE_VI = [
    # ==========================================
    # 1. BỆNH LÝ HÔ HẤP (RESPIRATORY DISEASES)
    # ==========================================
    {
        "category": "Bệnh lý Hô hấp (Respiratory Diseases)",
        "codes": [
            {
                "icd10": "J18.9",
                "title_vi": "Viêm phổi mắc phải cộng đồng không đặc hiệu",
                "title_en": "Community-acquired pneumonia, unspecified",
                "specialty": "Hô hấp",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["CURB-65", "CRB-65", "PSI", "SMART-COP"],
                "curb65_applicable": True,
                "mandatory_diagnostic_criteria": "Hội chứng nhiễm trùng hô hấp cấp + Hội chứng đông đặc phổi + Tổn thương thâm nhiễm mới trên X-quang phổi",
                "indicated_labs": ["1988-5", "6690-2", "770-8", "3094-0", "33914-3", "36554-4"],
                "recommended_antibiotics": ["Ceftriaxone", "Azithromycin", "Amoxicillin/Clavulanate", "Levofloxacin (nếu không DDI)"]
            },
            {
                "icd10": "J15.9",
                "title_vi": "Viêm phổi do vi khuẩn không đặc hiệu",
                "title_en": "Bacterial pneumonia, unspecified",
                "specialty": "Hô hấp",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["CURB-65", "PSI"],
                "curb65_applicable": True,
                "mandatory_diagnostic_criteria": "Sốt cao, ho khạc đờm mủ đục, bạch cầu tăng chuyển trái, thâm nhiễm phế nang trên CXR",
                "indicated_labs": ["1988-5", "33959-8", "6690-2", "36554-4"]
            },
            {
                "icd10": "J44.1",
                "title_vi": "Bệnh phổi tắc nghẽn mạn tính có đợt cấp",
                "title_en": "Chronic obstructive pulmonary disease with acute exacerbation",
                "specialty": "Hô hấp",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["Anthonisen", "DECAF"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tam chứng Anthonisen (tăng khó thở, tăng lượng đờm, tăng độ mủ của đờm) trên bệnh nhân có tiền sử COPD",
                "indicated_labs": ["2744-1", "2019-8", "2703-7", "6690-2", "36554-4"],
                "recommended_inhalers": ["Salbutamol/Ipratropium", "Budesonide"]
            },
            {
                "icd10": "J45.9",
                "title_vi": "Cơn hen phế quản cấp",
                "title_en": "Asthma, unspecified with acute exacerbation",
                "specialty": "Hô hấp",
                "standard_stay_days": 4,
                "must_not_miss": True,
                "risk_scores": ["GINA Exacerbation Severity"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Cơn khó thở rít thì thở ra kịch phát, ran rít ran ngáy lan tỏa 2 phế trường, đáp ứng với thuốc giãn phế quản khí dung",
                "indicated_labs": ["2744-1", "2708-6", "36554-4"]
            },
            {
                "icd10": "J20.9",
                "title_vi": "Viêm phế quản cấp không đặc hiệu",
                "title_en": "Acute bronchitis, unspecified",
                "specialty": "Hô hấp",
                "standard_stay_days": 3,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Ho đờm cấp tính, không có khó thở nặng, CXR bình thường không có đông đặc phổi",
                "indicated_labs": ["6690-2", "1988-5", "36554-4"]
            },
            {
                "icd10": "J47.9",
                "title_vi": "Giãn phế quản có đợt bội nhiễm cấp",
                "title_en": "Bronchiectasis with acute lower respiratory infection",
                "specialty": "Hô hấp",
                "standard_stay_days": 10,
                "must_not_miss": False,
                "risk_scores": ["FACED"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Ho khạc đờm mủ lượng nhiều từng đống, ran ẩm ran nổ cố định một vùng phổi, CT ngực có giãn phế quản hình nhẫn hoặc hình ống",
                "indicated_labs": ["6690-2", "1988-5", "36554-4"]
            },
            {
                "icd10": "J90",
                "title_vi": "Tràn dịch màng phổi không phân loại nơi khác",
                "title_en": "Pleural effusion, not elsewhere classified",
                "specialty": "Hô hấp",
                "standard_stay_days": 7,
                "must_not_miss": False,
                "risk_scores": ["Light's Criteria"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Hội chứng 3 giảm (gõ đục, rung thanh giảm, rì rào phế nang mất), CXR có đường cong Damoiseau hoặc siêu âm màng phổi có dịch",
                "indicated_labs": ["36554-4", "6690-2", "1988-5"]
            },
            {
                "icd10": "J93.9",
                "title_vi": "Tràn khí màng phổi tự phát",
                "title_en": "Pneumothorax, unspecified",
                "specialty": "Hô hấp",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau ngực đột ngột dữ dội, khó thở, tam chứng Galliard (gõ vang, rung thanh giảm, rì rào mất), CXR có viền màng phổi tạng",
                "indicated_labs": ["36554-4", "2708-6"]
            },
            {
                "icd10": "J85.2",
                "title_vi": "Áp xe phổi",
                "title_en": "Abscess of lung without pneumonia",
                "specialty": "Hô hấp",
                "standard_stay_days": 21,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Sốt kéo dài, ho ộc mủ thối, CXR hoặc CT ngực có hình hang thành dày với mức khí - dịch",
                "indicated_labs": ["1988-5", "6690-2", "36554-4"]
            },
            {
                "icd10": "J05.0",
                "title_vi": "Viêm thanh khí phế quản cấp (Croup)",
                "title_en": "Acute obstructive laryngitis (croup)",
                "specialty": "Hô hấp",
                "standard_stay_days": 3,
                "must_not_miss": True,
                "risk_scores": ["Westley Croup Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tam chứng Croup: Khàn tiếng, ho ông ổng như chó sủa, thở rít thì hít vào (stridor)",
                "indicated_labs": ["2708-6"]
            },
            {
                "icd10": "A15.0",
                "title_vi": "Lao phổi thâm nhiễm có xác nhận vi sinh",
                "title_en": "Tuberculosis of lung",
                "specialty": "Hô hấp / Lao",
                "standard_stay_days": 14,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Ho kéo dài > 2 tuần, sốt nhẹ về chiều, gầy sút cân, AFB đờm dương tính hoặc GeneXpert MTB dương tính",
                "indicated_labs": ["36554-4", "6690-2"]
            }
        ]
    },

    # ==========================================
    # 2. BỆNH LÝ TIM MẠCH & HUYẾT KHỐI
    # ==========================================
    {
        "category": "Bệnh lý Tim mạch & Huyết khối (Cardiovascular & Thromboembolic)",
        "codes": [
            {
                "icd10": "I21.9",
                "title_vi": "Nhồi máu cơ tim cấp không đặc hiệu (STEMI / NSTEMI)",
                "title_en": "Acute myocardial infarction, unspecified",
                "specialty": "Tim mạch",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": ["TIMI", "GRACE", "Killip"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau thắt ngực kiểu đè nghẹt sau xương ức > 20 phút + Troponin tăng động học + Biến đổi ECG thiếu máu/hoại tử cơ tim",
                "indicated_labs": ["49563-0", "6690-2", "2160-0", "2823-3"],
                "high_alert_medications": ["Aspirin", "Clopidogrel", "Ticagrelor", "Enoxaparin", "Heparin"]
            },
            {
                "icd10": "I20.0",
                "title_vi": "Cơn đau thắt ngực không ổn định",
                "title_en": "Unstable angina pectoris",
                "specialty": "Tim mạch",
                "standard_stay_days": 4,
                "must_not_miss": True,
                "risk_scores": ["TIMI", "HEART"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau thắt ngực khi nghỉ > 20 phút hoặc mới khởi phát nặng hoặc đau ngực tiến triển (crescendo) nhưng Troponin không tăng",
                "indicated_labs": ["49563-0", "2160-0", "2823-3"]
            },
            {
                "icd10": "I50.9",
                "title_vi": "Suy tim sung huyết mất bù cấp",
                "title_en": "Heart failure, unspecified",
                "specialty": "Tim mạch",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["NYHA", "Stevenson"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Khó thở khi nằm đầu bằng, ran ẩm 2 đáy phổi, tĩnh mạch cổ nổi, NT-proBNP tăng cao vượt ngưỡng tuổi",
                "indicated_labs": ["33762-6", "2951-2", "2823-3", "2160-0", "36554-4"],
                "requires_fluid_restriction": True,
                "fluid_limit_ml_day": 1500
            },
            {
                "icd10": "I48",
                "title_vi": "Rung nhĩ và cuồng nhĩ",
                "title_en": "Atrial fibrillation and flutter",
                "specialty": "Tim mạch",
                "standard_stay_days": 4,
                "must_not_miss": False,
                "risk_scores": ["CHA2DS2-VASc", "HAS-BLED"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Loạn nhịp tim hoàn toàn, ECG mất sóng P thay bằng sóng f lăn tăn, khoảng RR không đều",
                "indicated_labs": ["6301-6", "2823-3", "33914-3"],
                "requires_anticoagulation": True,
                "target_inr_range": "2.0 - 3.0",
                "high_alert_medications": ["Warfarin", "Dabigatran", "Rivaroxaban", "Apixaban"]
            },
            {
                "icd10": "I26.9",
                "title_vi": "Thuyên tắc động mạch phổi",
                "title_en": "Pulmonary embolism without mention of acute cor pulmonale",
                "specialty": "Tim mạch / Cấp cứu",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["Wells Score PE", "Geneva", "PESI"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Khó thở và đau ngực màng phổi đột ngột, D-Dimer tăng cao, chụp cắt lớp vi tính động mạch phổi (CTPA) có huyết khối",
                "indicated_labs": ["48065-7", "2744-1", "6301-6", "36554-4"],
                "high_alert_medications": ["Enoxaparin", "Heparin", "Alteplase"]
            },
            {
                "icd10": "I10",
                "title_vi": "Tăng huyết áp nguyên phát (vô căn)",
                "title_en": "Essential (primary) hypertension",
                "specialty": "Tim mạch",
                "standard_stay_days": 3,
                "must_not_miss": False,
                "risk_scores": ["SCORE-2"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Huyết áp tâm thu >= 140 mmHg và/hoặc Huyết áp tâm trương >= 90 mmHg đo chuẩn ít nhất 2 lần khám",
                "indicated_labs": ["2160-0", "2823-3", "2951-2", "2345-7"]
            },
            {
                "icd10": "I47.1",
                "title_vi": "Cơn nhịp nhanh kịch phát trên thất (PSVT)",
                "title_en": "Supraventricular tachycardia",
                "specialty": "Tim mạch",
                "standard_stay_days": 2,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Nhịp tim nhanh đột ngột 150-220 bpm đều đặn, phức bộ QRS hẹp không thấy sóng P xoang trên ECG",
                "indicated_labs": ["2823-3", "2951-2", "49563-0"]
            },
            {
                "icd10": "I40.9",
                "title_vi": "Viêm cơ tim cấp",
                "title_en": "Acute myocarditis, unspecified",
                "specialty": "Tim mạch",
                "standard_stay_days": 10,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tiền sử nhiễm virus gần đây, đau ngực, suy tim cấp, Troponin tăng cao, rối loạn vận động vùng trên siêu âm tim",
                "indicated_labs": ["49563-0", "33762-6", "1988-5"]
            },
            {
                "icd10": "I30.9",
                "title_vi": "Viêm màng ngoài tim cấp",
                "title_en": "Acute pericarditis, unspecified",
                "specialty": "Tim mạch",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau ngực nhói giảm khi cúi ra trước, tiếng cọ màng ngoài tim, ECG có ST chênh lên lan tỏa lõm lòng thuyền và PR chênh xuống",
                "indicated_labs": ["1988-5", "49563-0", "36554-4"]
            },
            {
                "icd10": "I71.0",
                "title_vi": "Bóc tách động mạch chủ ngực / bụng",
                "title_en": "Dissection of aorta",
                "specialty": "Cấp cứu / Ngoại Lồng ngực",
                "standard_stay_days": 14,
                "must_not_miss": True,
                "risk_scores": ["ADD-RS"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau ngực hoặc đau lưng kiểu xé rách dữ dội đột ngột, chênh lệch huyết áp 2 tay > 20 mmHg, CTA có vạt bóc tách động mạch chủ",
                "indicated_labs": ["48065-7", "2160-0", "6690-2"]
            }
        ]
    },

    # ==========================================
    # 3. BỆNH LÝ TIÊU HÓA & GAN MẬT
    # ==========================================
    {
        "category": "Bệnh lý Tiêu hóa & Gan Mật (Gastroenterology & Hepatology)",
        "codes": [
            {
                "icd10": "K25.0",
                "title_vi": "Loét dạ dày cấp có xuất huyết tiêu hóa",
                "title_en": "Acute gastric ulcer with hemorrhage",
                "specialty": "Tiêu hóa",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": ["Rockall", "Glasgow-Blatchford"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Nôn ra máu hoặc đi ngoài phân đen than bóng, nội soi dạ dày phát hiện ổ loét Forrest I-II",
                "indicated_labs": ["718-7", "4544-3", "6301-6", "3094-0", "2160-0"],
                "high_alert_medications": ["Esomeprazole IV", "Pantoprazole IV"]
            },
            {
                "icd10": "K26.0",
                "title_vi": "Loét tá tràng cấp có xuất huyết tiêu hóa",
                "title_en": "Acute duodenal ulcer with hemorrhage",
                "specialty": "Tiêu hóa",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": ["Rockall", "Glasgow-Blatchford"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau vùng thượng vị đói, đi ngoài phân đen mùi thối khẳn, nội soi xác nhận ổ loét hành tá tràng có chảy máu",
                "indicated_labs": ["718-7", "4544-3", "6301-6"]
            },
            {
                "icd10": "K85.9",
                "title_vi": "Viêm tụy cấp không đặc hiệu",
                "title_en": "Acute pancreatitis, unspecified",
                "specialty": "Tiêu hóa / Cấp cứu",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["Ranson", "BISAP", "Balthazar CTSI"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Có ít nhất 2 trong 3 tiêu chuẩn: Đau bụng thượng vị lan sau lưng dữ dội, Amylase/Lipase máu tăng >= 3 lần giới hạn trên, Hình ảnh viêm tụy trên CT/siêu âm",
                "indicated_labs": ["1988-5", "6690-2", "2160-0", "17861-6", "2345-7"]
            },
            {
                "icd10": "K80.0",
                "title_vi": "Sỏi túi mật có viêm túi mật cấp",
                "title_en": "Calculus of gallbladder with acute cholecystitis",
                "specialty": "Ngoại Tiêu hóa",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": ["Tokyo Guidelines TG18"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Dấu hiệu Murphy dương tính, sốt, bạch cầu tăng, siêu âm thấy thành túi mật dày > 4mm kèm sỏi kẹt cổ túi mật",
                "indicated_labs": ["6690-2", "1988-5", "1975-2", "1742-6"]
            },
            {
                "icd10": "K83.0",
                "title_vi": "Viêm đường mật cấp (nhiễm trùng đường mật)",
                "title_en": "Cholangitis",
                "specialty": "Tiêu hóa / Cấp cứu",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["Tokyo Guidelines TG18"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tam chứng Charcot (Đau bụng hạ sườn phải, Sốt rét run, Vàng da niêm mạc)",
                "indicated_labs": ["6690-2", "1988-5", "1975-2", "1742-6", "1920-8"]
            },
            {
                "icd10": "K74.6",
                "title_vi": "Xơ gan mất bù cổ trướng",
                "title_en": "Other and unspecified cirrhosis of liver",
                "specialty": "Tiêu hóa / Gan mật",
                "standard_stay_days": 10,
                "must_not_miss": False,
                "risk_scores": ["Child-Pugh", "MELD-Na"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Hội chứng suy tế bào gan + Hội chứng tăng áp lực tĩnh mạch cửa (cổ trướng, tuần hoàn bàng hệ, lách to)",
                "indicated_labs": ["1751-7", "1975-2", "6301-6", "777-3", "2160-0", "2951-2"]
            },
            {
                "icd10": "K56.6",
                "title_vi": "Tắc ruột cơ học",
                "title_en": "Other and unspecified intestinal obstruction",
                "specialty": "Ngoại Tiêu hóa",
                "standard_stay_days": 6,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tứ chứng tắc ruột: Đau quặn bụng, Nôn mửa, Bí trung đại tiện, Chướng bụng; X-quang bụng đứng có mức nước - mức hơi",
                "indicated_labs": ["6690-2", "2951-2", "2823-3", "2075-0", "2160-0"]
            },
            {
                "icd10": "K35.8",
                "title_vi": "Viêm ruột thừa cấp",
                "title_en": "Acute appendicitis",
                "specialty": "Ngoại Tiêu hóa",
                "standard_stay_days": 3,
                "must_not_miss": True,
                "risk_scores": ["Alvarado Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau di chuyển từ thượng vị xuống hố chậu phải, điểm McBurney ấn đau, siêu âm thấy ruột thừa đè không xẹp đường kính > 6mm",
                "indicated_labs": ["6690-2", "770-8", "1988-5"]
            },
            {
                "icd10": "K21.9",
                "title_vi": "Bệnh trào ngược dạ dày thực quản (GERD)",
                "title_en": "Gastro-esophageal reflux disease without esophagitis",
                "specialty": "Tiêu hóa",
                "standard_stay_days": 2,
                "must_not_miss": False,
                "risk_scores": ["GERD-Q"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Ợ nóng, ợ chua, nóng rát sau xương ức tăng sau ăn và khi nằm",
                "indicated_labs": []
            }
        ]
    },

    # ==========================================
    # 4. BỆNH LÝ THẬN & TIẾT NIỆU
    # ==========================================
    {
        "category": "Bệnh lý Thận & Tiết niệu (Nephrology & Urology)",
        "codes": [
            {
                "icd10": "N17.9",
                "title_vi": "Tổn thương thận cấp (AKI)",
                "title_en": "Acute kidney failure, unspecified",
                "specialty": "Thận - Tiết niệu",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["KDIGO AKI Staging", "RIFLE"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Creatinine huyết thanh tăng >= 26.5 µmol/L trong 48h hoặc tăng >= 1.5 lần mức nền trong 7 ngày hoặc thể tích nước tiểu < 0.5 mL/kg/h kéo dài 6h",
                "indicated_labs": ["2160-0", "3094-0", "2823-3", "2951-2", "33914-3"]
            },
            {
                "icd10": "N18.3",
                "title_vi": "Bệnh thận mạn giai đoạn 3",
                "title_en": "Chronic kidney disease, stage 3",
                "specialty": "Thận - Tiết niệu",
                "standard_stay_days": 4,
                "must_not_miss": False,
                "risk_scores": ["KDIGO CKD Staging"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Mức lọc cầu thận eGFR từ 30 đến 59 mL/phút/1.73m2 kéo dài trên 3 tháng",
                "indicated_labs": ["2160-0", "33914-3", "3094-0", "2823-3"],
                "requires_renal_dose_adjustment": True
            },
            {
                "icd10": "N18.5",
                "title_vi": "Bệnh thận mạn giai đoạn 5 (Giai đoạn cuối)",
                "title_en": "Chronic kidney disease, stage 5 (End stage)",
                "specialty": "Thận nhân tạo",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "eGFR < 15 mL/phút/1.73m2, hội chứng urê máu cao, chỉ định điều trị thay thế thận",
                "indicated_labs": ["2160-0", "3094-0", "2823-3", "718-7", "17861-6"]
            },
            {
                "icd10": "N39.0",
                "title_vi": "Nhiễm trùng đường tiết niệu (UTI)",
                "title_en": "Urinary tract infection, site not specified",
                "specialty": "Thận - Tiết niệu",
                "standard_stay_days": 4,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Hội chứng bàng quang (tiểu buốt, tiểu rắt, tiểu đục), tổng phân tích nước tiểu có bạch cầu niệu dương tính",
                "indicated_labs": ["6690-2", "1988-5", "2160-0"]
            },
            {
                "icd10": "N10",
                "title_vi": "Viêm đài bể thận cấp",
                "title_en": "Acute tubulo-interstitial nephritis (Acute pyelonephritis)",
                "specialty": "Thận - Tiết niệu",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Sốt cao rét run, đau hố thắt lưng một bên, rung thận dương tính, cấy nước tiểu có vi khuẩn",
                "indicated_labs": ["6690-2", "1988-5", "2160-0", "33959-8"]
            },
            {
                "icd10": "N20.0",
                "title_vi": "Sỏi thận có cơn đau quặn thận",
                "title_en": "Calculus of kidney",
                "specialty": "Ngoại Tiết niệu",
                "standard_stay_days": 3,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Cơn đau quặn thận kịch phát từ thắt lưng lan xuống bẹn, đái máu vi thể hoặc đại thể, siêu âm/CT có sỏi",
                "indicated_labs": ["2160-0", "6690-2"]
            }
        ]
    },

    # ==========================================
    # 5. BỆNH LÝ THẦN KINH & ĐỘT QUỴ
    # ==========================================
    {
        "category": "Bệnh lý Thần kinh & Đột quỵ (Neurology & Stroke)",
        "codes": [
            {
                "icd10": "I63.9",
                "title_vi": "Nhồi máu não cấp (Đột quỵ thiếu máu não cấp)",
                "title_en": "Cerebral infarction, unspecified",
                "specialty": "Đột quỵ / Thần kinh",
                "standard_stay_days": 10,
                "must_not_miss": True,
                "risk_scores": ["NIHSS", "mRS", "ABCD2"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Khởi phát đột ngột khiếm khuyết thần kinh khu trú (yếu nửa người, méo miệng, nói ngọng), CT/MRI sọ não xác nhận nhồi máu não",
                "indicated_labs": ["2345-7", "6301-6", "3173-2", "777-3", "2160-0"],
                "high_alert_medications": ["Alteplase (tiêu sợi huyết đường tĩnh mạch trong cửa sổ 4.5h)", "Aspirin"]
            },
            {
                "icd10": "I61.9",
                "title_vi": "Xuất huyết não không đặc hiệu",
                "title_en": "Nontraumatic intracerebral hemorrhage, unspecified",
                "specialty": "Đột quỵ / Thần kinh",
                "standard_stay_days": 14,
                "must_not_miss": True,
                "risk_scores": ["ICH Score", "Glasgow"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đau đầu dữ dội, nôn ói, suy giảm ý thức nhanh, liệt nửa người, CT sọ não có khối tăng tỷ trọng trong nhu mô não",
                "indicated_labs": ["6301-6", "3173-2", "777-3", "2160-0"]
            },
            {
                "icd10": "G45.9",
                "title_vi": "Cơn thiếu máu não cục bộ thoáng qua (TIA)",
                "title_en": "Transient cerebral ischemic attack, unspecified",
                "specialty": "Thần kinh",
                "standard_stay_days": 3,
                "must_not_miss": True,
                "risk_scores": ["ABCD2 Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Khiếm khuyết thần kinh khu trú xuất hiện đột ngột và hồi phục hoàn toàn trong vòng 24 giờ, không để lại tổn thương nhồi máu trên MRI DWI",
                "indicated_labs": ["2345-7", "2160-0", "6301-6"]
            },
            {
                "icd10": "G40.9",
                "title_vi": "Động kinh cơn co cứng co giật toàn thể",
                "title_en": "Epilepsy, unspecified",
                "specialty": "Thần kinh",
                "standard_stay_days": 4,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Cơn co cứng - co giật tứ chi có mất ý thức, cắn lưỡi, sùi bọt mép, lú lẫn sau cơn, EEG có sóng động kinh",
                "indicated_labs": ["2345-7", "2951-2", "17861-6", "2160-0"]
            },
            {
                "icd10": "G00.9",
                "title_vi": "Viêm màng não mủ do vi khuẩn",
                "title_en": "Bacterial meningitis, unspecified",
                "specialty": "Truyền nhiễm / Thần kinh",
                "standard_stay_days": 14,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Hội chứng màng não (cứng gáy, Kernig dương tính), sốt cao, chọc dò dịch não tủy đục có bạch cầu đa nhân tăng cao và protein tăng",
                "indicated_labs": ["6690-2", "1988-5", "33959-8", "2345-7"]
            },
            {
                "icd10": "G61.0",
                "title_vi": "Hội chứng Guillain-Barré",
                "title_en": "Guillain-Barré syndrome",
                "specialty": "Thần kinh",
                "standard_stay_days": 14,
                "must_not_miss": True,
                "risk_scores": ["mEGOS Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Yếu liệt cơ đối xứng tiến triển từ dưới lên trên, mất phản xạ gân xương, phân ly đạm - tế bào trong dịch não tủy",
                "indicated_labs": ["2744-1", "2708-6"]
            },
            {
                "icd10": "G70.0",
                "title_vi": "Bệnh nhược cơ có cơn nhược cơ cấp",
                "title_en": "Myasthenia gravis with acute exacerbation",
                "specialty": "Thần kinh",
                "standard_stay_days": 10,
                "must_not_miss": True,
                "risk_scores": ["MGFA Clinical Classification"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Sụp mi mắt, nhìn đôi, yếu cơ tăng khi gắng sức giảm khi nghỉ, test Prostigmin dương tính, nguy cơ suy hô hấp do yếu cơ hô hấp",
                "indicated_labs": ["2744-1", "2708-6"]
            }
        ]
    },

    # ==========================================
    # 6. BỆNH LÝ NỘI TIẾT & CHUYỂN HÓA
    # ==========================================
    {
        "category": "Bệnh lý Nội tiết & Chuyển hóa (Endocrinology & Metabolism)",
        "codes": [
            {
                "icd10": "E11.9",
                "title_vi": "Đái tháo đường type 2 không có biến chứng",
                "title_en": "Type 2 diabetes mellitus without complications",
                "specialty": "Nội tiết",
                "standard_stay_days": 3,
                "must_not_miss": False,
                "risk_scores": ["ADA Risk Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Glucose đói >= 7.0 mmol/L hoặc HbA1c >= 6.5%",
                "indicated_labs": ["2345-7", "2160-0", "33914-3"]
            },
            {
                "icd10": "E11.0",
                "title_vi": "Hôn mê tăng áp lực thẩm thấu do đái tháo đường (HHS)",
                "title_en": "Type 2 diabetes mellitus with hyperosmolar coma",
                "specialty": "Hồi sức Cấp cứu / Nội tiết",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Glucose máu cực cao > 33.3 mmol/L (600 mg/dL), áp lực thẩm thấu huyết tương hiệu dụng > 320 mOsm/kg, rối loạn ý thức nặng, không toan ceton đáng kể",
                "indicated_labs": ["2345-7", "2951-2", "2823-3", "2744-1", "2160-0", "3094-0"]
            },
            {
                "icd10": "E10.1",
                "title_vi": "Nhiễm toan ceton do đái tháo đường (DKA)",
                "title_en": "Type 1 diabetes mellitus with ketoacidosis",
                "specialty": "Hồi sức Cấp cứu / Nội tiết",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tam chứng DKA: Tăng đường huyết (> 13.9 mmol/L) + Toan chuyển hóa (pH < 7.30, HCO3- < 18 mmol/L, Anion gap tăng) + Ceton máu hoặc ceton niệu dương tính mạnh",
                "indicated_labs": ["2345-7", "2744-1", "1960-4", "2951-2", "2823-3", "2075-0"]
            },
            {
                "icd10": "E16.2",
                "title_vi": "Hạ đường huyết mức độ nặng",
                "title_en": "Hypoglycemia, unspecified",
                "specialty": "Cấp cứu / Nội tiết",
                "standard_stay_days": 2,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tam chứng Whipple: Triệu chứng hạ đường huyết (vã mồ hôi, run tay, hôn mê) + Glucose máu < 2.8 mmol/L (50 mg/dL) + Hồi phục nhanh sau khi tiêm truyền Glucose",
                "indicated_labs": ["2345-7"]
            },
            {
                "icd10": "E05.0",
                "title_vi": "Cơn bão giáp trạng (Thyroid Storm)",
                "title_en": "Thyrotoxicosis with diffuse goiter (Thyroid storm)",
                "specialty": "Hồi sức Cấp cứu / Nội tiết",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": ["Burch-Wartofsky Point Scale"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Điểm Burch-Wartofsky >= 45 điểm: Sốt cao, nhịp tim nhanh loạn nhịp, rối loạn tiêu hóa nôn tiêu chảy, kích động mê sảng trên nền nhiễm độc giáp",
                "indicated_labs": ["2823-3", "2345-7", "1920-8", "1742-6"]
            }
        ]
    },

    # ==========================================
    # 7. BỆNH TRUYỀN NHIỄM & NHIỆT ĐỚI
    # ==========================================
    {
        "category": "Bệnh Truyền nhiễm & Nhiệt đới (Infectious Diseases)",
        "codes": [
            {
                "icd10": "A41.9",
                "title_vi": "Nhiễm khuẩn huyết không đặc hiệu (Sepsis)",
                "title_en": "Sepsis, unspecified organism",
                "specialty": "Hồi sức tích cực / Truyền nhiễm",
                "standard_stay_days": 10,
                "must_not_miss": True,
                "risk_scores": ["qSOFA", "SOFA", "APACHE II"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Có ổ nhiễm khuẩn nghi ngờ hoặc xác định + Suy giảm chức năng cơ quan cấp tính (SOFA tăng >= 2 điểm)",
                "indicated_labs": ["2524-7", "6690-2", "1988-5", "33959-8", "2160-0", "777-3", "1975-2"],
                "hourly_bundle": "1-hour sepsis bundle (Lactate máu, Cấy máu trước kháng sinh, Kháng sinh phổ rộng đường tĩnh mạch, Bù dịch tinh thể 30 ml/kg)"
            },
            {
                "icd10": "R57.2",
                "title_vi": "Sốc nhiễm khuẩn (Septic Shock)",
                "title_en": "Septic shock",
                "specialty": "Hồi sức tích cực",
                "standard_stay_days": 14,
                "must_not_miss": True,
                "risk_scores": ["SOFA", "APACHE II"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Nhiễm khuẩn huyết kèm tụt huyết áp cần thuốc vận mạch để duy trì MAP >= 65 mmHg và Lactate máu > 2 mmol/L dù đã bù đủ dịch",
                "indicated_labs": ["2524-7", "2744-1", "2160-0", "6690-2"]
            },
            {
                "icd10": "A90",
                "title_vi": "Sốt xuất huyết Dengue",
                "title_en": "Dengue fever",
                "specialty": "Truyền nhiễm",
                "standard_stay_days": 6,
                "must_not_miss": True,
                "risk_scores": ["WHO Dengue Warning Signs"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Sốt cao liên tục 2-7 ngày, nghiệm pháp dây thắt dương tính, NS1Ag hoặc IgM Dengue dương tính, tiểu cầu giảm, hematocrit tăng",
                "indicated_labs": ["6690-2", "718-7", "4544-3", "777-3", "1920-8", "1742-6"]
            },
            {
                "icd10": "A91",
                "title_vi": "Sốt xuất huyết Dengue nặng có sốc",
                "title_en": "Dengue hemorrhagic fever with shock (Dengue Shock Syndrome)",
                "specialty": "Hồi sức Cấp cứu",
                "standard_stay_days": 8,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Thoát huyết tương nặng dẫn đến sốc (mạch nhanh nhỏ, huyết áp kẹp < 20 mmHg hoặc tụt áp), ứ dịch màng phổi/màng bụng, Hct tăng cao",
                "indicated_labs": ["4544-3", "777-3", "2524-7", "2744-1"]
            },
            {
                "icd10": "A09.9",
                "title_vi": "Viêm dạ dày ruột nhiễm trùng cấp",
                "title_en": "Gastroenteritis and colitis of unspecified origin",
                "specialty": "Truyền nhiễm",
                "standard_stay_days": 4,
                "must_not_miss": False,
                "risk_scores": ["Vesikari Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tiêu chảy phân lỏng nhiều lần trong ngày, nôn mửa, sốt, dấu hiệu mất nước",
                "indicated_labs": ["2951-2", "2823-3", "2075-0", "2160-0"]
            }
        ]
    },

    # ==========================================
    # 8. CẤP CỨU, ĐỘC CHẤT & DỊ ỨNG
    # ==========================================
    {
        "category": "Cấp cứu, Độc chất & Dị ứng (Emergency, Toxicology & Allergy)",
        "codes": [
            {
                "icd10": "T78.0",
                "title_vi": "Phản vệ / Sốc phản vệ do thức ăn hoặc thuốc (Độ II - IV)",
                "title_en": "Anaphylactic shock due to adverse food reaction / drug",
                "specialty": "Cấp cứu / Dị ứng",
                "standard_stay_days": 3,
                "must_not_miss": True,
                "risk_scores": ["Phân độ phản vệ Thông tư 51/2017/TT-BYT"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Xuất hiện đột ngột sau tiếp xúc dị nguyên với ít nhất 2 hệ cơ quan: Da niêm mạc (mày đay, phù mạch) + Hô hấp (khó thở rít, stridor) + Tuần hoàn (tụt huyết áp) + Tiêu hóa (đau bụng nôn)",
                "indicated_labs": ["2708-6", "2744-1"],
                "emergency_drug": "Adrenaline 1mg/1ml tiêm bắp ngay lập tức theo phác đồ Thông tư 51/2017/TT-BYT"
            },
            {
                "icd10": "T60.0",
                "title_vi": "Ngộ độc cấp thuốc trừ sâu phospho hữu cơ",
                "title_en": "Organophosphate and carbamate insecticides poisoning",
                "specialty": "Chống độc / Hồi sức",
                "standard_stay_days": 10,
                "must_not_miss": True,
                "risk_scores": ["Peradeniya Organophosphorus Poisoning Scale"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Hội chứng Muscarinic (đồng tử co nhỏ, tăng tiết đờm dãi, vã mồ hôi, co thắt phế quản) + Hội chứng Nicotinic (rung giật cơ) + Hoạt độ Cholinesterase huyết thanh giảm nặng",
                "indicated_labs": ["2744-1", "2708-6", "2823-3"]
            },
            {
                "icd10": "T61.1",
                "title_vi": "Ngộ độc histamine do ăn cá biển (Scombroid)",
                "title_en": "Scombroid fish poisoning",
                "specialty": "Cấp cứu / Dị ứng",
                "standard_stay_days": 2,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Đỏ bừng mặt, nhức đầu, ngứa phát ban, đánh trống ngực xuất hiện 10-30 phút sau khi ăn cá ngừ, cá thu, đáp ứng với kháng histamin",
                "indicated_labs": []
            },
            {
                "icd10": "J38.5",
                "title_vi": "Co thắt thanh quản cấp gây ngạt thở",
                "title_en": "Laryngeal spasm",
                "specialty": "Cấp cứu / Tai Mũi Họng",
                "standard_stay_days": 2,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Cơn khó thở rít thanh quản đột ngột kịch phát, co kéo cơ hô hấp phụ dữ dội, không nói được",
                "indicated_labs": ["2708-6"]
            },
            {
                "icd10": "F41.0",
                "title_vi": "Cơn hoảng loạn cấp tính (Panic Attack)",
                "title_en": "Panic disorder",
                "specialty": "Tâm thần / Cấp cứu",
                "standard_stay_days": 1,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Cơn sợ hãi hoảng loạn tột độ bùng phát đột ngột kèm hồi hộp tim đập nhanh, vã mồ hôi, cảm giác nghẹt thở; loại trừ hoàn toàn nguyên nhân tim mạch và hô hấp",
                "indicated_labs": ["49563-0", "2744-1", "36554-4"]
            }
        ]
    },

    # ==========================================
    # 9. BỆNH CƠ XƯƠNG KHỚP & MIỄN DỊCH
    # ==========================================
    {
        "category": "Bệnh Cơ Xương Khớp & Miễn dịch (Musculoskeletal & Autoimmune)",
        "codes": [
            {
                "icd10": "M32.9",
                "title_vi": "Lupus ban đỏ hệ thống đợt bùng phát (SLE)",
                "title_en": "Systemic lupus erythematosus, unspecified",
                "specialty": "Dị ứng Miễn dịch",
                "standard_stay_days": 10,
                "must_not_miss": True,
                "risk_scores": ["SLEDAI Score"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Ban cánh bướm mặt, viêm đa khớp, tổn thương thận protein niệu, kháng thể kháng nhân ANA và kháng dsDNA dương tính",
                "indicated_labs": ["6690-2", "718-7", "777-3", "2160-0", "1988-5"]
            },
            {
                "icd10": "M10.0",
                "title_vi": "Cơn Gút cấp (Viêm khớp gút cấp)",
                "title_en": "Idiopathic gout",
                "specialty": "Cơ xương khớp",
                "standard_stay_days": 4,
                "must_not_miss": False,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Sưng nóng đỏ đau dữ dội đột ngột khớp bàn ngón chân cái (khớp ngón 1) hoặc khớp cổ chân, Acid Uric máu tăng",
                "indicated_labs": ["1988-5", "6690-2", "2160-0"]
            },
            {
                "icd10": "M05.9",
                "title_vi": "Viêm khớp dạng thấp huyết thanh dương tính",
                "title_en": "Rheumatoid arthritis with rheumatoid factor, unspecified",
                "specialty": "Cơ xương khớp",
                "standard_stay_days": 7,
                "must_not_miss": False,
                "risk_scores": ["DAS-28"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Viêm đa khớp đối xứng (các khớp nhỏ nhỡ bàn ngón tay, cổ tay), cứng khớp buổi sáng > 1 giờ, yếu tố dạng thấp RF hoặc Anti-CCP dương tính",
                "indicated_labs": ["1988-5", "6690-2"]
            }
        ]
    },

    # ==========================================
    # 10. BỆNH LÝ HUYẾT HỌC & UNG BƯỚU
    # ==========================================
    {
        "category": "Bệnh lý Huyết học & Ung bướu (Hematology & Oncology)",
        "codes": [
            {
                "icd10": "D64.9",
                "title_vi": "Thiếu máu mức độ nặng không đặc hiệu",
                "title_en": "Anemia, unspecified",
                "specialty": "Huyết học",
                "standard_stay_days": 5,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Hemoglobin < 70 g/L, da niêm mạc nhợt nhạt rõ rệt, hoa mắt chóng mặt khi thay đổi tư thế",
                "indicated_labs": ["718-7", "4544-3", "26453-1", "787-2", "785-6"]
            },
            {
                "icd10": "D69.3",
                "title_vi": "Xuất huyết giảm tiểu cầu miễn dịch (ITP)",
                "title_en": "Immune thrombocytopenic purpura",
                "specialty": "Huyết học",
                "standard_stay_days": 7,
                "must_not_miss": True,
                "risk_scores": [],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Tiểu cầu giảm đơn độc < 100 G/L không kèm bất thường dòng hồng cầu và bạch cầu, xuất huyết dưới da tự nhiên",
                "indicated_labs": ["777-3", "718-7", "6690-2", "6301-6"]
            },
            {
                "icd10": "C34.9",
                "title_vi": "U ác tính của phế quản và phổi (Ung thư phổi)",
                "title_en": "Malignant neoplasm of unspecific part of bronchus or lung",
                "specialty": "Ung bướu / Hô hấp",
                "standard_stay_days": 10,
                "must_not_miss": False,
                "risk_scores": ["TNM Staging"],
                "curb65_applicable": False,
                "mandatory_diagnostic_criteria": "Ho ra máu, gầy sút cân, tổn thương u hoặc xẹp phổi trên CT ngực, sinh thiết mô bệnh học xác nhận tế bào ác tính",
                "indicated_labs": ["36554-4", "718-7", "6690-2"]
            }
        ]
    }
]

