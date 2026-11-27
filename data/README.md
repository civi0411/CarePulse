# CAREPULSE DATA & AI ARTIFACTS ARCHITECTURE (`data/`)

> Thư mục `data/` chứa **Vùng Data Vận hành (Sandbox)** và **5 lớp Data AI Runtime**.
> Tuyệt đối không lưu tri thức chuẩn hóa (`knowledge/`) hay benchmark ngoại tuyến (`datasets/`) tại đây.

## Phân tầng 5 lớp bên trong `data/`

1. **`patients/` — Sandbox Hồ sơ Người bệnh (Runtime Demo/EMR Overlay)**
   - `schema.sql`, `seeds/clinical_cases.json`: Bộ ca bệnh mẫu đa khoa/đa bệnh nền.
   - `patients.db`, `ward_state.db`: CSDL cục bộ mô phỏng HIS và trạng thái phiếu đi buồng nội trú. Khi nối HIS thật, CarePulse đọc qua `HisStagingAdapter` (Zero-PHI Airlock).
2. **`ai_state/` — Trạng thái Mỏng & Kiểm toán AI (`ThinAIStore`)**
   - `thin_ai_state.sql`, `thin_ai_state.db`: Chứa `clinical_events` + `ai_audit_events` (append-only, SQLite trigger cấm `UPDATE`/`DELETE`), `ai_proposals` (TTL ngắn 24–72h sau xuất viện), `tenant_mappings`, `ai_feedback_metrics`, `idempotency_keys`.
3. **`*/bronze/` — Dữ liệu Thô Chưa Kiểm Chứng (Offline Staging)**
   - `pharmacist/bronze/` (`lactmed_*.json`, `ddinter/`, `docs/`), `nurse/bronze/` (OCR thô NANDA-NIC-NOC).
   - **Cấm `core/` đọc trực tiếp `bronze/` lúc khám bệnh.** Chỉ dùng offline để lọc ra `gold/` hoặc `lookup/`.
4. **`*/gold/`, `*/lookup/`, `nurse/templates/`, `compiled_kb/` — Tài sản Tri thức Dẫn xuất Sạch**
   - `doctor/gold/`, `pharmacist/gold/`, `nurse/gold/`: Chunks sạch đã lọc PHI/PUA, có `source_id`.
   - `nurse/templates/`: Mẫu phiếu `MS: 09/BV-01` dùng cho Safe Mode (tách khỏi `evals/datasets/`).
   - `pharmacist/lookup/`, `pharmacist/formulary.db`, `compiled_kb/`: Từ điển/bảng tra tất định biên dịch sẵn (`qd5948_drug_map.json` kèm `SHA-256`, `icd10_who.json`). Sinh lại qua `uv run python scripts/build_compiled_kb.py`.
5. **`vector_store/` — Chỉ mục Tìm kiếm Dẫn xuất**
   - `qdrant_local/`: 1 Qdrant Local duy nhất (Dual-Vector Dense + Sparse BM25, phân vùng theo metadata `domain: doctor | pharmacy | nurse`). Là build artifact có thể dựng lại từ `gold/` + `knowledge/`.

---
- Tri thức y khoa chuẩn hóa (< 2 MB, Git-controlled): xem [`knowledge/README.md`](../knowledge/README.md).
- Bộ dữ liệu nghiên cứu & benchmark ngoại tuyến (1.9 GB): xem [`datasets/README.md`](../datasets/README.md).

