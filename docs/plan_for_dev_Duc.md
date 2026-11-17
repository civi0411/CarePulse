# Kế hoạch nối dữ liệu CP03 vào CarePulse

**Ngày:** 17/11/2026 · **Nhánh:** `data/cp03-knowledge-database` (chưa gộp vào `main`)

## 1. Tình trạng hiện tại

Dữ liệu chăm sóc điều dưỡng của CP03 **đã nằm trong repo**, ở `knowledge/nurse/cp03_database/`, nhưng **chưa có dòng code nào
đọc nó**. Đây là chủ ý: lần đồng bộ đầu chỉ thêm dữ liệu, không sửa code, để không vỡ gì đang chạy (14/14 test vẫn pass).

Kiểm tra code hiện có cho thấy bước 2 "Lập kế hoạch điều dưỡng" của CarePulse **chưa đọc knowledge nào cả**:

| Phần | Đang lấy dữ liệu từ đâu |
|---|---|
| Bước 2 · Kế hoạch điều dưỡng (frontend `PlanStage`, `NurseStation`) | Viết cứng trong `frontend/src/mock/carePlan.ts`; frontend không gọi API nào |
| Backend | Chỉ có `/health`, `/api/v1/safety/check`, `/api/v1/gates`; **chưa có API kế hoạch chăm sóc** |
| Model `CarePlan` / `Task` (FHIR) | Có trong `backend/app/domain/models/care_plan.py`, chưa có code nào tạo dữ liệu |
| Kiểm tra y lệnh điều dưỡng (`core/nursing/order_checker.py`) | Đọc `knowledge/pharmacist/{tieu_chi,thuoc_nguy_co_cao,thuoc_de_nham}.csv` (bản cũ của CP03 m3) |
| Knowledge graph (`scripts/build_knowledge_graph.py`) | Đọc `nurse/protocols/nanda_nic_edges.json`, không phải dữ liệu CP03 |
| `knowledge/nurse/care_plans/`, `procedures/`, `order_verification/` | Bản cũ, ít hơn của CP03. Không có code đọc (trừ `order_verification/` là đường dự phòng của `order_checker.py`) |

## 2. Dữ liệu đã có trong `knowledge/nurse/cp03_database/`

Đọc trước: `CAREPULSE_INTEGRATION.md` (quan hệ với bản cũ, nguồn), rồi `README.md` (khung, tên cột, id).

| Module | Dùng cho | File chính |
|---|---|---|
| `m2_ke_hoach_cham_soc/` | **Bước 2 · AI soạn kế hoạch nháp** | `02_cau_truc/nanda_nic_noc/<qt>/{chan_doan,muc_tieu,luong_gia,nhom_can_thiep,hanh_dong,chu_thich}.csv` cho `qt01_copd`, `qt03_suy_tim_nmct`, `qt04_can_thiep_mach_vanh`; `02_cau_truc/nanda_nic_noc/muc_luc.csv` (21 quy trình, cột `thu_muc` trỏ thư mục đã có); `02_cau_truc/sotay_nic/muc_luc.csv` (550 mã NIC tiếng Việt); `03_embedding/chunks_*.jsonl`; `04_dau_ra/phieu_cham_soc/phieu_cham_soc.schema.json` (đầu ra phiếu MS 09/BV-01) |
| `m3_kiem_tra_y_lenh/` | Điều dưỡng đối chiếu y lệnh | `02_cau_truc/{tieu_chi,thuoc_nguy_co_cao,thuoc_de_nham}.csv` (cùng mã `tc001`–`tc011` với bản trong `pharmacist/`, thêm cột `nguon_id`); `05_ca_kiem_thu/y_lenh_gia.jsonl` (18 ca có đáp án) |
| `m1_tra_cuu_quy_trinh/` | Tra quy trình (giả lập) | `02_cau_truc/{van_ban,doan}.csv`, `05_ca_kiem_thu/cau_hoi_chuan.csv` |

**Cây dữ liệu m2** (khoá ngoại):

```
chan_doan.id ──< muc_tieu.chan_doan_id
muc_tieu.id ──< luong_gia.muc_tieu_id        (luong_gia.chu_thich → chu_thich.so → mã NOC)
muc_tieu.id ──< nhom_can_thiep.muc_tieu_id   (nhom_can_thiep.chu_thich → chu_thich.so → mã NIC; có thể trống)
nhom_can_thiep.id ──< hanh_dong.nhom_id      (lý do ở hanh_dong.ly_do hoặc nhom_can_thiep.ly_do_chung)
```

Id ổn định dạng `qt03.cd2.mt1.nh1.hd05`. CSV là UTF-8 có BOM → đọc bằng `encoding="utf-8-sig"`. Cột thêm sau (`tai_lieu`,
`ly_do_chung`, `nguon_id`) có thể thiếu ở vài file → dùng `row.get(...)`.

Code tham khảo ở repo CP03 (`awnpvng/CP03`): `prototype/nursing-care-plan/src/kb.py` (`load_procedure`, `validate`, `chunks`)
làm đúng việc ráp cây này; có thể chép logic sang CarePulse.

## 3. Việc cần làm

Thứ tự đề xuất: A → B → (team quyết) C → D. Làm trên nhánh `data/cp03-knowledge-database` hoặc nhánh tách từ đó.

### A · Module đọc dữ liệu `core/nursing/care_plan_kb.py` (file mới, rủi ro rất thấp)

- `list_procedures()` → các quy trình có `thu_muc` trong `muc_luc.csv` (id, tên, chuyên khoa, trạng thái số hoá).
- `load_procedure(qt)` → cây chẩn đoán → mục tiêu → can thiệp (NIC) → hành động → lượng giá (NOC); mỗi nút kèm `trang`
  và `tai_lieu`.
- `search(query, k)` → tìm trong `03_embedding/chunks_*.jsonl`. Lúc đầu dùng từ khoá (BM25 đơn giản), sau thay bằng embedding.
  **Mặc định lọc bỏ chunk `trang_thai = nhap_ocr_chua_kiem`.**
- Đường dẫn gốc lấy từ biến `KNOWLEDGE_BASE_PATH` (đã có trong `docker-compose.yml`), mặc định `knowledge/`.
- Test `tests/test_care_plan_kb.py`: QT01 có 8 chẩn đoán, QT03 có 11, QT04 có 10; mọi khoá ngoại khớp; `search("phù phổi cấp")`
  trả về chunk của `qt03.cd2…`.

**Xong khi:** test mới pass và 14 test cũ vẫn pass.

### B · API backend (chỉ thêm endpoint, rủi ro thấp)

Thêm vào `backend/app/presentation/main.py`:

- `GET /api/v1/care-plans` → danh sách quy trình.
- `GET /api/v1/care-plans/{qt}` → cây kế hoạch của một quy trình.
- `GET /api/v1/care-plans/search?q=…&k=5` → chunk liên quan, kèm `nguon` (sách, trang) để hiển thị trích dẫn.

Mọi phản hồi phải mang nguồn, theo Bất biến số 3 trong AGENTS.md. Kết quả là **gợi ý nháp**: trạng thái `draft`, phải qua
gate điều dưỡng duyệt (Bất biến số 2).

**Xong khi:** gọi được 3 API trên máy, có test API (FastAPI `TestClient`).

### C · Cho `order_checker.py` đọc m3 của CP03 (đổi hành vi, cần team đồng ý)

Thêm `knowledge/nurse/cp03_database/m3_kiem_tra_y_lenh/02_cau_truc` làm đường **ưu tiên đầu tiên** trong `KNOWLEDGE_ROOT`,
giữ `pharmacist/` làm dự phòng. Mã tiêu chí giống nhau nên `tests/test_nursing_order_checker.py` vẫn phải pass. Có thể thêm
test chạy 18 ca trong `05_ca_kiem_thu/y_lenh_gia.jsonl`.

**Chỉ xoá bản cũ** (`pharmacist/*.csv` của CP03, `nurse/order_verification/`, `nurse/care_plans/`, `nurse/procedures/`) **sau khi**
code đã chuyển hết và test pass.

### D · Frontend bước 2 gọi API thay cho mock (rủi ro cao nhất, phối hợp với người làm frontend)

Thay `frontend/src/mock/carePlan.ts` bằng dữ liệu từ API ở bước B. Hiển thị theo phiếu MS 09/BV-01: mỗi dòng có ngày giờ,
"Theo dõi diễn biến", "Thực hiện y lệnh/chăm sóc"; mỗi gợi ý có nút xem nguồn (đã có `SourceDrawer.tsx`).

## 4. Lưu ý khi làm

- **Không sửa tay file trong `cp03_database/`.** Sửa ở repo CP03 rồi đồng bộ lại:
  `uv run python scripts/sync_cp03_database.py --src <đường dẫn database> --commit <hash>`.
  Kiểm tra bản sao: `uv run python scripts/sync_cp03_database.py --check` phải ra `LỖI (0)`.
- **Nguồn:** `anh_xa_nguon_carepulse.csv` nối mã nguồn CP03 với `source_id` trong `knowledge/sources.yaml`. Mới có 2 nguồn trùng;
  sách NANDA-NIC-NOC Việt Nam, sổ tay NIC, phiếu MS 09/BV-01, CDC, WHO, 2 danh mục ISMP **chưa có `source_id`**. Việc thêm vào
  `sources.yaml` là việc của người curate (AGENTS.md: Human Curate Only). Trước khi có, API phải trả kèm mã nguồn CP03 và
  không được coi là đã đạt Bất biến số 3.
- **Mức tin cậy dữ liệu:**
  - QT01 chép tay, chưa đối chiếu lần 2.
  - QT03, QT04 dựng tự động từ OCR, **chưa đối chiếu với sách** (xem `doi_chieu.csv` trong từng thư mục).
  - `chunks_ocr_nhap.jsonl` là OCR nháp, chỉ để phát triển.
  - Toàn bộ m1, m3 và ca kiểm thử là **giả lập**.
- **Chạy test:** `uv run --with pytest python -m pytest -q tests` (môi trường `uv` hiện chưa có pytest; chạy từ gốc repo để
  import được `core`).
- **Xuống dòng:** git trên Windows có thể đổi LF/CRLF; script đồng bộ đã băm theo nội dung chuẩn hoá nên không báo lệch giả.
