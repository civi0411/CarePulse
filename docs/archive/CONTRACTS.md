# Hợp đồng dữ liệu giữa các vai (Canonical Data Contracts v4.1)

Các thực thể lõi nằm tại `core/domain/encounter.py`, `core/domain/timeline.py` và `core/agents/context.py`.

| Thực thể / Schema | Người tạo | Người đọc | Ghi chú chuẩn v4.1 |
|---|---|---|---|
| `Encounter` & `VitalSigns` / `LabValue` | HIS Adapter / Intake | Bác sĩ, Dược sĩ, Điều dưỡng | Bi-temporal (`valid_time`, `recorded_time`, `status`), Tri-state (`allergy_status`, `medication_history_status`), lưu `raw_value`/`raw_unit` song song chuẩn SI |
| `DerivedTimeline` (`core/domain/timeline.py`) | Data Plane (in-RAM) | Toàn bộ Agents & 6 LLM Tools | Dựng theo mốc `as_of`, tính DOT từ MAR, $\Delta\text{Lab}$, gắn `fact_id` cho mọi dữ kiện |
| `ClinicalOrder` vs `MedicationAdministration` | Bác sĩ (kê) / Điều dưỡng (MAR) | Cả ba vai | Tách biệt hoàn toàn y lệnh đã kê với thuốc thực tế đã đưa vào cơ thể |
| `ServiceRequest` / `DiagnosticReport` / `MicrobiologyAST` | Bác sĩ / LIS / RIS-PACS | Bác sĩ, Dược sĩ | Kết quả CĐHA, xét nghiệm, kháng sinh đồ chuẩn CLSI M100 |
| `ClinicalContext` & `AgentResult` | `ClinicalOrchestrator` | 8 Clinical Agents | Hỗ trợ fail-closed (`status`: `ok \| warning \| blocked \| degraded \| insufficient_data \| requires_gate_3`), bắt buộc `provenance.source_ids` |
| `OrderDiffAction` (`order_diff.py`) | `DailyOrderDiffEngine` | Bác sĩ, Dược sĩ | 5 hành động (`CONTINUE`, `ADJUST_DOSE`, `DISCONTINUE`, `STEP_DOWN`, `ADD_NEW`) |
| `ThinAIStore` (4 bảng SQLite) | `core/infrastructure/repositories/thin_ai_store.py` | Governance & Audit | `tenant_mappings`, `ai_proposals` (TTL 24h + purge), `ai_audit_events` (SHA-256 Zero-PHI), `ai_feedback_metrics` |

## Hàm công khai giữa các vai (chỉ gọi qua các hàm này)
| Hàm | Thuộc | Ai gọi | Ghi chú v4.1 |
|---|---|---|---|
| `safety_grid.check_drug_safety(...)` | Dược lâm sàng (`core/clinical_domains/pharmacy/safety_grid.py`) | Pipeline Bác sĩ, Dược sĩ, Điều dưỡng | DDI 2 tầng (YAML + QĐ 5948 + DDInter), chỉnh liều thận eGFR (YAML + QĐ 2147), tương kỵ IV, thai kỳ/sữa mẹ |
| `safety_grid.check_allergy(...)` | Dược lâm sàng (`core/clinical_domains/pharmacy/safety_grid.py`) | Pipeline Bác sĩ, Điều dưỡng | Phân loại chuỗi nhánh R1 (không chặn oan Cefazolin-Ceftriaxone) & SCAR SJS/TEN |
| `check_line(...)` | Điều dưỡng bệnh phòng (`core/clinical_domains/nursing/ward/safety.py`) | Trạm điều dưỡng / MAR | Ủy quyền 100% sang `safety_grid` + bổ sung ghi chú High-Alert / LASA cho điều dưỡng |
| `daily_order_diff_engine.evaluate(...)` | Bác sĩ / Dược sĩ (`core/clinical_domains/doctor/order_diff.py`) | Hội đồng điều trị ngày thứ N | 5 hành động (`CONTINUE`, `ADJUST_DOSE`, `DISCONTINUE`, `STEP_DOWN`, `ADD_NEW`) theo QĐ 5631/QĐ-BYT & AST |
| `wisca_engine.compute_coverage(...)` | Bác sĩ (`core/clinical_domains/doctor/wisca.py`) | Khởi trị kháng sinh kinh nghiệm | $P(\text{cover}) = \sum_i p_i \cdot s_i$ kèm Wilson 95% CI theo kháng sinh đồ nội viện |
| `6 Typed Read-Only Tools` | LLM Plane (`core/infrastructure/llm/tools.py`) | LLM Airlock Gateway | `get_snapshot`, `get_lab_trend`, `get_med_timeline`, `get_encounter_events`, `get_guideline_rules`, `check_constraints` |
| `post_llm_verifier.verify_or_fallback(...)` | Gate Verifier (`core/infrastructure/llm/verifier.py`) | Hậu kiểm kết quả LLM | 4 tầng: V1 Fact-ID, V2 số + đơn vị 1:1, V3 chống rửa trích dẫn, V4 chống sót an toàn -> Deterministic Fallback |

## Quy tắc phối hợp đã chốt
- Chỉ bác sĩ sửa dòng y lệnh; dược sĩ và điều dưỡng chỉ góp ý.
- Bác sĩ sửa một dòng: xác nhận của dược sĩ và điều dưỡng trên dòng đó bị đặt lại; xác nhận của bác sĩ giữ nguyên. Dòng gắn nhãn "Bác sĩ đã sửa" kèm lý do.
- Dược sĩ và điều dưỡng gửi góp ý thì đồng thời xác nhận; mỗi lần gửi một phiên bản, lưu lịch sử.
- Đầu mục cần chỉ định y khoa không vào kế hoạch điều dưỡng.
- Sau khi chốt mà có dòng bị sửa: y lệnh không còn đủ ba xác nhận, giai đoạn 2 khóa lại.
- Luồng duyệt Human Gates (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) được quản trị tập trung bởi `core/domain/gates.py` và `core/agents/orchestrator.py`.

## Bảo mật & Khử định danh
Mọi vai tuân thủ `docs/PRIVACY.md`. Hàm `redact_clinical_text(text)` của `core/infrastructure/governance/pii_redactor.py` bắt buộc chạy qua `LLMAirlockGateway` trước khi gửi dữ liệu ra mô hình ngôn ngữ bên ngoài. Trạng thái ca bệnh duy trì trong RAM; bản nháp lưu tại `ThinAIStore` với TTL 24h và hỗ trợ xóa sạch (`purge_encounter_derived_data`).
