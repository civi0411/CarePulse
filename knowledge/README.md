# CAREPULSE KNOWLEDGE ARCHITECTURE & DATA BOUNDARIES

> **Tài liệu:** Quy chuẩn phân tầng dữ liệu Tri thức Y khoa & Ranh giới an toàn  
> **Phiên bản:** 2.0-CANONICAL  
> **Tuân thủ:** 7 Bất biến An toàn (AGENTS.md) & Luật Khám chữa bệnh 2023  

---

## 1. BA VÙNG DỮ LIỆU TÁCH BẠCH TUYỆT ĐỐI TRONG CAREPULSE

Hệ thống CarePulse phân định rạch ròi 3 vùng dữ liệu độc lập về bản chất, vòng đời và quyền hạn truy cập:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CAREPULSE THREE-TIER DATA ARCHITECTURE                          │
└────────────────────────────────────────────────────────────────────────────────────────┘

 [VÙNG 1: DỮ LIỆU CA BỆNH VẬN HÀNH]       [VÙNG 2: TRI THỨC LÂM SÀNG CHUẨN]       [VÙNG 3: BỘ DỮ LIỆU NGHIÊN CỨU]
 (Operational Patient Data)              (Curated Clinical Knowledge)            (External Research Datasets)
 ───────────────────────────────────     ─────────────────────────────────       ─────────────────────────────────
 • Vị trí: core/domain/ & repos/         • Vị trí: knowledge/{shared_*,...}      • Vị trí: knowledge/external_datasets/
 • Gắn liền: patient_id, encounter_id    • Không chứa ID người bệnh               • Không chứa ID người bệnh
 • Dữ liệu động: Lab, Vitals, Y lệnh     • Dữ liệu tĩnh: Phác đồ BYT, Dược thư   • Dữ liệu thô học thuật: DDXPlus, EMR
 • Bảo vệ: Zero-PHI Airlock Redactor     • Vai trò: Dựng Knowledge Graph & DDI   • Vai trò: Offline Benchmark & Eval
 • Quyền: Human Signature Only (Gates)   • Quyền: Human Curate Only              • Tuyệt đối KHÔNG dùng làm luật cứng
```

---

## 2. CHI TIẾT PHÂN TẦNG TRONG THƯ MỤC `knowledge/`

Thư mục `knowledge/` chỉ chứa tri thức y khoa và dữ liệu tham chiếu (hoàn toàn không chứa thông tin cá nhân của bệnh nhân). Bên trong được chia làm 2 tầng rõ rệt:

### TẦNG A: TRI THỨC LÂM SÀNG THẨM ĐỊNH (CURATED CLINICAL STANDARDS)
> **Mục đích:** Là "Chân lý lâm sàng" (Ground Truth) để xây dựng **Core Knowledge Graph** và **Deterministic Safety Grid**. Đây là phanh an toàn tuyệt đối bảo vệ bệnh nhân.

1. **`knowledge/shared_standards/` (Danh mục Chuẩn hóa Dùng chung):**
   - `loinc_reference_catalogue.yaml`: 146 xét nghiệm LOINC chuẩn kèm 2 tầng ngưỡng (`sanity_bounds` chống lỗi gõ máy + `clinical_bounds` ngưỡng nguy kịch/hoảng loạn) và lý do lâm sàng.
   - `icd10_catalogue.yaml`: Danh mục mã bệnh ICD-10 chuẩn hóa theo Bộ Y tế Việt Nam.
   - `lab_reference_ranges.yaml`: Khoảng tham chiếu sinh hóa, huyết học chuẩn quốc tế.
   - `symptom_evidence_bridge.yaml`: Cầu nối từ triệu chứng tiếng Việt đời thường sang mã thực thể bằng chứng y khoa.

2. **`knowledge/doctor/` (Tri thức Bác sĩ Điều trị):**
   - `guidelines/cap_guideline_byt.yaml`: Phác đồ Viêm phổi CAP chính thống theo QĐ 4815/QĐ-BYT của Bộ Y tế.
   - `criteria/curb65_psi_criteria.yaml`: Thang điểm phân tầng nguy cơ lâm sàng: CURB-65, PSI, SMART-COP, qSOFA.
   - `cap_clinical_pathway.yaml`: Lộ trình điều trị nội trú theo từng ngày (Day 1 -> Day 5) kèm tiêu chí xuống thang kháng sinh tiêm sang uống (IV-to-PO Step-down).
   - `symptom_disease_matching.yaml` & `condition_lab_edges.yaml`: Ma trận triệu chứng ↔ bệnh lý ↔ xét nghiệm theo dõi.

3. **`knowledge/pharmacist/` (Lưới An toàn Dược Lâm sàng):**
   - `drug_interactions.yaml`: Ma trận tương tác thuốc - thuốc (DDI) chuẩn Dược thư quốc gia với mức độ cảnh báo (`CRITICAL`, `MAJOR`, `MODERATE`) và hướng xử trí.
   - `renal_adjustments.yaml`: Bảng hiệu chỉnh liều lượng theo chức năng thận eGFR (< 50, < 30, < 15 mL/phút).
   - `allergy_taxonomy.yaml`: Cây phân loại dị ứng chéo (Penicillin <-> Cephalosporin).
   - `thuoc_nguy_co_cao.csv` & `thuoc_de_nham.csv`: Danh mục thuốc High-Alert & LASA.

4. **`knowledge/nurse/` (Tri thức Chăm sóc Điều dưỡng):**
   - `care_plans/`: Phác đồ chuẩn hóa NANDA-I, NIC, NOC và Phiếu chăm sóc Thông tư 31/2021/TT-BYT.
   - `order_verification/`: Bảng kiểm 5 Đúng trước khi tiêm/truyền.
   - `cp03_database/`: 12 quy trình kỹ thuật điều dưỡng lâm sàng chuẩn (SOP CP03).

---

### TẦNG B: BỘ DỮ LIỆU NGHIÊN CỨU & BENCHMARK NGOẠI SINH (`external_datasets/`)
> **Mục đích:** Là dữ liệu học thuật mở, phục vụ nghiên cứu, đánh giá độ chính xác (accuracy/recall) và kiểm định mô hình offline. **Tuyệt đối không được dùng trực tiếp làm luật an toàn lâm sàng bệnh viện mà chưa qua thẩm định.**

1. **`symptoms_and_diagnoses/`:**
   - `ddxplus_conditions.json` & `ddxplus_evidences.json`: Dữ liệu nghiên cứu NeurIPS 2022 của Mila AI Institute (sử dụng mã hóa trừu tượng `E_55`, `E_220`).
   - `health_knowledge_graph_emr.csv`: Ma trận thống kê triệu chứng - bệnh học từ 270.000 hồ sơ bệnh án MIT ClinicalML.
2. **`patient_cases/`:**
   - `release_test_patients`: 134,529 hồ sơ ca bệnh thực nghiệm giả lập dùng để benchmark hiệu năng chẩn đoán phân biệt của AI.
3. **`icd10_codes/` & `laboratory_loinc/`:**
   - Từ điển thô mở rộng để tra cứu tham khảo khi gặp ca bệnh hiếm.

---

## 3. NGUYÊN TẮC BẤT BIẾN KHI NẠP DỮ LIỆU (DATA LOADING INVARIANTS)

1. **Knowledge Graph Builder (`core/infrastructure/kg/builder.py`):**
   - CHỈ ĐƯỢC nạp dữ liệu từ **TẦNG A** (`shared_standards/`, `doctor/`, `pharmacist/`, `nurse/`).
   - KHÔNG ĐƯỢC nạp trực tiếp dữ liệu thô chưa qua lọc từ `external_datasets/` vào đồ thị tri thức vận hành.
2. **Zero PHI/PII:**
   - Không bao giờ lưu trữ dữ liệu ca bệnh có danh tính thật vào bất kỳ thư mục nào trong `knowledge/`.
   - Dữ liệu bệnh nhân chỉ được tồn tại trong cơ sở dữ liệu vận hành EMR (`core/infrastructure/repositories/`) và phải đi qua `pii_redactor.py` trước khi đến AI.

