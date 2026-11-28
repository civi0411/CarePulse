# CAREPULSE — TƯ DUY SẢN PHẨM, LUỒNG SUY LUẬN AI, KNOWLEDGE GRAPH & HYBRID RAG

Tài liệu kỹ thuật & sản phẩm chuyên sâu mô tả cách **CarePulse** vận hành từ lúc tiếp nhận ca bệnh đến khi trả ra phác đồ an toàn cho **Bác sĩ – Dược sĩ – Điều dưỡng**.

---

## 1. TƯ DUY SẢN PHẨM (PRODUCT FLOW & CLINICAL UX)

### 1.1. Hai nguyên tắc thiết kế cốt lõi trên sản phẩm
1. **AI xuất ra trực tiếp trên hồ sơ — không ép nhân viên y tế phải chat:**
   - Khi Bác sĩ hoặc Điều dưỡng mở ca bệnh, toàn bộ phân tích AI đã được tổng hợp sẵn theo đúng vai trò (`RoleFocusedDirective`): **việc ưu tiên ngay**, **cảnh báo an toàn**, **CURB-65 / tiêu chuẩn chuyển uống**, **3 phương án phác đồ kèm độ phủ WISCA**, **SBAR bàn giao**, **lịch MAR 24h** và **dặn dò 4 buổi**.
   - Giao diện [Overview.tsx](../frontend/src/ward/Overview.tsx) áp dụng nguyên tắc **"3 giây nắm ca bệnh"**: thông tin sinh tồn luôn mở, các phân tích sâu đặt trong nhóm thu gọn 1 chạm; loại bỏ toàn bộ thuật ngữ lập trình khỏi màn hình lâm sàng.
   - Khung chat Trợ lý AI là **side-car hỗ trợ theo nhu cầu**, không phải rào cản bắt buộc.
2. **Hiển thị rõ ràng cho người chữa bệnh — Khóa kín tuyệt đối trước khi vào AI (Zero-PHI):**
   - **Lớp EMR cho Bác sĩ & Điều dưỡng** ([cases.py](../core/clinical_domains/nursing/ward/cases.py)): Hiển thị đầy đủ họ tên thật (`Nguyễn Văn An`), mã người bệnh, buồng/giường, tuổi, giới tính, dị ứng để tránh nhầm lẫn người bệnh tại giường (JCI IPSG 1).
   - **Ranh giới AI (Zero-PHI Airlock)**: Trước khi bất kỳ Agent hoặc LLM nào đọc ca bệnh, `SanitizationInterceptor` ([pipeline.py](../core/agents/pipeline.py)) và `ClinicalOrchestrator.run_agent` ([orchestrator.py](../core/agents/orchestrator.py)) thay thế `patient_name` thành `"Bệnh nhân ẩn danh"`, thay thế tên người bệnh xuất hiện trong `chief_complaint` / `proposed_orders` bằng `[TÊN]`, khử SĐT/CCCD/email/địa chỉ/ngày sinh qua `PIIRedactor` ([pii_redactor.py](../core/infrastructure/governance/pii_redactor.py)) và xóa các khóa nhạy cảm khỏi `metadata`.

---

## 2. KIẾN TRÚC DỮ LIỆU & TRI THỨC 4 TRỤ CỘT

```
CarePulse/
├── data/            # Trụ cột 1: Vận hành & Gold Chunks (public schema + seeds + */gold/*.jsonl)
│   ├── patients/    # schema.sql + seeds/clinical_cases.json (DB runtime .db tự động ignore)
│   ├── doctor/gold/ # Gold clinical chunks cho phân hệ Bác sĩ
│   ├── pharmacist/  # formulary_schema.sql + gold/chunks.jsonl (8.6 MB BYT/Dược thư/BHYT)
│   ├── nurse/gold/  # Gold chunks quy trình CP03 & sổ tay NANDA-NIC-NOC (1.5 MB)
│   └── ai_state/    # thin_ai_state.sql (Append-only EventStore & AI Audit)
├── knowledge/       # Trụ cột 2: SSOT Tri thức Chuẩn hóa (< 2 MB YAML/CSV, 100% trong Git)
│   ├── doctor/      # 66 Disease Cards, bayesian_lr_catalogue.yaml (30 bệnh), cls_triggers...
│   ├── pharmacist/  # drug_interactions.yaml, renal_adjustments.yaml, allergy_taxonomy.yaml, iv_compatibility.yaml
│   ├── nurse/       # nanda_nic_noc.yaml, cp03_procedures.yaml
│   └── shared_standards/ # LOINC, ICD-10, 183 FIND_*, 12-Organ & Cascade rules, sources.yaml
├── core/            # Trụ cột 3: AI Core, Clean Domain, Safety Grid & Infrastructure
├── datasets/        # Trụ cột 4: Benchmarks ngoại tuyến (1.9 GB, không commit Git)
└── evals/           # Bộ đánh giá Golden QA & kiểm toán lâm sàng
```

---

## 3. KNOWLEDGE GRAPH & TRUY VẤN GRAPHRAG (`core/infrastructure/kg/`)

Đồ thị tri thức lâm sàng là `nx.MultiDiGraph` nạp hoàn toàn từ `knowledge/` qua [`builder.py`](../core/infrastructure/kg/builder.py) và các domain loaders (`loaders/pharmacy_loader.py`, `loaders/nursing_loader.py`, `loaders/order_set_loader.py`, `loaders/paraclinical_loader.py`), hiện đạt **2.283 nodes** và **5.262 edges**.

- **Cấu trúc Node chính:** `Condition` (ICD-10), `Symptom` / `Evidence`, `LabTest` (LOINC), `Drug`, `DrugClass`, `OrganFunction`, `SpecialtyHub`, `DiseaseCluster`, `SyndromeCluster`, `NANDADiagnosis`, `NOCOutcome`, `NICIntervention`, `ImagingFinding`, `WHOChapter`.
- **Cấu trúc Edge chính:** `PRESENTS_SYMPTOM`, `HAS_CANDIDATE_DDX`, `INDICATES_WORKUP`, `MONITORED_BY`, `INTERACTS_WITH`, `BYT_5948_CONTRAINDICATED`, `DOSE_ADJUSTED_FOR`, `CROSS_REACTS_WITH`, `IV_INCOMPATIBLE_WITH`, `LACTATION_RISK`, `TRIGGERS`, `CLS_TRIGGERS_ACTION`, `MANAGED_BY_HUB`, `PART_OF_CLUSTER`.
- **Tầng truy vấn (`queries/`):** [`ClinicalKnowledgeGraphService`](../core/infrastructure/kg/service.py) kế thừa `BaseKnowledgeRetriever` và ủy quyền sang 3 module:
  - [`subgraph_queries.py`](../core/infrastructure/kg/queries/subgraph_queries.py): Trích xuất đồ thị con ca bệnh (`get_patient_clinical_subgraph`), tìm kiếm node (`search_nodes`), 3-Tier Proxy View (`get_view`: Core KG + Specialty Pack + Tenant Overlay).
  - [`pharmacy_queries.py`](../core/infrastructure/kg/queries/pharmacy_queries.py): Truy xuất đa chặng Drug → DrugClass → Cross-Allergy / Renal / LactMed / IV Y-site / QĐ 5948 (`retrieve_drug_graph_facts`).
  - [`clinical_queries.py`](../core/infrastructure/kg/queries/clinical_queries.py): Định tuyến cụm hội chứng (`resolve_syndrome_clusters`), phanh CLS (`get_cls_triggers`), NANDA-NIC-NOC (`get_nanda_care_plan`), fallback 21 chương WHO (`get_tier_c_chapter_fallback`).

---

## 4. HYBRID RAG, VECTOR DB & CƠ CHẾ TRUY XUẤT

CarePulse kết hợp **3 kênh truy xuất bổ trợ nhau** để không bỏ sót thuốc, mã bệnh hay quy trình kỹ thuật:

1. **Dense + Sparse Vector Search (`UnifiedQdrantStore` — `core/infrastructure/vector/qdrant_store.py`):**
   - Một VectorDB engine duy nhất cho toàn hệ thống (FastEmbed `384-dim` + Sparse BM25 + RRF, loại bỏ hoàn toàn `faiss`), lưu chỉ mục theo `domain`, `role_scope`, `evidence_tier`, `icd10_chapter`.
   - Phục vụ truy xuất ngữ nghĩa sâu cho các thẻ bệnh (`knowledge/doctor/disease_cards/*.yaml`), hướng dẫn BYT và tài liệu Dược/Điều dưỡng.
2. **Graph-Guided Anti-Contradiction (`GraphGuidedHybridRetriever`) + Lost-in-the-Middle:**
   - KG cung cấp danh sách thuốc chống chỉ định (`excluded_entities`) để lọc cứng các đoạn văn khuyên dùng thuốc bị cấm trước khi đưa vào `EvidenceBundle` & `ClaimPlan`.
   - Áp dụng **Lost-in-the-Middle reordering (`1→3→5→4→2`)** khi đóng gói ngữ cảnh trước khi đưa vào LLM soạn Phiếu chăm sóc Mẫu 09/BV-01.
3. **GraphRAG + Deterministic Lookup:**
   - Tra cứu chính xác 633 cặp chống chỉ định QĐ 5948/QĐ-BYT, DDInter 2.0, chỉnh liều thận 46 thuốc QĐ 2147/QĐ-BYT và danh mục BHYT TT 20/2022/TT-BYT (cập nhật TT 37/2024/TT-BYT) mà không phụ thuộc xác suất của vector embedding.

---

## 5. LUỒNG SUY LUẬN LÂM SÀNG (`F0 -> F7` & BAYESIAN DDx)

Toàn bộ luồng suy luận chẩn đoán và sàng lọc an toàn đi qua [`HybridRAGFilterPipeline`](../core/clinical_domains/doctor/hybrid_pipeline.py) & [`pipeline_stages.py`](../core/clinical_domains/doctor/pipeline_stages.py):

```mermaid
flowchart TD
    IN["Input Ca bệnh (Triệu chứng, Sinh hiệu, CLS, Bệnh nền, Dị ứng)"] --> F0["F0: Zero-PHI & Lab Sanity Bounds"]
    F0 --> F1["F1: Evidence Normalizer + Medical NegEx NLP"]
    F1 --> F2["F2: Demographic Scope (Thai kỳ/Tuổi) & Coverage Tier Gate"]
    F2 --> F3["F3: KG Subgraph + Empirical Weights + Bayesian DDx + Must-Not-Miss Pinning"]
    F3 --> F4["F4: Active Questioning & Entropy-Gain Discriminating Workup (LOINC)"]
    F4 --> F5["F5: Guideline Provenance Retriever (100% source_id BYT)"]
    F5 --> F6["F6: Deterministic Safety Veto (DDI/eGFR/Allergy/Hepatic/IV/Maternal)"]
    F6 --> F7["F7: Allow-list Output Guard + Human Gate (GATE_3 / GATE_4)"]
```

- **Bayesian DDx Engine** ([`bayesian_ddx.py`](../core/clinical_domains/doctor/bayesian_ddx.py)): Tính xác suất hậu nghiệm từ prior bệnh + Likelihood Ratio (`knowledge/doctor/bayesian_lr_catalogue.yaml`, 30 bệnh lý) cho triệu chứng dương tính/phủ định (NegEx), xét nghiệm và CĐHA; chọn 3 cận lâm sàng giảm entropy nhiều nhất (`select_discriminating_workups`).
- **Scoring Strategies** ([`core/clinical_domains/scoring/`](../core/clinical_domains/scoring/registry.py)): Tính điểm tất định CURB-65, PSI, SMART-COP, qSOFA, Alvarado, Dengue Warning, Braden, Morse.
- **Disposition Engine** ([`disposition.py`](../core/clinical_domains/doctor/disposition.py)): Phán đoán nơi điều trị (`OUTPATIENT` / `INPATIENT_WARD` / `ICU_ADMISSION`) theo cờ đỏ nguy kịch và từng mặt bệnh.
- **Deterministic Safety Grid** ([`safety_grid.py`](../core/clinical_domains/pharmacy/safety_grid.py) & `safety_checkers/`): Phanh an toàn 100% code thuần (Triple Whammy, QĐ 5948, DDInter, eGFR/QĐ 2147, IV Y-site theo tuổi, HepaticGuard, LactMed/thai kỳ, dị ứng chuỗi nhánh R1 & SCAR).

---

## 6. LUỒNG LLM AIRLOCK & KIỂM SOÁT CỔNG CON NGƯỜI

1. **Pre-Execution Guardrail & Zero-PHI Airlock:**
   - `prompt_guard` chặn prompt injection ngay từ `/api/v1/chat` và `AgentPipeline`.
   - `SanitizationInterceptor` + `LLMAirlockGateway` ([`gateway.py`](../core/infrastructure/llm/gateway.py)) đảm bảo **0 thông tin định danh** rời sang nhà cung cấp LLM bên ngoài.
   - Thiếu `LLM_API_KEY` hoặc mô hình ngoài danh sách duyệt → tự động chuyển **Safe Mode** (dùng kết quả tất định + RAG nội bộ, không dừng hệ thống).
2. **Post-LLM Verifier (`V0–V8`) & `TypedLLMReasoningOutput`:** Tách cứng `grounded_synthesis` (neo quanh `{{FACT-ID}}`) và `open_world_hypotheses` (`UNVERIFIED_HYPOTHESIS`, cấm bịa y lệnh); kiểm tra rò rỉ PHI/ngoại ký tự (`V0`), `fact_id` (`V1`), sai số số liệu `<= 0.5%` (`V2`), đảo cực tính phủ định (`V3–V4`), allow-list thuốc (`V5`), tri-state (`V6–V7`), và tách bạch nhận thức (`V8`). Trượt bất kỳ tầng nào hoặc ở chế độ `DEGRADED` $\rightarrow$ rơi về bản tổng hợp code thuần.
3. **4 Cổng Phê duyệt Con người (Human Gates):** Mọi đầu ra AI đều ở trạng thái **Nháp** cho đến khi chuyên gia y tế ký duyệt (`GATE_3` Chốt chẩn đoán → `GATE_4` Đồng thuận 3 bên Y lệnh → `GATE_6` Xuống thang IV-to-PO → `GATE_5` Xuất viện). Sửa y lệnh tự động reset xác nhận các vai liên quan (`reset_policy.py`).
