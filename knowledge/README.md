# CAREPULSE KNOWLEDGE ARCHITECTURE & DATA BOUNDARIES

> **Tài liệu:** Quy chuẩn phân tầng Tri thức Y khoa & Ranh giới 4 Trụ cột  
> **Phiên bản:** 3.0-CANONICAL  
> **Tuân thủ:** AGENTS.md, Hợp đồng Kiến trúc 11 & Luật Khám bệnh, chữa bệnh 2023  

---

## 1. BỐN TRỤ CỘT DỮ LIỆU TÁCH BẠCH TRONG CAREPULSE

Hệ thống CarePulse định vị là một **System of Intelligence (AI Co-Pilot Overlay)** vận hành trên HIS gốc của bệnh viện, phân định rạch ròi 4 trụ cột dữ liệu độc lập về bản chất, vòng đời và ranh giới an toàn:

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                               CAREPULSE FOUR-PILLAR ARCHITECTURE                                       │
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘

 [TRỤ CỘT 1: DATA]            [TRỤ CỘT 2: KG]              [TRỤ CỘT 3: AI CORE]       [TRỤ CỘT 4: DATASETS/EVALS]
 (HIS Operational Sandbox)    (Curated Gold Standards)     (Clinical Reasoning Engine) (Offline Benchmarks & QA)
 ─────────────────────────    ────────────────────────     ─────────────────────────── ──────────────────────────
 • Vị trí: data/              • Vị trí: knowledge/         • Vị trí: core/             • Vị trí: datasets/ & evals/
 • Gắn liền: patient_id       • 100% Curated chuẩn y tế    • Phanh Deterministic Safety• Dữ liệu nghiên cứu mở
 • DB động: vitals, labs      • Dung lượng < 2 MB          • 3-Tier RAG Engine         • Benchmarks ngoại tuyến
 • Phục vụ: EMR, Thin State   • 0 tệp cào thô / 0 MD5 trùng• Zero-PHI Airlock Gateway • Golden QA đánh giá định kỳ
 • Quyền: Human Gates ký      • Nạp In-Memory KG & Rules   • Post-LLM Verifier         • Tuyệt đối KHÔNG làm luật
```

---

## 2. CHI TIẾT CẤU TRÚC THƯ MỤC `knowledge/` (TRỤ CỘT 2: KG)

Thư mục `knowledge/` là **nguồn tri thức vàng duy nhất** để xây dựng **In-Memory Clinical Knowledge Graph** (`core/infrastructure/kg/builder.py`) và **Deterministic Safety Grid** (`core/clinical_domains/pharmacy/safety_grid.py`). Toàn bộ tệp đều được kiểm duyệt lâm sàng, không chứa dữ liệu cào tự động và 100% tuân thủ danh pháp tiếng Anh `snake_case`.

### 2.1. `knowledge/shared_standards/` (Danh mục Chuẩn hoá Dùng chung)
- `disease_contraindications.yaml`: 11 nhóm bệnh lý trọng điểm (suy tim, COPD, suy thận eGFR, loét dạ dày xuất huyết, xơ gan, tăng huyết áp, đái tháo đường, gout, mạch vành, nhiễm trùng huyết, tiền sản giật) đối chiếu chống chỉ định thuốc tiền định.
- `lactation_safety.yaml`: 410 chuyên khảo an toàn cho con bú chuẩn hoá theo phân loại nguy cơ lâm sàng.
- `loinc_reference_catalogue.yaml`: 146 xét nghiệm LOINC chuẩn kèm 2 tầng ngưỡng (`sanity_bounds` chống gõ máy sai + `clinical_bounds` ngưỡng hoảng loạn/nguy kịch).
- `icd10_catalogue.yaml`: Danh mục mã bệnh ICD-10 chuẩn hoá Bộ Y tế.
- `lab_reference_ranges.yaml`: Khoảng tham chiếu sinh hoá, huyết học chuẩn quốc tế.
- `symptom_evidence_bridge.yaml`: Cầu nối từ triệu chứng tiếng Việt sang mã thực thể bằng chứng y khoa.
- `clinical_recommendations.yaml`: Khuyến cáo phác đồ điều trị chuẩn hoá có trích dẫn guideline.
- `sources.yaml`: Danh bạ nguồn tài liệu tham chiếu hợp pháp (BYT, Dược thư, ISMP, FDA).

### 2.2. `knowledge/doctor/` (Tri thức Bác sĩ Điều trị)
- `disease_cards/`: 13 Gold Disease Cards chuyên sâu cho các bệnh lý nội trú phổ biến (A41.9 Sepsis, I50.9 Suy tim, J18.9 Viêm phổi CAP, J44.1 COPD đợt cấp, E10.1 Đái tháo đường toan ceton, N17.9 Suy thận cấp, O14.9 Tiền sản giật...).
- `cap_clinical_pathway.yaml`: Lộ trình điều trị nội trú theo ngày (Day 1 -> Day 5) kèm tiêu chí xuống thang kháng sinh tiêm sang uống (IV-to-PO Step-down).
- `guidelines/cap_guideline_byt.yaml`: Phác đồ Viêm phổi CAP theo QĐ 4815/QĐ-BYT.
- `criteria/curb65_psi_criteria.yaml`: Thang điểm phân tầng nguy cơ lâm sàng: CURB-65, PSI, SMART-COP, qSOFA.
- `clinical_conditions.json`: 49 thực thể bệnh lý chuẩn hoá kèm mã ICD-10, mức độ nghiêm trọng, red flags và xét nghiệm tiên quyết.
- `clinical_evidences.json`: Hệ thống thực thể triệu chứng, dấu hiệu và tiền sử y khoa chuẩn hoá tiếng Việt.
- `symptom_disease_matching.yaml` & `condition_lab_edges.yaml`: Đồ thị quan hệ triệu chứng ↔ bệnh lý ↔ cận lâm sàng theo dõi.

### 2.3. `knowledge/pharmacist/` (Lưới An toàn Dược Lâm sàng)
- `drug_interactions.yaml`: Ma trận tương tác thuốc - thuốc (DDI) chuẩn Dược thư quốc gia & QĐ 5948/QĐ-BYT với các mức độ cảnh báo (`CRITICAL`, `MAJOR`, `MODERATE`) và biện pháp xử trí.
- `renal_adjustments.yaml`: Bảng hiệu chỉnh liều lượng theo chức năng thận eGFR (< 50, < 30, < 15 mL/phút).
- `allergy_taxonomy.yaml`: Cây phân loại dị ứng chéo kháng sinh (Penicillin <-> Cephalosporin).
- `iv_compatibility.yaml`: Quy tắc tương kỵ đường truyền Y-site tĩnh mạch.
- `high_alert_medications.csv`: Danh mục thuốc nguy cơ cao (High-Alert ISMP 2024) yêu cầu điều dưỡng đối kiểm độc lập 2 người trước khi dùng.
- `lasa_medications.csv`: Danh mục thuốc nhìn giống / đọc giống (LASA - Look-Alike Sound-Alike) cần cảnh báo xác minh.
- `order_audit_criteria.csv`: 11 tiêu chí kiểm tra y lệnh theo Thông tư 23/2011/TT-BYT và ISMP.
- `antimicrobial_stewardship.yaml`: Quy chế quản lý sử dụng kháng sinh ưu tiên theo QĐ 5631/QĐ-BYT.

### 2.4. `knowledge/nurse/` (Tri thức Chăm sóc Điều dưỡng)
- `care_plans/`: Phác đồ chuẩn hoá NANDA-I, NIC, NOC và lược đồ Phiếu chăm sóc Thông tư 31/2021/TT-BYT (`phieu_cham_soc.schema.json`).
- `procedures/`: Danh mục văn bản và quy trình kỹ thuật điều dưỡng (`sop_documents.csv`, `sop_sections.csv`).
- `protocols/`: Đồ thị liên kết can thiệp điều dưỡng (`nanda_nic_edges.json`).
- `order_verification/`: Bảng an toàn thiết bị xâm lấn (`invasive_device_safety.yaml`).
- `cp03_database/`: Cơ sở dữ liệu 12 quy trình kỹ thuật điều dưỡng lâm sàng chuẩn (SOP CP03) được kiểm soát toàn vẹn qua `MANIFEST.json`.

### 2.5. `knowledge/specialty_packs/` & `hospital_tenants/`
- `specialty_packs/`: 7 Trung tâm Chuyên khoa (Nội khoa, Ngoại khoa, Lão khoa, Tim mạch, Hồi sức cấp cứu ICU, Nhi khoa, Sản phụ khoa).
- `hospital_tenants/`: Cấu hình danh mục thuốc nội viện (`formulary_mapping.yaml`) và bản đồ vi sinh kháng sinh đồ địa phương (`wisca_antibiogram.yaml`).

---

## 3. NGUYÊN TẮC BẤT BIẾN KHI QUẢN TRỊ TRI THỨC

1. **Không chứa kịch bản cào dữ liệu tự động:** Tuyệt đối không đưa các script cào dữ liệu bên ngoài vào repository để tự động bóc tách làm luật an toàn y tế. Mọi tri thức lâm sàng phải được chuyên gia tuyển chọn (curated).
2. **Không chứa dữ liệu Benchmark / Eval trong `knowledge/`:** Toàn bộ bộ dữ liệu học thuật mở (> 10MB) nằm tại `datasets/benchmarks/`. Toàn bộ bộ câu hỏi kiểm thử / dữ liệu giả lập nằm tại `evals/datasets/`.
3. **Tính duy nhất MD5 (Architecture Contract 1):** Mỗi tệp trong `knowledge/` phải có nội dung duy nhất, nghiêm cấm tồn tại tệp trùng lặp mã băm MD5.
4. **Không chứa PHI/PII:** Tuyệt đối không lưu trữ dữ liệu ca bệnh có thông tin định danh người bệnh thật trong `knowledge/`.
