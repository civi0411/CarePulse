# Phân Hệ Điều Dưỡng Lâm Sàng (`core/clinical_domains/nursing`)

> **Tài liệu Kiến trúc & Luồng Dữ liệu cho AI Agents và Đội ngũ Phát triển CarePulse**  
> Bản mô tả chi tiết kiến trúc phân hệ Điều dưỡng (Nursing Role), kho tri thức chuẩn hóa (Knowledge Base), nguồn dữ liệu đầu vào (Clinical Inputs) và luồng dữ liệu của `NursingPlannerAgent` trong hệ sinh thái CarePulse.

---

## 1. TỔNG QUAN VÀ TRIẾT LÝ THIẾT KẾ

Trong mô hình bệnh phòng nội trú (thực tế tại Bệnh viện Đa khoa Quốc tế Vinmec Central Park), Điều dưỡng viên là mắt xích trực tiếp bên giường bệnh, chịu trách nhiệm:
1. **Thẩm định y lệnh dùng thuốc 5 Đúng & phát hiện thuốc nguy cơ cao** trước khi thực hiện thuốc cho người bệnh.
2. **Lập Kế hoạch Chăm sóc chuẩn hóa theo hệ phân loại quốc tế NANDA-I – NIC – NOC** (kế thừa từ cơ sở dữ liệu dự án CP03).
3. **Phân rã y lệnh thành Lịch trình Thực hiện theo Giờ (24-Hour Hourly Timeline)**, phân định rạch ròi giữa quyền tự chủ điều dưỡng (`AUTONOMOUS`) và can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED`).
4. **Soạn thảo Phiếu Chăm sóc Điều dưỡng (Mẫu số 09/BV-01)** theo Thông tư 32/2023/TT-BYT (thay thế Thông tư 31/2021/TT-BYT).
5. **Tra cứu Quy trình Thao tác Chuẩn (SOP)** về kiểm soát nhiễm khuẩn, tiêm truyền và chăm sóc thiết bị xâm lấn.

```mermaid
flowchart TD
    subgraph DOCTOR ["1. Đầu vào từ Bác sĩ (Upstream)"]
        D1["Chẩn đoán xác nhận (ICD-10, CURB-65)"]
        D2["Y lệnh thuốc & Can thiệp (Proposed Orders)"]
    end

    subgraph PATIENT ["2. Dữ liệu Bệnh nhân & EMR"]
        P1["Sinh hiệu (Vitals) & Triệu chứng"]
        P2["Tiền sử dị ứng & Thuốc đang dùng"]
        P3["Thang đo Braden, Morse & Thiết bị xâm lấn"]
    end

    subgraph NURSING_CORE ["3. Phân Hệ Điều Dưỡng (core/clinical_domains/nursing/)"]
        direction TB
        N1["NurseOrderChecker\n(11 tiêu chí TT 23/2011 & ISMP High-Alert)"]
        N2["CarePlanKnowledgeBase\n(Cây quy trình NANDA -> NIC -> NOC)"]
        N3["NursingPlannerAgent\n(Lịch trình theo giờ 24h & Thẩm định an toàn)"]
        N4["CareNoteDrafterAgent\n(CP03 Hybrid RAG -> Mẫu 09/BV-01)"]
        N5["NurseAssistantAgent\n(Tra cứu SOP Kiểm soát nhiễm khuẩn)"]
    end

    subgraph HUMAN_GATES ["4. Cổng Kiểm Soát Con Người (Human Gates)"]
        G4{"GATE_4: treatment_approval\n(Đồng thuận Bác sĩ - Điều dưỡng)"}
        G6{"GATE_6: morning_round\n(Điều dưỡng xác nhận lịch chăm sóc)"}
    end

    DOCTOR --> N1
    DOCTOR --> N2
    PATIENT --> N1
    PATIENT --> N2
    N1 --> N3
    N2 --> N3
    N3 --> G4
    G4 -->|Ký duyệt| G6
    G6 --> N4
    N4 --> EMR["Hồ sơ Bệnh án EMR (Phiếu chăm sóc 09/BV-01)"]
```

---

## 2. TAM GIÁC AGENT ĐIỀU DƯỠNG (3 CLINICAL AGENTS)

Hệ thống phân định rõ ranh giới trách nhiệm của 3 Clinical Agent độc lập thuộc vai trò Điều dưỡng:

| Agent | Định danh (`agent_id`) | Trách nhiệm chính | Vị trí trong Quy trình | File triển khai |
|---|---|---|---|---|
| **Nursing Planner Agent** | `therapeutic.nursing_planner` | Đối soát y lệnh 11 tiêu chí, nhận diện ISMP High-Alert, nạp cây NANDA-NIC-NOC và sinh lịch trình 24h phân định `AUTONOMOUS`/`ORDER_REQUIRED`. | Giai đoạn 3 (Kê đơn) $\rightarrow$ `GATE_4` & `GATE_6` | `core/agents/clinical/nursing_planner.py` |
| **Care Note Drafter Agent** | `nurse.care_note_drafter` | Soạn nháp Phiếu chăm sóc Mẫu 09/BV-01 qua CP03 Hybrid RAG (RapidFuzz $\rightarrow$ BM25 + FAISS `bge-m3` $\rightarrow$ RRF $k=40$ $\rightarrow$ Lost-in-the-Middle $1\rightarrow 3\rightarrow 5\rightarrow 4\rightarrow 2$). | Giai đoạn 4 (Theo dõi buồng bệnh & Nhận ca) | `core/agents/clinical/care_note_drafter.py` |
| **Nurse Assistant Agent** | `nurse.procedure_assistant` | Trợ lý hội thoại tra cứu quy trình kỹ thuật điều dưỡng (SOPs), hướng dẫn kiểm soát nhiễm khuẩn, mang/tháo PPE, xử lý catheter. | Bất kỳ lúc nào qua Chatbox (`/api/v1/nurse/chat`) | `core/agents/clinical/nurse_assistant.py` |

---

## 3. KHO TRI THỨC ĐIỀU DƯỠNG (KNOWLEDGE BASE INSPECTION)

Toàn bộ tri thức phục vụ Điều dưỡng nằm tại 2 vùng lưu trữ chuẩn hóa: `knowledge/nurse/` và `knowledge/shared_standards/`.

### 3.1. Phân mục chi tiết trong `knowledge/nurse/`

```
knowledge/nurse/
├── cp03_database/                     # Cơ sở dữ liệu đồng bộ nguyên trạng từ CP03 (Read-only)
│   ├── m1_tra_cuu_quy_trinh/          # Module 1: Tra cứu quy trình kỹ thuật & KSNK
│   │   ├── 01_nguon/                  # Tài liệu văn bản gốc
│   │   ├── 02_cau_truc/               # van_ban.csv, doan.csv (đoạn quy trình có mã ID)
│   │   └── 05_ca_kiem_thu/            # cau_hoi_chuan.csv (20 câu hỏi benchmark)
│   ├── m2_ke_hoach_cham_soc/          # Module 2: Cây phân cấp NANDA - NIC - NOC
│   │   ├── 02_cau_truc/nanda_nic_noc/
│   │   │   ├── muc_luc.csv            # 21 quy trình kỹ thuật điều dưỡng bệnh phòng
│   │   │   ├── qt01_copd/             # Đợt cấp COPD: 8 chẩn đoán NANDA, mục tiêu, can thiệp, lượng giá
│   │   │   ├── qt03_suy_tim/          # Suy tim sau NMCT: 11 chẩn đoán NANDA
│   │   │   └── qt04_can_thiep_mach_vanh/ # Sau PCI: 10 chẩn đoán NANDA
│   │   ├── 02_cau_truc/sotay_nic/     # Sổ tay NIC: 550 can thiệp tiếng Việt (muc_luc.csv, can_thiep.csv, hanh_dong.csv)
│   │   ├── 03_embedding/              # Chunks JSONL (chunks_qt01, chunks_qt03, chunks_qt04, chunks_sotay_nic)
│   │   ├── 04_dau_ra/                 # Schema phiếu chăm sóc (phieu_cham_soc.schema.json, ca mẫu)
│   │   └── 05_ca_kiem_thu/            # ca_kiem_thu.csv
│   ├── m3_kiem_tra_y_lenh/            # Module 3: Thẩm định an toàn dùng thuốc đầu giường
│   │   ├── 02_cau_truc/               # tieu_chi.csv (11 tiêu chí), thuoc_nguy_co_cao.csv, thuoc_de_nham.csv
│   │   └── 05_ca_kiem_thu/            # 18 ca y lệnh giả lập có đáp án chuẩn
│   ├── _chung/                        # Bảng ánh xạ danh mục, nguồn tài liệu và thuật ngữ
│   ├── anh_xa_nguon_carepulse.csv     # Cầu nối liên kết mã CP03 sang source_id CarePulse
│   └── CAREPULSE_INTEGRATION.md       # Tài liệu đặc tả tích hợp CP03 vào CarePulse
├── order_verification/                # Bộ quy tắc kiểm tra y lệnh & an toàn thiết bị xâm lấn
│   ├── invasive_device_safety.yaml    # Từ điển & tiêu chí đối soát đường truyền/ống thông (catheter, sonde)
│   ├── tieu_chi.csv                   # Con trỏ dẫn sang bảng 11 tiêu chí chuẩn
│   ├── thuoc_nguy_co_cao.csv          # Con trỏ dẫn sang danh mục ISMP High-Alert
│   └── thuoc_de_nham.csv              # Con trỏ dẫn sang danh mục ISMP LASA
├── protocols/                         # Quy tắc luật suy luận & phân định thẩm quyền
│   ├── authority_rules.yaml           # Regex patterns phân định AUTONOMOUS vs ORDER_REQUIRED (Bất biến 6)
│   ├── nanda_rules.yaml               # Trích xuất triệu chứng lâm sàng -> Khớp mã chẩn đoán NANDA-I
│   ├── nanda_nic_edges.json           # Đồ thị quan hệ giữa chẩn đoán NANDA và nhóm can thiệp NIC
│   └── routing_keywords.yaml          # KHÔNG CÒN DÙNG: chatbox định tuyến bằng mô hình (config/nurse_routing.yaml)
├── care_plans/                        # Phiếu chăm sóc & cấu trúc cây NANDA (bản phát triển)
│   ├── mau_phieu_cham_soc_gia.json    # Mẫu dữ liệu JSON giả lập Phiếu chăm sóc 09/BV-01
│   ├── phieu_cham_soc.schema.json     # JSON Schema chuẩn cho Phiếu chăm sóc
│   └── README.md                      # Hướng dẫn chi tiết cấu trúc dữ liệu bảng 6 cấp
└── procedures/                        # Thư viện quy trình kỹ thuật chung (van_ban.csv, doan.csv)
```

### 3.2. Tiêu chuẩn dùng chung trong `knowledge/shared_standards/`
- **`sources.yaml` (Clinical Evidence Sources Registry - Bất biến số 3):**
  - `src-by-tt23-2011`: Thông tư 23/2011/TT-BYT hướng dẫn sử dụng thuốc trong các cơ sở y tế có giường bệnh (11 tiêu chí kiểm tra y lệnh, 5 Đúng).
  - `src-by-tt32-2023`: Thông tư 32/2023/TT-BYT quy định chi tiết Luật Khám bệnh, chữa bệnh (Mẫu phiếu chăm sóc MS: 09/BV-01, phân định quyền hạn).
  - `src-nanda-i-2023`: NANDA International Nursing Diagnoses: Definitions & Classification 2021-2023.
  - `sach_nanda_nic_noc`: Sách Áp dụng Chẩn đoán Điều dưỡng NANDA-I, Can thiệp NIC và Kết quả NOC trong Thực hành Lâm sàng.
  - `src-nurse-cp03`: Cơ sở dữ liệu Quy trình Kỹ thuật Điều dưỡng & Chăm sóc NANDA-NIC-NOC CarePulse CP03 (QT01-QT04).
  - `src-ismp-highalert-2024` / `ismp_high_alert`: Danh mục thuốc nguy cơ cao ISMP High-Alert trong điều trị nội trú.
  - `src-ismp-confused-names`: Danh mục cặp tên thuốc dễ nhầm lẫn mặt nhìn/âm đọc (LASA).
  - `src-ismp-error-prone-2024`: Ký hiệu, chữ viết tắt dễ gây hiểu lầm trong y lệnh (U, IU, µg, cc).
- **Ontology & Danh mục Tra cứu:**
  - `drug_catalogue.yaml`: Tên thuốc, hoạt chất, đường dùng, hàm lượng, mã ATC.
  - `icd10_catalogue.yaml`: Danh mục mã bệnh ICD-10 (J18.9, J44.1, I50, I21...).
  - `loinc_reference_catalogue.yaml`: Mã xét nghiệm LOINC (Creatinine, CRP, Urea, SpO2...).
  - `medical_acronyms.yaml`: Các từ viết tắt y khoa (IV, PO, BID, TID, PRN...).

---

## 4. CÁC NGUỒN ĐẦU VÀO CHO NURSING PLANNER (INPUT INSPECTION)

`NursingPlannerAgent` tiếp nhận dữ liệu thông qua đối tượng hợp đồng `ClinicalContext` (hoặc `EncounterBlackboard`):

```mermaid
classDiagram
    class ClinicalContext {
        +str patient_id
        +str encounter_id
        +str patient_name
        +int age
        +str gender
        +str chief_complaint
        +list[str] symptoms
        +dict vitals
        +list[str] active_medications
        +list[str] allergies
        +dict lab_results
        +str confirmed_diagnosis
        +str diagnosis_title
        +int treatment_day
        +list[dict] proposed_orders
        +dict previous_labs
        +dict metadata
    }

    class DoctorInputs {
        +confirmed_diagnosis (ICD-10)
        +diagnosis_title
        +curb65_score
        +proposed_orders (Drug, Dose, Route, Rate)
    }

    class EMRInputs {
        +vitals (temp, hr, sbp, dbp, rr, spo2)
        +lab_results (crp, wbc, egfr, inr, bun)
        +active_medications
        +allergies
        +nursing_notes
        +braden_scale
        +morse_scale
    }

    DoctorInputs --> ClinicalContext: Sinh ra từ DiagnosticAgent & OrderBuilderAgent
    EMRInputs --> ClinicalContext: Nạp từ Hồ sơ bệnh án EMR
```

### 4.1. Đầu vào từ Bác sĩ (Doctor's Upstream Outputs)
1. **Từ `DiagnosticAgent` (Giai đoạn 1 & 2 $\rightarrow$ `GATE_3`):**
   - `confirmed_diagnosis`: Mã bệnh ICD-10 đã được Bác sĩ chốt tại `GATE_3` (ví dụ: `"J18.9"` Viêm phổi, `"J44.1"` Đợt cấp COPD, `"I50"` Suy tim).
   - `diagnosis_title`: Tên chẩn đoán lâm sàng bằng tiếng Việt.
   - `symptoms` & `chief_complaint`: Triệu chứng cơ năng và lý do nhập viện (dùng để khớp luật NANDA).
2. **Từ `OrderBuilderAgent` (Giai đoạn 3 $\rightarrow$ Chuẩn bị cho `GATE_4`):**
   - `proposed_orders` (hoặc `recommended_orders`): Danh sách y lệnh thuốc và thủ thuật do Bác sĩ chỉ định, mỗi dòng gồm:
     - `thuoc` / `drug_name`: Tên biệt dược hoặc hoạt chất (vd: `"Ceftriaxone 2g IV"`, `"Warfarin 2mg"`, `"Natri Clorid 0.9% 500ml"`).
     - `lieu` / `dosage`: Liều lượng kèm đơn vị (vd: `"2g"`, `"500ml"`, `"2mg"`).
     - `duong_dung` / `route`: Đường dùng thuốc (vd: `"IV"`, `"PO"`, `"SC"`, `"tiêm tĩnh mạch"`).
     - `tan_suat` / `frequency`: Tần suất dùng (vd: `"1 lần/ngày"`, `"uống 18:00"`).
     - `toc_do_truyen` / `rate`: Tốc độ truyền dịch (bắt buộc với IV, vd: `"40 giọt/phút"` hoặc `"100 ml/h"`).
     - `dung_moi_pha` / `diluent`: Dung môi pha (bắt buộc với thuốc đậm đặc như KCl).
     - `ly_do` / `reason`: Mục đích điều trị của thuốc.

### 4.2. Đầu vào từ Hồ sơ Bệnh án EMR & Khoa phòng (EMR Inputs)
- **Sinh hiệu (Vitals):** `temp` (thân nhiệt), `hr` (nhịp tim), `sbp`/`dbp` (huyết áp), `rr` (nhịp thở), `spo2` (độ bão hòa oxy).
- **Tiền sử dị ứng (`allergies`):** Dị ứng Penicillin, Aspirin, NSAID, thuốc cản quang... (kích hoạt lịch theo dõi phản vệ sau tiêm truyền).
- **Thuốc đang dùng tại nhà (`active_medications`):** Thuốc chống đông (Warfarin, Heparin, NOAC), thuốc tim mạch, Insulin.
- **Kết quả Xét nghiệm (`lab_results`):** Chức năng thận (`egfr`, `creatinine`), đông máu (`inr`), viêm (`crp`, `wbc`).
- **Thang điểm lượng giá điều dưỡng:**
  - Điểm nguy cơ loét ép Braden (nếu $\le 18$ điểm $\rightarrow$ kích hoạt can thiệp chống loét NANDA 00047).
  - Điểm nguy cơ té ngã Morse (nếu cao $\rightarrow$ can thiệp phòng ngừa té ngã).
  - Tình trạng đường truyền & thiết bị xâm lấn (`invasive_device_safety.yaml`: kim luồn, sonde dạ dày, ống dẫn lưu).

---

## 5. KIẾN TRÚC VẬN HÀNH & LUỒNG DỮ LIỆU CỦA NURSING PLANNER

### 5.1. Sơ đồ Luồng Dữ liệu Chi tiết (Detailed Data Flow Diagram)

```mermaid
sequenceDiagram
    autonumber
    actor Dr as Bác sĩ Điều trị
    actor Nr as Điều dưỡng Trưởng ca
    participant Orch as ClinicalOrchestrator
    participant OBA as OrderBuilderAgent
    participant NPA as NursingPlannerAgent
    participant NOC as NurseOrderChecker
    participant CPKB as CarePlanKnowledgeBase
    participant KB as Knowledge Base (CP03 & Protocols)
    participant Gate as Human Gate FSM (GATE_4 & GATE_6)

    Note over Dr, Orch: Giai đoạn 3: Soạn y lệnh & Lập kế hoạch chăm sóc
    Dr->>Orch: step_stage("treatment", context)
    Orch->>OBA: run(context)
    OBA-->>Orch: recommended_orders (Ceftriaxone, Warfarin, NaCl 0.9%)
    
    rect rgb(240, 248, 255)
    Note over Orch, NPA: Kích hoạt NursingPlannerAgent
    Orch->>NPA: execute(context [proposed_orders])
    
    Note over NPA, NOC: Bước 1: Thẩm định y lệnh 11 tiêu chí & ISMP
    loop Cho từng dòng y lệnh
        NPA->>NOC: check_order(order)
        NOC->>KB: Đối chiếu thuoc_nguy_co_cao.csv, thuoc_de_nham.csv, tieu_chi.csv
        NOC-->>NPA: Warnings (tc008: High-Alert Double Check, tc010: LASA, tc006: Thiếu tốc độ)
    end

    Note over NPA, CPKB: Bước 2: Nạp cây quy trình NANDA-NIC-NOC
    NPA->>CPKB: load_procedure(qt_id: qt01/qt03/qt04 theo confirmed_diagnosis)
    CPKB->>KB: Đọc 6 CSV: chan_doan, muc_tieu, nhom_can_thiep, hanh_dong, luong_gia, chu_thich
    CPKB-->>NPA: Cây quy trình cấu trúc đầy đủ

    Note over NPA, KB: Bước 3: Phân định thẩm quyền & Sinh Lịch 24h
    NPA->>KB: Đối chiếu authority_rules.yaml (AUTONOMOUS vs ORDER_REQUIRED)
    NPA->>NPA: Sinh hourly_timeline (08:00 đo sinh hiệu, 08:15 tiêm IV, 18:00 phát thuốc Warfarin Double-check)
    NPA-->>Orch: AgentResult (verified_orders, hourly_timeline, nanda_diagnosis, requires_gate: GATE_4)
    end

    Orch-->>Dr: Trả về kết quả Giai đoạn 3 (Bác sĩ kiểm tra)
    Orch-->>Nr: Hiển thị trên Ward Drawer & Hộp thoại duyệt

    rect rgb(255, 250, 240)
    Note over Dr, Gate: Bước 4: Đồng thuận 2 bên tại GATE_4
    Dr->>Gate: approve_gate(GATE_4, role="attending_physician")
    Nr->>Gate: approve_gate(GATE_4, role="charge_nurse")
    Gate-->>Orch: GATE_4 status = APPROVED (Y lệnh chính thức)
    end

    rect rgb(245, 255, 245)
    Note over Nr, Gate: Bước 5: Đi buồng sáng & Xác nhận lịch chăm sóc tại GATE_6
    Nr->>Gate: approve_gate(GATE_6, role="charge_nurse", accepted_tasks)
    Gate-->>Orch: GATE_6 status = APPROVED
    end
```

### 5.2. Ba Bước Xử lý Lõi của `NursingPlannerAgent`

1. **Bước 1: Thẩm định an toàn dùng thuốc 11 tiêu chí (`NurseOrderChecker`):**
   - Đọc bảng `tieu_chi.csv`, `thuoc_nguy_co_cao.csv`, `thuoc_de_nham.csv`.
   - Kiểm tra các trường bắt buộc của y lệnh: thiếu liều (`tc001`), thiếu đơn vị (`tc002`), thiếu đường dùng (`tc003`), thiếu tốc độ truyền dịch tĩnh mạch (`tc006`).
   - Nhận diện thuốc thuộc danh mục nguy cơ cao (ISMP High-Alert): Warfarin, Heparin, Insulin, Kali Clorid ưu trương... $\rightarrow$ Bắt buộc kích hoạt cờ `requires_double_check: True` (kiểm tra độc lập bởi 2 điều dưỡng).
   - Nhận diện thuốc có tên nhìn giống/đọc giống (LASA): Ceftriaxone ↔ Cefazolin $\rightarrow$ Cảnh báo đối chiếu bao bì thuốc.
2. **Bước 2: Nạp cây quy trình chăm sóc NANDA-NIC-NOC (`CarePlanKnowledgeBase`):**
   - Phân tích mã bệnh `confirmed_diagnosis` từ Bác sĩ:
     - `J18` / `J44` $\rightarrow$ `qt01`: Đợt cấp COPD / Viêm phổi (8 chẩn đoán NANDA).
     - `I50` / `I21` $\rightarrow$ `qt03`: Suy tim sau nhồi máu cơ tim (11 chẩn đoán NANDA).
     - `I25` / PCI $\rightarrow$ `qt04`: Sau can thiệp động mạch vành qua da (10 chẩn đoán NANDA).
   - Truy xuất cấu trúc 6 bảng liên kết chặt chẽ qua khóa ngoại:
     $$\text{Chẩn đoán (NANDA)} \longrightarrow \text{Mục tiêu} \longrightarrow \begin{cases} \text{Lượng giá (NOC)} \\ \text{Nhóm can thiệp (NIC)} \longrightarrow \text{Hành động + Lý do} \end{cases}$$
3. **Bước 3: Lập lịch trình thực hiện theo giờ 24h & Phân định Thẩm quyền:**
   - Đan xen các can thiệp độc lập (`autonomous`: đo sinh hiệu, tập ho khạc đờm, vỗ rung lồng ngực NIC 3390, theo dõi dấu hiệu xuất huyết NANDA 00206 do Warfarin).
   - Đan xen các can thiệp phụ thuộc y lệnh (`order_required`: tiêm truyền kháng sinh IV kiểm tra 5 Đúng, phát thuốc uống PO, truyền bù dịch).
   - Đính kèm xuất xứ minh chứng (`provenance`): chỉ rõ nguồn quy trình (`sach_nanda_nic_noc`, `QĐ 4815/QĐ-BYT`, `TT 23/2011/TT-BYT`) và số trang cụ thể.

---

## 6. TUÂN THỦ BẢY BẤT BIẾN CAREPULSE (INVARIANTS ADHERENCE)

Phân hệ Điều dưỡng tuân thủ nghiêm ngặt 7 Bất biến Kiến trúc:

1. **Bất biến 1 (Deterministic Safety Grid over LLM):**  
   Kiểm tra 11 tiêu chí dùng thuốc, thuốc nguy cơ cao và phân định thẩm quyền được thực hiện hoàn toàn bằng **code Python tiền định (Deterministic Code) và Regex**, không để LLM tự suy diễn liều hay giải thích giảm nhẹ cảnh báo an toàn.
2. **Bất biến 2 (Zero Auto-Approve):**  
   Mọi y lệnh và kế hoạch điều dưỡng do AI đề xuất đều ở trạng thái nháp (`Draft`). Phải có sự phê duyệt đồng thuận tại **`GATE_4`** (Bác sĩ chỉ định + Điều dưỡng tiếp nhận) và **`GATE_6`** (Điều dưỡng chốt lịch chăm sóc sáng).
3. **Bất biến 3 (Strict Provenance Traceability):**  
   Mọi hành động điều dưỡng, can thiệp NIC và cảnh báo kiểm tra thuốc đều có mã nguồn trỏ về `knowledge/sources.yaml` (`sach_nanda_nic_noc`, `src-by-tt23-2011`, `ismp_high_alert`, `src-nurse-cp03`). Khuyến cáo thiếu nguồn gốc bị chặn hiển thị.
4. **Bất biến 4 (Zero PHI / PII Airlock Gateway):**  
   Khi điều dưỡng hội thoại với Chatbox hoặc soạn Phiếu chăm sóc 09/BV-01 qua LLM, bộ lọc `pii_redactor` khử toàn bộ họ tên, CCCD, SĐT, ngày sinh ở cả 2 lớp (Client React và Server Gateway) trước khi gửi tới API bên ngoài.
5. **Bất biến 5 (Append-Only Event Store):**  
   Mọi lượt tra cứu, phản hồi góp ý y lệnh, thao tác ký số duyệt Gate của điều dưỡng đều được ghi bất biến vào `SqliteEventStore` dưới dạng `DomainEvent`.
6. **Bất biến 6 (Phân định Ranh giới Quyền hạn Điều dưỡng - AUTONOMOUS vs ORDER_REQUIRED):**  
   Điều dưỡng tự chủ thực hiện chăm sóc cơ bản (vệ sinh, xoay trở, đo sinh hiệu, vỗ rung). Các can thiệp dùng thuốc, truyền dịch, chỉ định xét nghiệm, đổi chế độ ăn bắt buộc phải có y lệnh Bác sĩ. Đầu mục điều dưỡng tự viết nếu thuộc `ORDER_REQUIRED` sẽ tự động chuyển thành **"Đề nghị gửi Bác sĩ"**, không được tự ý đưa vào kế hoạch thi hành độc lập.
7. **Bất biến 7 (Safe Mode Fallback):**  
   Khi thiếu dữ liệu hoặc hệ thống RAG/FAISS degraded $\rightarrow$ Agent chuyển trạng thái sang `degraded` hoặc `warning`, trả về danh mục can thiệp mặc định an toàn và giao quyền xử lý hoàn toàn cho điều dưỡng viên.

---

## 7. DANH MỤC API ENDPOINTS PHÂN HỆ ĐIỀU DƯỠNG

| Method | Endpoint | Router | Chức năng chính |
|---|---|---|---|
| `POST` | `/api/v1/nurse/chat` | `nurse_router.py` | Chatbox trợ lý điều dưỡng tra cứu SOP & quy trình qua Server-Sent Events (SSE). |
| `GET` | `/api/v1/nurse/documents/{code}` | `nurse_router.py` | Lấy chi tiết quy trình kỹ thuật theo mã tài liệu kèm trích dẫn phiên bản. |
| `GET` | `/api/v1/nurse/library` | `nurse_router.py` | Truy xuất toàn bộ thư viện chẩn đoán NANDA, NIC, NOC trong bộ nhớ cache. |
| `GET` | `/api/v1/care-plans` | `care_plans_router.py` | Liệt kê danh mục 21 quy trình kỹ thuật điều dưỡng CP03. |
| `GET` | `/api/v1/care-plans/{qt_id}` | `care_plans_router.py` | Nạp toàn bộ cây cấu trúc 6 tầng NANDA-NIC-NOC của một quy trình (vd: `qt01`). |
| `GET` | `/api/v1/care-plans/hybrid-search` | `care_plans_router.py` | Tìm kiếm Hybrid RAG (RapidFuzz50 $\rightarrow$ BM25 + FAISS $\rightarrow$ RRF40 $\rightarrow$ Lost-in-the-Middle). |
| `POST` | `/api/v1/care-plans/draft-note` | `care_plans_router.py` | Soạn thảo nháp Phiếu chăm sóc Mẫu 09/BV-01 qua Airlock PII. |
| `GET` | `/api/v1/ward/patients/{cid}/orders` | `ward_router.py` | Đọc bảng y lệnh ca bệnh; điều dưỡng góp ý và xác nhận từng dòng. |
| `POST` | `/api/v1/gates/{gate_id}/approve` | `workflow_router.py` | Ký số phê duyệt Human Gate (`GATE_4` đồng thuận, `GATE_6` lịch chăm sóc sáng). |

---

## 8. HỆ THỐNG KIỂM THỬ TỰ ĐỘNG (TEST SUITE)

Phân hệ Điều dưỡng được bảo vệ bởi bộ kiểm thử tự động toàn diện:
- `tests/clinical/nursing/test_nursing_order_checker.py`: Kiểm thử 11 tiêu chí rà soát y lệnh, nhận diện Warfarin High-Alert, Ceftriaxone LASA, thiếu tốc độ truyền dịch và cảnh báo Kali Clorid đậm đặc.
- `tests/clinical/nursing/test_care_plan_kb.py`: Kiểm thử nạp 21 quy trình, cấu trúc cây QT01 (COPD - 8 chẩn đoán), QT03 (Suy tim - 11 chẩn đoán), QT04 (PCI - 10 chẩn đoán) và cơ chế lọc bỏ OCR chưa kiểm định.
- `tests/clinical/nursing/test_nurse_assistant.py`: Kiểm thử bộ lọc khử PHI 5 trường định danh, độ chính xác $\ge 90\%$ trên 20 câu hỏi chuẩn CP03 M1 và tính minh chứng tài liệu.
- `tests/agents/test_agent_system.py`: Kiểm thử `NursingPlannerAgent` phân định thẩm quyền `AUTONOMOUS` vs `ORDER_REQUIRED`, sinh lịch trình 24h và phối hợp qua Orchestrator.
- `tests/architecture/test_architecture_contracts.py`: Kiểm tra hợp đồng kiến trúc cấm import ngược và bắt buộc kế thừa `ClinicalAgent`.
