# CarePulse — Neuro-Symbolic Clinical AI Co-Pilot & Inpatient Workflow OS

<div align="center">

![HL7 FHIR R4](https://img.shields.io/badge/Interoperability-HL7%20FHIR%20R4-blue?style=for-the-badge&logo=healthicons)
![Knowledge Graph](https://img.shields.io/badge/Clinical%20Graph-469%20Nodes%20%7C%20502%20Edges-darkgreen?style=for-the-badge)
![Safety Grid](https://img.shields.io/badge/Deterministic%20Safety-100%25%20Code%20Pure-red?style=for-the-badge)
![Test Suite](https://img.shields.io/badge/Tests-43%2F43%20Passing-brightgreen?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python%203.13-009688?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/Frontend-React%2019%20%2B%20Tailwind-61DAFB?style=for-the-badge&logo=react)

**Hệ thống Trợ lý Lâm sàng Đa tác nhân (Multi-Agent Clinical AI Co-Pilot) & Hệ điều hành Bệnh phòng Nội trú**  
*Kết hợp Đồ thị Tri thức Y học Tất định (Knowledge Graph), Học máy Thống kê Bệnh án (MIT ClinicalML EMR), Xử lý Ngôn ngữ Tự nhiên Y khoa (Medical NegEx) và Cổng Kiểm soát Con người Bắt buộc (LangGraph Human Gates).*

[Kiến Trúc](#1-kiến-trúc-tổng-thể) • [7 Bất Biến An Toàn](#2-bảy-bất-biến-an-toàn-hard-invariants) • [Knowledge Graph & Hybrid RAG](#3-clinical-knowledge-graph--hybrid-rag-engine) • [Golden Patient](#4-kịch-bản-kiểm-thử-chuẩn-golden-patient) • [Cài Đặt & Chạy](#5-hướng-dẫn-cài-đặt--khởi-chạy) • [Kiểm Thử](#6-kiểm-thử--thẩm-định-chất-lượng)

</div>

---

## 1. Kiến Trúc Tổng Thể (Master Architecture)

CarePulse được thiết kế theo kiến trúc **Neuro-Symbolic Hybrid 6 Tầng**, giải quyết triệt để vấn đề "hộp đen" và ảo giác (hallucination) của AI trong y khoa bằng cách dùng Đồ thị Tri thức làm khung xương an toàn (Safety Skeleton) kiểm soát toàn bộ hoạt động của LLM.

```mermaid
flowchart TD
    subgraph TIER1["TẦNG 1: GIAO DIỆN LÂM SÀNG ĐA PHÂN VAI (MULTI-SURFACE UX)"]
        UI_Doc["Trạm Bác Sĩ (Doctor Workstation)<br/>Triage · DDx Panel · Smart Workup · Safe Rx"]
        UI_Pharm["Bàn Dược Sĩ (Pharmacist Console)<br/>Thẩm định DDI · eGFR · Cảnh báo Dị ứng chéo"]
        UI_Nurse["Trạm Điều Dưỡng (Nurse Station)<br/>Lịch tiêm truyền · Kế hoạch NANDA-NIC theo giờ"]
    end

    subgraph TIER2["TẦNG 2: 4 CỔNG AN TOÀN CON NGƯỜI (HUMAN GATES - core/contracts.py)"]
        G3["GATE_3: Bác Sĩ Ký Chấp Thuận Chẩn Đoán Chính & DDx"]
        G4["GATE_4: Bác Sĩ & Điều Dưỡng Ký Duyệt Đồng Thuận Y Lệnh Thuốc"]
        G6["GATE_6: Đi Buồng Sáng - Cập Nhật Task & Đánh Giá Xuống Thang Kháng Sinh"]
        G5["GATE_5: Bác Sĩ Ký Số Bệnh Án Xuất Viện Hoàn Tất"]
    end

    subgraph TIER3["TẦNG 3: BỘ LỌC HYBRID RAG 8 TẦNG (core/rag/hybrid_filter_pipeline.py)"]
        F0["F0: PII Redactor & Sanity Bounds"] --> F1["F1: Clinical NLP & NegEx"]
        F1 --> F2["F2: Demographic & Tier Gate"] --> F3["F3: Subgraph DDx Scorer & Emergency Pinning"]
        F3 --> F4["F4: Active Questions & LOINC Workup"] --> F5["F5: Guideline Provenance"]
        F5 --> F6["F6: Deterministic Safety Veto"] --> F7["F7: Output Guard & Gate Binding"]
    end

    subgraph TIER4["TẦNG 4: CLINICAL KNOWLEDGE GRAPH (469 NODES | 502 EDGES)"]
        KG_Cond["49 Bệnh Lý (ICD-10)<br/>Tier A (Full Pathway) · Tier B (DDx)"]
        KG_Evid["204 Triệu Chứng & Tiền Sử (Mila DDXPlus)"]
        KG_Labs["157 Xét Nghiệm LOINC (Sanity Bounds & Clinical Alerts)"]
        KG_Safety["Lưới DDI Men Gan CYP2C9 · Chỉnh Liều Thận eGFR · Dị Ứng Chéo"]
        KG_Nurse["Phác Đồ Chăm Sóc NANDA-I & Can Thiệp NIC"]
    end

    subgraph TIER5["TẦNG 5: HẠ TẦNG DỮ LIỆU & BẢO MẬT (HL7 FHIR & EVENT SOURCING)"]
        FHIR["HL7 FHIR R4 Store<br/>(Patient, Condition, Observation, MedicationRequest, CarePlan)"]
        EVENT["Append-Only Event Store<br/>(Bất biến phục vụ thanh tra y tế & kiểm thảo tử vong)"]
    end

    TIER1 --> TIER2
    TIER2 --> TIER3
    TIER3 --> TIER4
    TIER3 --> TIER5
```

---

## 2. Bảy Bất Biến An Toàn (The 7 Hard Invariants)

Theo quy định bắt buộc tại [`AGENTS.md`](AGENTS.md), mọi AI Agent và dòng code trong CarePulse phải tuân thủ tuyệt đối 7 điều răn sinh tử:

1. **Ràng buộc cứng từ Knowledge Graph & Safety Grid là Tối thượng:** LLM không bao giờ có quyền bỏ qua, giảm nhẹ hoặc ghi đè một cảnh báo vi phạm cấp độ `CRITICAL` hay `HARD BLOCK`.
2. **Không bao giờ Tự động Phê duyệt (Zero Auto-Approve):** Mọi y lệnh thuốc, chẩn đoán hay kế hoạch chăm sóc bắt buộc phải qua Human Gate (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) với chữ ký xác nhận của nhân viên y tế có thẩm quyền.
3. **Truy xuất Nguồn gốc 100% (Strict Provenance Traceability):** Mọi khuyến cáo điều trị của AI phải đính kèm `source_id` trỏ thẳng tới guideline chính thống của Bộ Y tế trong `knowledge/`. Không có nguồn $\rightarrow$ Không hiển thị.
4. **Không để lộ Dữ liệu Định danh (Zero PHI/PII to External APIs):** Mọi thông tin nhạy cảm của bệnh nhân (Tên, CCCD, SĐT, Địa chỉ) phải được `pii_redactor.py` khử định danh trước khi đóng gói context vào LLM.
5. **Event Store Bất biến (Append-Only Enforcement):** Mọi Domain Event, quyết định lâm sàng và audit log được ghi nhận bất biến vào cơ sở dữ liệu. Tuyệt đối cấm thao tác `UPDATE` hoặc `DELETE`.
6. **Bảo tồn Phân định Thẩm quyền (Authority Boundary):** Phân định rạch ròi giữa quyền tự chủ của điều dưỡng (`AUTONOMOUS`) và các can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED`). AI không được tự ý xóa ranh giới này.
7. **Safe Mode Fallback:** Khi AI gặp lỗi, mất kết nối, độ tin cậy thấp hoặc thiếu dữ liệu xét nghiệm $\rightarrow$ Chuyển sang trạng thái `degraded` hoặc `blocked`, chuyển giao quyền quyết định hoàn toàn cho Bác sĩ.

---

## 3. Clinical Knowledge Graph & Hybrid RAG Engine

### 3.1. Phân Bố Đồ Thị Tri Thức Y Học (469 Nodes & 502 Edges)
Được xây dựng tự động bởi [`scripts/build_knowledge_graph.py`](scripts/build_knowledge_graph.py) từ các nguồn chuẩn mở quốc tế (Mila DDXPlus, MIT ClinicalML EMR, PrecisionHealth LOINC, WHO/CMS ICD-10):

| Phân Loại Node | Số lượng | Vai trò trong hệ thống |
|---|:---:|---|
| **Condition (Bệnh lý)** | **51** | Bao phủ 49 bệnh nội khoa/cấp cứu trọng điểm phân tầng `TIER_A` (8 bệnh có full pathway) và `TIER_B` (41 bệnh DDx), gắn cờ cấp cứu `must_not_miss`. |
| **Evidence / Symptom** | **213** | 204 câu hỏi khám bệnh gốc từ Mila DDXPlus + các triệu chứng lâm sàng chuẩn hóa, hỗ trợ câu hỏi cha–con. |
| **LabTest (LOINC)** | **160** | 157 xét nghiệm LOINC chuẩn hoá với **2 lớp ngưỡng**: Lớp sinh lý (`min/max_reasonable`) chặn lỗi gõ nhầm và Lớp lâm sàng (`critical_high/low`) báo động đỏ. |
| **Drug & DrugClass** | **33** | Danh mục thuốc nội khoa thiết yếu và phân loại dược lý (Fluoroquinolone, Macrolide, Cephalosporin, Penicillin...). |
| **Nursing & Protocol** | **11** | Chẩn đoán điều dưỡng NANDA-I và các can thiệp điều dưỡng NIC theo giờ. |
| **OrganFunction** | **1** | Chỉ số chức năng cơ quan trọng yếu (`eGFR`) dùng để tính toán hiệu chỉnh liều. |

### 3.2. Clinical NLP với Thuật Toán Medical NegEx
Được triển khai tại [`core/rag/clinical_nlp.py`](core/rag/clinical_nlp.py), giải quyết bài toán nhập liệu văn bản tự do của bác sĩ:
- **Từ điển lâm sàng song ngữ (Bilingual Lexicon)**: Ánh xạ hơn 70 biến thể thuật ngữ tiếng Việt & tiếng Anh sang mã chuẩn KG.
- **Medical NegEx**: Tự động nhận diện triệu chứng âm tính/phủ định (*"không sốt", "chưa từng đau ngực", "phủ nhận khó thở"*). Triệu chứng bị phủ định sẽ được đưa vào danh sách loại trừ (`negated_symptoms`) và **loại bỏ 100% khỏi danh sách triệu chứng dương tính**, ngăn chặn hoàn toàn việc chẩn đoán sai lệch.

### 3.3. Lưới Lọc Hybrid RAG 8 Tầng (F0 $\rightarrow$ F7)
Tọa lạc tại [`core/rag/hybrid_filter_pipeline.py`](core/rag/hybrid_filter_pipeline.py), kiểm soát luồng dữ liệu trước khi đến LLM:
- **F0**: Khử PII & Kiểm tra ngưỡng sinh lý xét nghiệm (bắt lỗi gõ Glucose = 5000 mg/dL).
- **F1**: Chuẩn hóa cây triệu chứng và kích hoạt Clinical NLP bóc tách văn bản tự do.
- **F2**: Lọc ứng viên theo Tuổi/Giới (loại trừ bệnh nhi cho cụ già 72 tuổi) và phân loại Tier.
- **F3**: Tính điểm khớp triệu chứng (kết hợp xác suất 270k bệnh án thật MIT EMR) và ghim bệnh cấp cứu `must_not_miss`.
- **F4**: Gợi ý câu hỏi khám bệnh phân tách (Active Questioning) và chỉ định xét nghiệm LOINC 3 tầng.
- **F5**: Truy xuất và gán mã nguồn `source_id` phác đồ Bộ Y tế (QĐ 4815).
- **F6**: Lưới an toàn loại bỏ 100% thuốc vi phạm `HARD_BLOCK` (Warfarin + Levofloxacin), tự đề xuất phác đồ thay thế an toàn.
- **F7**: Chặn đứng mã chẩn đoán ngoài allow-list và áp đặt bắt buộc qua Human Gate.

---

## 4. Kịch Bản Kiểm Thử Chuẩn (Golden Patient)

Hệ thống được chuẩn hóa để vượt qua kịch bản lâm sàng kinh điển:
- **Bệnh nhân:** Cụ ông Nguyễn Văn A, 72 tuổi.
- **Lý do vào viện:** Sốt cao $38.8^\circ\text{C}$ rét run, ho đờm mủ đục, khó thở khi gắng sức ($\text{SpO}_2$ 91%), không đau ngực.
- **Bệnh nền & Thuốc:** Rung nhĩ mạn tính đang điều trị bằng **Warfarin 2mg/ngày**.
- **Tiền sử dị ứng:** Dị ứng **Penicillin** (thể nhẹ).
- **Cận lâm sàng:** $\text{eGFR} = 48\text{ mL/min/1.73m}^2$ (suy thận độ 3a), $\text{Urea} = 8.2\text{ mmol/L}$, $\text{CRP} = 82\text{ mg/L}$, $\text{WBC} = 14.5\times 10^9/\text{L}$.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        SO SÁNH THỰC NGHIỆM TRÊN GOLDEN PATIENT                         │
├───────────────────────────────────┬────────────────────────────────────────────────────┤
│ VECTOR RAG THUẦN TÚY (THẤT BẠI)   │ CAREPULSE HYBRID GRAPHRAG (AN TOÀN TUYỆT ĐỐI)      │
├───────────────────────────────────┼────────────────────────────────────────────────────┤
│ • Thấy query "viêm phổi CAP"      │ • Graph quét 1-hop: Bắt cặp (Levofloxacin,Warfarin)│
│ • Quét guideline thấy đoạn trích: │   ➔ HARD BLOCK: Ức chế CYP2C9 xuất huyết tử vong! │
│   "Levofloxacin 750mg IV q24h"    │ • Graph quét ngưỡng: eGFR 48 < 50                  │
│ • Bỏ quên Warfarin (ở trang khác) │   ➔ Báo động: Bắt buộc giảm 50% liều duy trì!      │
│ • Bỏ quên eGFR 48 (ở bảng khác)   │ • Graph quét dị ứng: Penicillin ➔ Ceftriaxone      │
│ • Đề xuất: Levofloxacin 750mg IV  │   ➔ Cảnh báo: Rủi ro chéo 2%, thêm task theo dõi 30p│
│ ➔ HẬU QUẢ: Xuất huyết não và sốc  │ • ĐỀ XUẤT THAY THẾ AN TOÀN (QĐ 4815/BYT):          │
│   quá liều do độc tính thận!      │   Ceftriaxone 2g IV q24h + Azithromycin 500mg IV   │
└───────────────────────────────────┴────────────────────────────────────────────────────┘
```

---

## 5. Cấu Trúc Thư Mục Dự Án (Project Layout)

```
CarePulse/
├── core/                           # Lõi Logic Lâm Sàng & An Toàn Bệnh Viện
│   ├── contracts.py                # [LOCKED] Hợp đồng Human Gates & Schemas chuẩn
│   ├── rag/                        # Động cơ Hybrid RAG & Clinical NLP
│   │   ├── clinical_nlp.py         # Bộ bóc tách thực thể & thuật toán Medical NegEx
│   │   └── hybrid_filter_pipeline.py# Bộ lọc 8 tầng tất định F0 -> F7
│   ├── safety/                     # Lưới an toàn DDI, eGFR, Dị ứng, Cờ đỏ sinh hiệu
│   │   ├── deterministic_grid.py   # Lưới an toàn 100% Code thuần (Zero-LLM)
│   │   └── red_flags.py            # Thang điểm CURB-65, NEWS-2 & Cờ đỏ cấp cứu
│   ├── agents/                     # Hệ thống 5 OOP Clinical Agents
│   │   ├── base.py                 # Abstract Base Agent
│   │   ├── context.py              # ClinicalContext & AgentResult
│   │   ├── implementations.py      # Diagnostic, OrderBuilder, Nurse, Delta, Discharge
│   │   └── orchestrator.py         # Điều phối đa tác nhân qua các Gate
│   ├── fhir/                       # Mô đun chuyển đổi HL7 FHIR R4 Bundle
│   ├── events/                     # Event Sourcing Append-Only Event Store
│   └── nursing/                    # Kiểm định phân định quyền tự chủ điều dưỡng
│
├── knowledge/                      # Kho Tri Thức Chuẩn Hóa (Source of Truth)
│   ├── doctor/                     # Ma trận 49 bệnh, triệu chứng, DDx, phác đồ QĐ 4815
│   ├── nurse/                      # Thư viện quy trình NANDA-I & can thiệp NIC theo giờ
│   ├── pharmacist/                 # Quy tắc DDI tương tác thuốc, eGFR, dị ứng chéo
│   ├── shared_standards/           # Từ điển triệu chứng bridge, danh mục 157 LOINC
│   └── external_datasets/          # Kho dữ liệu thô ngoại sinh (đã bóc tách vào YAML)
│
├── backend/                        # Backend API (FastAPI)
│   └── app/presentation/main.py    # REST Endpoints, SSE Realtime Events & Healthcheck
│
├── frontend/                       # Giao diện Người dùng (React 19 + TypeScript + Tailwind)
│   └── src/views/steps/            # 5 Bước: Intake, Triage, ClinicalOrder, CarePlan, Discharge
│
├── scripts/                        # Pipelines Xử Lý Dữ Liệu & Khởi Tạo
│   ├── build_knowledge_graph.py    # Xây dựng & Validate NetworkX MultiDiGraph (469 nodes)
│   └── process_external_knowledge.py# Pipeline chuẩn hóa dữ liệu DDXPlus, LOINC, ICD-10
│
├── tests/                          # Bộ Kiểm Thử Tự Động (43 Tests Passed 100%)
│   ├── test_knowledge_graph.py     # 14 Test cases kiểm tra DDI, eGFR, dị ứng, chuỗi lâm sàng
│   ├── test_hybrid_rag_filters.py  # 11 Test cases kiểm tra F0-F7 & Clinical NLP NegEx
│   ├── test_agent_system.py        # 8 Test cases kiểm tra 5 OOP Agents & Guardrails
│   ├── test_api_endpoints.py       # 6 Test cases kiểm tra FastAPI REST endpoints
│   └── test_nursing_order_checker.py# 4 Test cases kiểm tra quyền tự chủ điều dưỡng
│
├── AGENTS.md                       # Bất biến an toàn sống còn cho AI Agents
├── pyproject.toml                  # Quản lý phụ thuộc Python (uv / pip)
└── docker-compose.yml              # Hạ tầng HAPI FHIR R4 + Redis Streams + Postgres
```

---

## 6. Hướng Dẫn Cài Đặt & Khởi Chạy

### 6.1. Yêu cầu Tiên quyết
- **Python:** Phiên bản `>= 3.11` (Khuyên dùng `3.13` với trình quản lý gói `uv`).
- **Node.js:** Phiên bản `>= 18.x` (kèm `npm`).
- **Docker & Docker Compose** (nếu muốn chạy cụm HAPI FHIR và Postgres).

### 6.2. Cài đặt Môi trường
```bash
# 1. Clone repository
git clone git@github.com:civi0411/CarePulse.git
cd CarePulse

# 2. Tạo môi trường ảo và cài đặt thư viện Python
uv venv
source .venv/bin/activate
uv pip install -e .

# 3. Cài đặt dependencies cho Frontend
cd frontend
npm install
cd ..
```

### 6.3. Xây dựng Knowledge Graph & Kiểm tra Tính toàn vẹn
```bash
# Nạp và kiểm định 469 nodes / 502 edges của Knowledge Graph
python3 scripts/build_knowledge_graph.py
```
*Kết quả hiển thị mong đợi:*
```
INFO:ClinicalKnowledgeGraph:Clinical Knowledge Graph Built Successfully: 469 nodes, 502 edges.
✓ All Clinical Knowledge Graph assertions verified!
```

### 6.4. Chạy Ứng Dụng (Full-stack)

**Khởi động Backend (FastAPI):**
```bash
python3 -m uvicorn backend.app.presentation.main:app --host 0.0.0.0 --port 8000 --reload
```
*API Swagger Documentation sẵn sàng tại:* `http://localhost:8000/docs`

**Khởi động Frontend (Vite + React):**
```bash
cd frontend
npm run dev
```
*Giao diện lâm sàng sẵn sàng tại:* `http://localhost:5173`

---

## 7. Kiểm Thử & Thẩm Định Chất Lượng (Quality Gates)

Chạy toàn bộ bộ kiểm thử tự động gồm **43 test cases** bao phủ toàn diện từ Lưới an toàn DDI, Đồ thị tri thức, Bộ lọc RAG F0–F7, Clinical NLP đến các API Endpoints:

```bash
pytest tests/ -v
```

*Kết quả kiểm thử thực nghiệm:*
```bash
============================= test session starts ==============================
collected 43 items                                                             

tests/test_agent_system.py ........                                      [ 18%]
tests/test_api_endpoints.py ......                                       [ 32%]
tests/test_hybrid_rag_filters.py ...........                             [ 58%]
tests/test_knowledge_graph.py ..............                             [ 90%]
tests/test_nursing_order_checker.py ....                                 [100%]

============================== 43 passed in 7.82s ==============================
```

---

## 8. Pháp Lý, Tuân Thủ & Y Đức

- **Khử định danh (De-identification):** Tuân thủ tiêu chuẩn Safe Harbor của HIPAA và Điều 8 Luật Khám bệnh, chữa bệnh 2023 (Việt Nam). Không có bất kỳ thông tin nhận dạng cá nhân nào (PII) được truyền ra ngoài môi trường nội viện.
- **Thanh tra Y tế (Auditability):** Mọi sự kiện từ lúc tiếp nhận đến khi xuất viện được lưu vết bất biến trong Event Store, sẵn sàng trích xuất phục vụ kiểm thảo tử vong, giám định pháp y hoặc thanh tra bảo hiểm y tế.
- **Tuyên bố Miễn trừ Trách nhiệm Lâm sàng (Clinical Disclaimer):** CarePulse là phần mềm hỗ trợ quyết định lâm sàng (Clinical Decision Support Software - CDSS). Mọi quyết định chẩn đoán và điều trị cuối cùng thuộc về bác sĩ và nhân viên y tế có chứng chỉ hành nghề hợp pháp.

---

<div align="center">
  <b>CarePulse Team — Building the Future of Safe Clinical AI</b><br/>
  <i>Engineered with rigorous adherence to Clinical Safety Invariants.</i>
</div>
