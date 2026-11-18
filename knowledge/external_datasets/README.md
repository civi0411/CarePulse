# KHO DỮ LIỆU CHUẨN Y KHOA NGOẠI SINH (CAREPULSE EXTERNAL CLINICAL DATASETS)

> [!NOTE]
> Toàn bộ các bộ dữ liệu trong thư mục này được thu thập từ các cơ sở dữ liệu mở quốc tế (Mila DDXPlus NeurIPS Benchmark, ClinicalML EMR Knowledge Graph, WHO ICD-10 full raw catalogue).
> **Phân định ranh giới:** Dùng làm tài nguyên nền tảng để nghiên cứu, sinh ca bệnh thực nghiệm và benchmark thuật toán offline (Offline Benchmark Only).
> **Lưu ý an toàn:** Core Knowledge Graph vận hành và Lưới an toàn Deterministic trong bệnh viện được xây dựng trực tiếp từ `knowledge/shared_standards/` và các tài liệu đã được chuyên gia y tế thẩm định trong `doctor/`, `pharmacist/`, `nurse/`.

---

## 1. CẤU TRÚC THƯ MỤC & DANH MỤC DỮ LIỆU ĐÃ TẢI VỀ

```
knowledge/external_datasets/
├── symptoms_and_diagnoses/             # Dữ liệu Triệu chứng -> Bệnh lý & Chẩn đoán phân biệt
│   ├── ddxplus_evidences.json          # 120 KB - Toàn bộ Triệu chứng, Dấu hiệu & Tiền sử (Mila DDXPlus)
│   ├── ddxplus_conditions.json         # 21 KB - Toàn bộ Bệnh lý & Chẩn đoán phân biệt DDx (Mila DDXPlus)
│   ├── health_knowledge_graph_emr.csv  # 81 KB - Ma trận 157 Bệnh x 491 Triệu chứng (270k EMRs)
│   └── symptom_disease_network.csv     # 72 KB - 2,130 Cạnh liên kết Triệu chứng - Bệnh tật (Symptom-X)
│
├── laboratory_loinc/                   # Dữ liệu Phòng Xét nghiệm & Ngưỡng chuẩn LOINC
│   ├── loinc_lab_reasonable_ranges.csv # 13 KB - Bảng mã LOINC, Đơn vị, Khoảng tham chiếu (Min/Max/Mean)
│   └── loinc_data_dictionary.csv       # 3.5 KB - Từ điển định nghĩa các trường dữ liệu LOINC
│
├── patient_cases/                      # 134,529 Hồ sơ ca bệnh lâm sàng thực nghiệm (Mila DDXPlus)
│   ├── release_test_patients.zip       # 18.9 MB (Nén)
│   └── release_test_patients           # 84 MB (CSV) - Tuổi, Giới tính, Triệu chứng khởi phát, Bệnh học, DDx
│
└── icd10_codes/                        # Danh mục Chẩn đoán Quốc tế ICD-10
    └── icd10_full_catalogue.csv        # 14.6 MB - Toàn bộ 70,000+ mã ICD-10-CM kèm mô tả chi tiết
```

---

## 2. CHI TIẾT TỪNG BỘ DỮ LIỆU (DATASET PROVENANCE & SCHEMAS)

### 2.0. Hồ sơ ca bệnh thực nghiệm (`patient_cases/`)

1. **`release_test_patients` (134,529 ca bệnh)**:
   * **Nguồn**: Viện AI Mila (NeurIPS 2022).
   * **Các trường dữ liệu**:
     * `AGE`: Độ tuổi bệnh nhân (từ 1 đến 100+ tuổi).
     * `SEX`: Giới tính (`M`/`F`).
     * `INITIAL_EVIDENCE`: Triệu chứng ban đầu khiến bệnh nhân đến khám (Chief Complaint, ví dụ `E_53` là ho khạc, `E_201` là khó thở).
     * `EVIDENCES`: Mảng toàn bộ bằng chứng/triệu chứng xuất hiện trên bệnh nhân kèm giá trị đo lường (`E_48` sốt, `E_54` tính chất đau ngực, v.v.).
     * `PATHOLOGY`: Chẩn đoán bệnh lý gốc đã được xác định (Ground Truth).
     * `DIFFERENTIAL_DIAGNOSIS`: Phân bố xác suất chẩn đoán phân biệt giữa các bệnh lý tương đồng.


### 2.1. Phân nhóm Triệu chứng & Bệnh lý (`symptoms_and_diagnoses/`)

1. **`ddxplus_evidences.json` & `ddxplus_conditions.json`**:
   * **Nguồn**: Viện AI Mila (Quebec AI Institute) — NeurIPS 2022 Benchmark Dataset for Automatic Medical Diagnosis (`mila-iqia/ddxplus`).
   * **Nội dung**:
     * `ddxplus_evidences.json`: Chứa toàn bộ các triệu chứng cơ năng, thực thể và tiền sử bệnh nhân (ví dụ: `E_48` sốt, `E_53` ho, `E_201` khó thở, tiền sử hút thuốc, v.v.) với câu hỏi khám bệnh, kiểu dữ liệu (nhị phân, đa lựa chọn).
     * `ddxplus_conditions.json`: Chứa định nghĩa các bệnh lý hô hấp, tim mạch, tiêu hóa... kèm danh sách triệu chứng đặc trưng, mức độ nặng và các chẩn đoán phân biệt (Differential Diagnoses).

2. **`health_knowledge_graph_emr.csv`**:
   * **Nguồn**: MIT Clinical ML Group (`clinicalml/HealthKnowledgeGraph`).
   * **Nội dung**: Đồ thị tri thức bệnh học được học máy trực tiếp từ hơn **270,000 hồ sơ bệnh án điện tử (EMRs)**.
   * **Cấu trúc**: `Diseases`, `Symptoms` kèm trọng số xác suất lâm sàng thực tế (ví dụ: `pneumonia -> fever (0.198), cough (0.165), shortness of breath (0.128)...`).

3. **`symptom_disease_network.csv`**:
   * **Nguồn**: Symptom-Disease Bipartite Network (`deshanadesai/Symptom-X-`).
   * **Nội dung**: 2,130 cặp liên kết có trọng số `Source (Disease), Target (Symptom), Weight` phục vụ xây dựng đồ thị hai phía giữa bệnh và triệu chứng.

---

### 2.2. Phân nhóm Xét nghiệm & Ngưỡng LOINC (`laboratory_loinc/`)

1. **`loinc_lab_reasonable_ranges.csv`**:
   * **Nguồn**: Precision Health Intelligence LOINC Harmonization Framework.
   * **Nội dung**: Bảng tham chiếu các xét nghiệm phổ biến nhất trong bệnh viện:
     * Cột: `loinc_code`, `loinc_name`, `unit_code`, `unit_name`, `min_reasonable`, `max_reasonable`, `mean`, `median`.
     * Bao gồm: Glucose, Creatinine, Urea, CRP, Bạch cầu (WBC), Tiểu cầu (Platelets), Khí máu, v.v.

2. **`loinc_data_dictionary.csv`**:
   * Định nghĩa cấu trúc trường và kiểu dữ liệu cho bảng chuẩn hóa xét nghiệm.

---

### 2.3. Phân nhóm Danh mục Bệnh ICD-10 (`icd10_codes/`)

1. **`icd10_full_catalogue.csv`**:
   * **Nguồn**: WHO / CMS Official ICD-10 Clinical Modification Catalogue.
   * **Quy mô**: 14.6 MB, gồm hơn **70,000 mã bệnh**.
   * **Cột**: `Category Code, Diagnosis Code, Full Code, Abbreviated Description, Full Description, Category Title`.
   * **Ứng dụng**: Tra cứu mã ICD-10 chính thức của Bộ Y tế và quốc tế, đảm bảo AI không bị hallucinate mã chẩn đoán.

