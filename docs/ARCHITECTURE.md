# CAREPULSE ARCHITECTURE SPECIFICATION (v4.1 — UNIFIED STANDARD)

> **Định vị sản phẩm:** CarePulse là **System of Intelligence (Lớp Trí tuệ Lâm sàng Bám dính — Clinical AI Overlay)** chạy song hành trên hạ tầng HIS/EMR sẵn có của bệnh viện. Bệnh viện giữ 100% quyền sở hữu dữ liệu gốc (System of Record); CarePulse đọc theo ngữ cảnh vào RAM, chạy suy luận & phanh an toàn tiền định, và trả bản nháp có nguồn để Bác sĩ / Dược sĩ / Điều dưỡng ký duyệt.

---

## 1. Sáu Nguyên tắc Nền tảng (Invariants)

1. **Code quyết định an toàn; LLM chỉ diễn đạt và tóm tắt.** Mọi kiểm tra DDI, chỉnh liều thận eGFR, dị ứng chuỗi nhánh R1, tương kỵ IV và thai kỳ/sữa mẹ chạy 100% bằng mã tiền định.
2. **Mọi dữ kiện có truy xuất nguồn gốc (`source_id`, `fact_id`, `version`, `effective_from`, `confidence_level`).**
3. **Fail-Closed & Tri-State:** Thiếu dữ liệu phải báo `insufficient_data` / `UNVERIFIED`, không dùng giá trị mặc định giả. `unknown` khác hoàn toàn `none_confirmed`.
4. **Human-in-the-Loop Gates:** Mọi kết quả AI bắt đầu ở trạng thái `Draft` và chỉ có hiệu lực sau khi nhân viên y tế ký duyệt (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`).
5. **Ephemeral RAM + Encrypted Short-TTL Proposal State:** Không lưu bản sao EMR dài hạn. Bản nháp chờ duyệt có TTL ngắn (24h) và hỗ trợ xóa sạch (`purge_encounter_derived_data`) khi HIS hủy hồ sơ hoặc bệnh nhân rút đồng ý.
6. **Không tuyên bố chỉ số chưa đo:** Mọi thông số Recall/Precision/Catch Rate đều được đo trực tiếp qua `scripts/eval_v41_metrics.py` và bộ test tự động.

---

## 2. Kiến trúc 5 Tầng (5-Plane Architecture)

```mermaid
flowchart LR
    HIS["HIS / LIS / PACS / MAR<br/>(System of Record của Bệnh viện)"]
    ADAPT["Data Plane<br/>Read-Only Adapter -> Canonical DTO<br/>-> DerivedTimeline (as_of, MAR, DOT)"]
    KG["Knowledge Plane<br/>3-Tier KG Proxy View<br/>(Core + 5 Specialty Packs + Tenant Overlay)"]
    REASON["Reasoning Plane<br/>Hybrid Pipeline F0..F7<br/>Single-Source Safety Grid<br/>Daily Order-Diff & WISCA"]
    LLM["LLM Plane<br/>6 Typed Read-Only Tools -> Airlock<br/>-> LLM -> 4-Stage Post-LLM Verifier"]
    HUMAN["Human Plane & Governance<br/>Human Gates (G3/G4/G6/G5)<br/>Thin AI Store (4 bảng, SHA-256 Audit)"]

    HIS --> ADAPT
    ADAPT --> REASON
    KG --> REASON
    REASON --> LLM
    LLM --> HUMAN
```

---

## 3. Chi tiết từng Tầng

### 3.1. Data Plane (`core/domain/`)
- **Canonical DTO (`core/domain/encounter.py`):**
  - Bi-temporal: `valid_time`, `recorded_time`, `status` (`preliminary | final | corrected`), `raw_value`, `raw_unit`.
  - Tri-state: `allergy_status`, `medication_history_status` (`unknown | none_confirmed | present`).
  - Tách biệt `ClinicalOrder` (y lệnh kê) và `MedicationAdministration` (MAR — thuốc thực tế đã dùng).
  - Hỗ trợ `bmi`, `bsa` (Du Bois), `gestational_weeks`, `ServiceRequest`, `DiagnosticReport`, `MicrobiologyAST`.
- **Derived Timeline (`core/domain/timeline.py`):**
  - `DerivedTimeline.build(encounter, previous_labs, as_of)`: tái hiện trạng thái ca bệnh tại thời điểm `as_of`, tính `DOT` từ MAR thực tế, tính $\Delta\text{Lab}$ và gắn `fact_id` cho mọi dữ kiện.
- **Thin AI Store (`data/ai_state/thin_ai_state.sql`, `core/infrastructure/repositories/thin_ai_store.py`):**
  - Chỉ đúng **4 bảng**: `tenant_mappings`, `ai_proposals` (TTL 24h + purge), `ai_audit_events` (SHA-256 `encounter_hash`/`proposal_hash`, `kg_version`, `rule_version`, `dwell_time_ms`, Zero-PHI), `ai_feedback_metrics`.

### 3.2. Knowledge Plane (`knowledge/` & `core/infrastructure/kg/`)
- **Nguồn chuẩn duy nhất:** `knowledge/shared_standards/sources.yaml` (danh mục nguồn được phép); 13 Disease Cards (`knowledge/doctor/disease_cards/*.yaml`) gắn đầy đủ `version`, `effective_from`, `confidence_level: HUMAN_REVIEWED`, `nursing_monitoring_orders`, `daily_trajectory_rules`.
- **3-Tier KG Proxy View (`kg_service.get_view(specialty_id, tenant_id)`):** Xếp chồng read-only không nhân bản đồ thị trong RAM:
  - Tier 1: Core Clinical KG (NetworkX).
  - Tier 2: 5 Specialty Packs (`knowledge/specialty_packs/`: `internal_medicine`, `pediatrics`, `obgyn`, `icu_critical_care`, `surgery`).
  - Tier 3: Hospital Tenant Overlay (`knowledge/hospital_tenants/<tenant_id>/`: `wisca_antibiogram.yaml`, `formulary_mapping.yaml`).

### 3.3. Reasoning Plane (`core/clinical_domains/` & `core/agents/`)
- **Trục Giá trị Lâm sàng 3 Bước:**
  1. **Chẩn đoán rộng có kiểm soát (`hybrid_pipeline.py`):** Tách bạch `calibrated_candidates` (`HUMAN_REVIEWED`) và `broad_uncalibrated_suggestions` (`SYNTHETIC_PRIOR / BROAD_CANDIDATE`), luôn ghim `must_not_miss_pinned`.
  2. **Y lệnh thông minh 2 tầng (`order_builder.py`):** Yêu cầu `GATE_3` trước khi sinh đơn; Tier A từ 13 Gold Cards + WISCA ($P(\text{cover}) = \sum_i p_i s_i$ kèm Wilson 95% CI tại `wisca.py`); Tier B từ `clinical_recommendations.yaml` / PrimeKG gắn nhãn `BROAD_SUGGESTION / REQUIRE_PHYSICIAN_VERIFY` (không tự bịa liều).
  3. **Điều hướng Điều dưỡng 3 tầng (`nursing_planner.py`):** Tầng 1 theo dõi đặc thù mặt bệnh (`nursing_monitoring_orders`), Tầng 2 NANDA/NIC/NOC, Tầng 3 lịch MAR 24h 5 Đúng + High-Alert + IV compatibility.
- **Single-Source Deterministic Safety Grid (`core/clinical_domains/pharmacy/safety_grid.py`):**
  - `nursing/ward/safety.py` ủy quyền hoàn toàn về `safety_grid.py`.
  - DDI 2 tầng (YAML + QĐ 5948/QĐ-BYT 633 cặp + DDInter 2.0 320k cặp).
  - Chỉnh liều thận 2 tầng (YAML + QĐ 2147/QĐ-BYT 46 thuốc), tự bỏ qua thuốc không cần hiệu chỉnh liều (vd: Ceftriaxone). Khóa CKD-EPI cho thai phụ.
  - Dị ứng theo **chuỗi nhánh R1** (`allergy_taxonomy.yaml`): Cefazolin vs Ceftriaxone khác R1 không chặn oan; Cefotaxime vs Ceftriaxone trùng R1 chặn cứng; SCAR (SJS/TEN/DRESS) chặn cả nhóm + hội chẩn Miễn dịch.
  - Tương kỵ đường truyền IV (`iv_compatibility.yaml`): Ceftriaxone + Calci chặn tuyệt đối trẻ sơ sinh ≤ 28 ngày, cảnh báo tráng dây NaCl 0.9% ở người lớn.
  - Thai kỳ/sữa mẹ theo PLLR & LactMed (không dùng phân loại chữ cái A/B/C/D/X cũ).
  - `apply_alert_budget()`: luôn giữ 100% `hard_blocks`, giới hạn cảnh báo mức thấp để chống mệt mỏi cảnh báo.
- **Daily Order-Diff (`core/clinical_domains/doctor/order_diff.py`):** 5 hành động (`CONTINUE`, `ADJUST_DOSE`, `DISCONTINUE`, `STEP_DOWN`, `ADD_NEW`), nối `antimicrobial_stewardship.yaml` (QĐ 5631/QĐ-BYT), kháng sinh đồ AST và tín hiệu Micro-Triage `oral_tolerance`.

### 3.4. LLM Plane & Anti-Hallucination (`core/infrastructure/llm/`)
- **6 Typed Read-Only Tools (`tools.py`):** `get_snapshot`, `get_lab_trend`, `get_med_timeline`, `get_encounter_events`, `get_guideline_rules`, `check_constraints`. Mọi công cụ trả về `{data, data_quality, coverage_report, fact_ids}`.
- **4-Stage Post-LLM Verifier (`verifier.py`):**
  - `V1`: Kiểm tra mọi `[FACT-xxx]` có trong `FactCatalog`.
  - `V2`: Khớp 1:1 con số + đơn vị lâm sàng.
  - `V3`: Phát hiện rửa trích dẫn (Citation Laundering).
  - `V4`: Chống bỏ sót cảnh báo `BLOCK`/`CRITICAL`.
  - Không đạt → tự động chuyển sang **Deterministic Fallback** 100% code template.

---

## 4. Quy trình Kiểm chứng Chuẩn

```bash
# Chạy toàn bộ bộ test tự động (bao gồm QA Matrix v4.1: Golden, Negative, Metamorphic)
uv run pytest -q

# Đo chỉ số thực nghiệm Safety Recall/Precision & Verifier Catch Rate
uv run python scripts/eval_v41_metrics.py

# Kiểm tra biên dịch TypeScript Frontend
cd frontend && npm run build && cd ..
```

