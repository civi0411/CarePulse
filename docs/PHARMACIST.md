# Phân hệ Dược lâm sàng (`core/clinical_domains/pharmacy/`) — Đặc tả Kỹ thuật v4.1

Phân hệ Dược lâm sàng (Pharmacy Subsystem) là trụ cột nghiệp vụ then chốt trong Kiến trúc 4 Trụ cột của **CarePulse**. Phân hệ này cung cấp 2 năng lực cốt lõi:
1. **Lưới An toàn Thuốc Tiền định Duy nhất (Single-Source Deterministic Safety Grid - `safety_grid.py`):** 100% code thuần, không qua LLM, phục vụ thẩm định tự động y lệnh thuốc cho Bác sĩ, Dược sĩ và Điều dưỡng.
2. **Kho Tri thức Dược Lâm sàng & Chatbot Thẩm định (Pharmacy RAG Assistant):** Truy xuất thông tin đa tầng (Dense + Sparse Qdrant + Cross-Encoder Rerank) kèm trích nguồn minh chứng trang gốc PDF.

## 1. Năng lực Thẩm định An toàn Dược (Deterministic Safety Grid v4.1)

Toàn bộ logic soát an toàn thuốc được tập trung tại `core/clinical_domains/pharmacy/safety_grid.py` (các module khác như `nursing/ward/safety.py` ủy quyền 100% về đây):

- **Tương tác thuốc (DDI) 2 tầng:**
  - *Tier 1:* Bảng quy tắc YAML nội viện (`knowledge/pharmacist/drug_interactions.yaml`).
  - *Tier 2:* Danh mục 633 cặp chống chỉ định Bộ Y tế (`data/pharmacist/lookup/qd5948_ccd.json` theo QĐ 5948/QĐ-BYT) và Cơ sở dữ liệu tương tác sâu DDInter 2.0 (`data/pharmacist/lookup/ddinter.sqlite` với 320.470 cặp).
- **Chỉnh liều theo chức năng thận (eGFR / Clcr) 2 tầng:**
  - *Tier 1:* Ngưỡng hiệu chỉnh liều YAML (`knowledge/pharmacist/renal_adjustments.yaml`).
  - *Tier 2:* Phụ lục 1 QĐ 2147/QĐ-BYT (`data/pharmacist/lookup/renal_dosing.json` gồm 46 kháng sinh theo các dải Clcr >50-90, 10-50, <10 ml/phút). Tự động nhận diện và bỏ qua các thuốc không cần chỉnh liều (vd: Ceftriaxone chuyển hóa kép qua gan mật).
  - *An toàn Thai kỳ:* Tự động khóa công thức CKD-EPI cho thai phụ, khuyến cáo dùng Creatinin huyết thanh và Protein niệu.
- **Phả hệ Dị ứng theo Chuỗi nhánh R1 (`knowledge/pharmacist/allergy_taxonomy.yaml`):**
  - Không gộp cứng toàn bộ thế hệ Cephalosporin: Cefazolin khác chuỗi R1 không chặn oan Ceftriaxone (<1% rủi ro); Cefotaxime trùng chuỗi R1 aminothiazolyl methoxyimino chặn cứng Ceftriaxone.
  - Nhận diện cơ chế dị ứng nặng muộn trên da SCAR (SJS / TEN / DRESS / AGEP): chống chỉ định tuyệt đối cả nhóm cấu trúc và chuyển hội chẩn Dị ứng - Miễn dịch lâm sàng.
- **Tương kỵ Đường truyền Tĩnh mạch IV Y-Site (`knowledge/pharmacist/iv_compatibility.yaml`):**
  - Quy tắc phân tầng theo độ tuổi cho Ceftriaxone + Dung dịch chứa Calci (Ringer Lactate, Hartmann): Chặn cứng `CRITICAL` tuyệt đối ở trẻ sơ sinh $\le 28$ ngày tuổi; cảnh báo `WARNING` bắt buộc tráng dây truyền bằng NaCl 0.9% ở người lớn.
  - Tương kỵ kết tủa Furosemide (kiềm) với Quinolone; chống chỉ định pha Phenytoin trong Dextrose/Glucose.
- **An toàn Thai kỳ & Cho con bú:**
  - Áp dụng chuẩn PLLR (Sections 8.1 - 8.3) và cơ sở dữ liệu NCBI LactMed (`knowledge/shared_standards/lactation_safety_rules.yaml`). Tuyệt đối không dùng hệ thống chữ cái A/B/C/D/X cũ.
- **Tra cứu Thanh toán BHYT:**
  - Tra cứu 1.037 hoạt chất theo Thông tư 20/2022/TT-BYT (`data/pharmacist/lookup/bhyt_tt20_2022.json`).
- **Cơ chế Ngân sách Cảnh báo (Alert Budget):**
  - Luôn bảo toàn 100% các chặn cứng `CRITICAL` / `HARD BLOCK`.
  - Giới hạn các cảnh báo mức thấp/trung bình (`max_non_critical_alerts`) để chống mệt mỏi cảnh báo (alert fatigue) cho bác sĩ và dược sĩ.

## 2. Quy trình Chatbot Thẩm định & Hỏi đáp Dược

Dược sĩ dán y lệnh (tùy chọn) và đặt câu hỏi. Mỗi lượt xử lý diễn ra tuần tự:

1. **Nhận diện thuốc:** Chuẩn hóa biệt dược sang hoạt chất ATC chuẩn qua `DrugNormalizer`.
2. **Tra bảng tiền định (Deterministic Lookups):** Tra cứu QĐ 5948, DDInter 2.0, QĐ 2147 và TT 20/2022.
3. **Truy xuất RAG Hybrid:** BGE-M3 (dense + sparse lexicons) trên Qdrant local, gộp kết quả qua Reciprocal Rank Fusion (RRF), xếp hạng lại bằng `bge-reranker-v2-m3`.
4. **Soạn thảo câu trả lời:** LLM viết câu trả lời dựa trên các đoạn nguồn đã đánh số `[n]`.
5. **Kiểm tra trích dẫn & Con số:** `MultiStagePostLLMVerifier` kiểm tra đối chiếu 1:1 con số, liều lượng, đơn vị và phát hiện trích dẫn sai lệch trước khi trả kết quả cho người dùng.

| Thư mục / Tệp trong `core/clinical_domains/pharmacy/` | Chức năng |
|---|---|
| `safety_grid.py` | Lưới an toàn tiền định hợp nhất (DDI, eGFR, R1 allergy, IV compatibility, alert budget) |
| `rag/` | Bảng thuốc, embedding, Qdrant, truy xuất, các bảng tra (`contraindicated`, `interactions`, `renal`, `bhyt`) |
| `rag/ingest/` | Tải nguồn, cắt chunk, nạp Qdrant, đo Recall |
| `chat/` | `assistant.ask`, soạn câu trả lời, đối chiếu câu căn cứ minh chứng |
| `common/` | Đọc biến môi trường `.env`, cấu hình đường dẫn `ROOT` |

Nằm ngoài `core/clinical_domains/pharmacy/` sau khi chuyển:

| Đường dẫn | Nội dung |
|---|---|
| `core/infrastructure/llm/client.py` | gọi LLM: NVIDIA NIM (tạm thời) hoặc Claude |
| `core/infrastructure/governance/pii_redactor.py` | `redact_clinical_text`: khử định danh trước khi gọi LLM (thay `privacy/redact` cũ) |
| `backend/app/presentation/api_v1/routers/pharmacist_router.py` | router FastAPI |

`safety_grid.py` tại `core/clinical_domains/pharmacy/` là Single Source of Truth cho toàn bộ các phân hệ lâm sàng. Luồng hội thoại thống nhất `POST /api/v1/chat` (vai `pharmacist`) sử dụng `PharmacistConsultantAgent` kết hợp phanh an toàn `safety_grid.py` và bảng tra cứu chuyên sâu `PharmacistAssistant.review_tables()`.

Danh mục nguồn được phép: nguồn chuẩn duy nhất tại `knowledge/shared_standards/sources.yaml` (được liên kết biểu tượng sang `knowledge/pharmacist/chatbox/sources.yaml`).

## Endpoint (`pharmacist_router.py`, đăng ký trong `api_v1/routers/__init__.py`)

- `GET /api/v1/pharmacist/chat/status`: kiểm tra trạng thái sẵn sàng của kho tri thức Qdrant và mô hình ngôn ngữ.
- `POST /api/v1/pharmacist/chat/ask` `{question, order}`: kết quả tra bảng tiền định (`contraindications`, `interactions`,
  `renal`, `bhyt`), các đoạn nguồn (`passages`), câu trả lời (`answer`), nguồn đã trích (`sources`, kèm câu căn cứ),
  số liệu chưa khớp nguồn (`unverified`).
- `POST /api/v1/chat`: Endpoint hội thoại lâm sàng hợp nhất v4.1 tự động định tuyến theo `role="pharmacist"` sang `PharmacistConsultantAgent`.

## Bất biến CarePulse (AGENTS.md)

- **3, Nguồn gốc nghiêm ngặt (Strict Provenance):** chỉ trả lời từ đoạn trích dẫn được đánh số; mã nguồn bắt buộc đăng ký trong `knowledge/shared_standards/sources.yaml`. Không tìm thấy nguồn thì trả lời rõ "không tìm thấy nguồn".
- **4, Khử định danh (Zero-PHI Airlock):** `pii_redactor.redact_clinical_text` khử sạch tên, ngày sinh, CCCD, SĐT, mã bệnh nhân và gộp tuổi/cân nặng thành khoảng trước khi gửi sang LLM bên ngoài. Không lưu hội thoại vào cơ sở dữ liệu dài hạn; nhật ký kiểm toán lưu mã băm SHA-256 qua `ThinAIStore`.
- **7, Safe Mode Fallback:** thiếu thư viện, dữ liệu hoặc Qdrant thì `status` trả `degraded`, chuyển giao toàn bộ quyền kiểm tra cho Dược sĩ lâm sàng.
- **Phanh an toàn tiền định:** Kiểm tra dị ứng, DDI, chỉnh liều thận bằng luật cố định. LLM chỉ diễn đạt lại kết quả tra bảng, không có quyền tự tính liều hay ghi đè cảnh báo.

## Cài đặt và chạy luồng kiểm định y lệnh

Làm lần lượt từ bước 0 đến bước 6, gõ lệnh ở thư mục gốc repo (trừ khi ghi khác). Mọi lệnh chạy được cả trên
PowerShell lẫn bash, trừ chỗ có ghi riêng. Máy không cần cài Python: backend chạy trong Docker.

Luồng này phục vụ vai **"Dược sĩ lâm sàng"** khi tra cứu kiến thức dược chuyên sâu (giao diện gọi `POST /api/v1/pharmacist/chat/ask` hoặc `POST /api/v1/chat` với `role="pharmacist"`).

### 0. Chuẩn bị máy

| Cần | Ghi chú |
|---|---|
| Docker | Windows, macOS: Docker Desktop (Windows chọn nền WSL 2). Linux: Docker Engine |
| GPU NVIDIA từ 4 GB VRAM (nên có) | Windows: chỉ cần driver NVIDIA mới. Linux: cài thêm NVIDIA Container Toolkit. Không có GPU vẫn chạy được trên CPU (chậm, chưa thử) |
| Node.js 20 trở lên | chạy giao diện (nhóm đang dùng Node 24) |
| RAM 16 GB, ổ trống | model 4,5 GB, image Docker (có torch bản CUDA) vài GB, dữ liệu khoảng 130 MB |
| Mạng | lần đầu dựng image và tải model; mỗi lần gọi LLM |
| Khoá LLM | lấy ở bước 2 |

**Không cần chạy model hay server riêng.** BGE-M3 (embedding) và bge-reranker-v2-m3 (rerank) chạy ngay trong tiến
trình backend qua thư viện FlagEmbedding (`rag/embedder.py`, `rag/retrieve.py`). Qdrant chỉ là thư mục cục bộ, không
cần container Qdrant. Không dùng `docker compose up` (`make up`) cho luồng này: image `backend` của compose là
Python 3.11 và không cài nhóm `[pharmacist]`, nên module báo `degraded`.

### 1. Code và dữ liệu

Clone repo, dùng nhánh `main`. Dữ liệu **không có trong git** (DDInter chỉ cho dùng phi thương mại, danh mục BHYT là
văn bản quét) mà nằm trong tệp zip dữ liệu dược sĩ đã gửi trong nhóm. Giải nén vào gốc repo sao cho có đủ:

```text
data/pharmacist/lookup/renal_dosing.json      liều theo Clcr
data/pharmacist/lookup/bhyt_tt20_2022.json    danh mục BHYT
data/pharmacist/lookup/qd5948_ccd.json        tương tác chống chỉ định QĐ 5948
data/pharmacist/lookup/ddinter.sqlite         DDInter
data/pharmacist/gold/chunks.jsonl             đoạn nguồn
data/pharmacist/qdrant_local/                 vector (collection knowledge_v1)
data/pharmacist/bronze/docs/                  tệp gốc, để link nguồn mở đúng trang PDF (thiếu vẫn chạy)
```

Zip giải ra thư mục `pharmacist/` thì chuyển thư mục đó vào `data/`. Kiểm tra nhanh: `ls data/pharmacist` phải thấy
`bronze`, `gold`, `lookup`, `qdrant_local`.

### 2. Tệp `.env`

```bash
cp .env.example .env
```

Mở `.env`, điền **một** khoá LLM:

- NVIDIA NIM (nhóm đang dùng): đăng nhập https://build.nvidia.com, chọn một model, bấm "Get API Key", được khoá dạng
  `nvapi-...`. Điền `NVIDIA_API_KEY=nvapi-...`.
- Hoặc OpenRouter (có model miễn phí): tạo khoá tại https://openrouter.ai/keys (dạng `sk-or-v1-...`), điền
  `OPENROUTER_API_KEY=...`.

Điền `LLM_PROVIDER` khớp với khoá vừa điền (`nim` cho NVIDIA, `openrouter` cho OpenRouter): nhà cung cấp phải được chọn
tường minh và nằm trong danh sách duyệt `config/llm.yaml`, để trống thì không gọi LLM. Các biến khác giữ nguyên, đặc biệt **để trống
`QDRANT_URL`** (có giá trị là module đi tìm Qdrant server, bỏ qua `data/pharmacist/qdrant_local`).

- Không viết chú thích sau giá trị (`KEY=abc # ghi chú`): bộ đọc `.env` (`common/env.py`) giữ cả phần ghi chú
  trong giá trị.
- Chỉ gửi dữ liệu hư cấu ra LLM bên ngoài (Mentor chưa xác nhận việc gửi dữ liệu thật): không dán y lệnh thật.
- Thiếu khoá thì vẫn chạy: trả kết quả tra bảng và đoạn nguồn, chỉ không có câu trả lời diễn đạt.

### 3. Dựng image Docker

```bash
docker build -f docker/pharmacist.Dockerfile -t carepulse-pharmacist:py3.12 .
```

Lần đầu mất khá lâu (tải torch bản CUDA và thư viện theo đúng `uv.lock`). Chỉ dựng lại khi `pyproject.toml` hoặc
`uv.lock` đổi. Image chỉ chứa thư viện; code, dữ liệu và `.env` được mount từ repo lúc chạy.

Kiểm tra container thấy GPU (in `True` là được; `False` hoặc lỗi thì xem mục 0):

```bash
docker run --rm --gpus all carepulse-pharmacist:py3.12 python -c "import torch; print(torch.cuda.is_available())"
```

### 4. Chạy backend

```bash
docker run --rm --name carepulse-pharm --gpus all -p 127.0.0.1:8001:8000 -v "${PWD}:/app" -v carepulse_hf_cache:/hf carepulse-pharmacist:py3.12
```

Để cửa sổ này chạy (dừng bằng Ctrl+C hoặc `docker stop carepulse-pharm`). Không có GPU thì bỏ `--gpus all`.
Volume `carepulse_hf_cache` giữ model đã tải; đừng xoá để khỏi tải lại 4,5 GB.

Mở http://127.0.0.1:8001/api/v1/pharmacist/chat/status. Lần đầu mất vài phút vì tải và nạp model. Cần thấy
`"status": "ok"`, `"llm": true` và `chunks` lớn hơn 0.

### 5. Chạy giao diện

Mở cửa sổ dòng lệnh khác:

```bash
cd frontend
npm ci
```

Rồi chạy (Vite không đọc `.env`, phải đặt `VITE_AGENT_URL` trong shell và dùng `127.0.0.1`):

```bash
# PowerShell
$env:VITE_AGENT_URL = 'http://127.0.0.1:8001'; npm run dev
# bash
VITE_AGENT_URL=http://127.0.0.1:8001 npm run dev
```

### 6. Thử một ca

Mở http://localhost:5173, chọn vai **"Dược sĩ lâm sàng · Thẩm định an toàn"**, không gắn ca. Dán y lệnh, xuống dòng bằng
Shift+Enter, dòng cuối là câu hỏi (y lệnh tối đa 8.000 ký tự, câu hỏi 2.000). Ca thử (hư cấu):

```text
Moxifloxacin 400 mg uống 1 viên/ngày
Amiodarone 200 mg uống 1 viên/ngày
Hai thuốc này dùng chung được không?
```

Kết quả đúng: phần tra bảng báo cặp moxifloxacin + amiodarone chống chỉ định theo QĐ 5948, câu trả lời có trích nguồn.

### Sự cố thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `failed to connect to the docker API` | Docker Desktop chưa bật |
| `could not select device driver "" with capabilities: [[gpu]]` | Docker chưa dùng được GPU (xem mục 0), hoặc bỏ `--gpus all` để chạy CPU |
| Giao diện báo lỗi HTTP 500 ngay khi gửi | `VITE_AGENT_URL` chưa đặt hoặc đang là `localhost`: đặt `http://127.0.0.1:8001` rồi chạy lại `npm run dev` |
| `/status` trả `degraded`, `reason` là `ModuleNotFoundError` | đang chạy image khác (ví dụ `docker compose`): dùng `carepulse-pharmacist:py3.12` |
| `/status` trả `degraded`, `reason` là `RuntimeError` | thường do một tiến trình khác đang mở `qdrant_local` (mỗi lúc chỉ một): `docker ps`, dừng container backend cũ |
| `/status` trả `degraded` với lý do khác, hoặc `chunks` bằng 0 | thiếu dữ liệu hoặc giải nén sai chỗ (bước 1), hoặc `.env` đặt `QDRANT_URL` |
| `"llm": false` | `.env` chưa có khoá, sai tên biến, hoặc có ghi chú cuối dòng (bước 2) |
| `CUDA out of memory` | container khác đang dùng GPU: dừng nó, chỉ chạy một backend có model |
| Câu hỏi đầu tiên rất lâu | đang tải hoặc nạp model lần đầu, chờ |

### Tham khảo cho người bảo trì

Biến môi trường khác của module (giữ mặc định nếu không có lý do):

| Biến | Ý nghĩa |
|---|---|
| `QDRANT_PATH`, `QDRANT_COLLECTION` | thư mục vector cục bộ; tên collection (mặc định `knowledge_v1`) |
| `PHARMACIST_DATA_DIR` | thư mục dữ liệu (mặc định `data/pharmacist`) |
| `LLM_MODEL` | model trong danh sách `models` của nhà cung cấp trong `config/llm.yaml`; để trống thì dùng `default_model`, ngoài danh sách thì không gọi LLM |
| `EMBEDDING_MODEL`, `RERANK_MODEL` | mặc định `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`; đổi thì phải embed lại toàn bộ kho |
| `RAG_FAKE=1` | embedding giả, không reranker: chỉ để kiểm thử, không bật khi chạy thật |

Biến môi trường thật luôn thắng file `.env`; sửa `.env` thì khởi động lại backend. Nhà cung cấp, model và base_url
được duyệt chỉ nằm trong `config/llm.yaml` (dùng chung cho dược sĩ và điều dưỡng), không tự chuyển model khác khi lỗi. Không cài FlagEmbedding thì backend tự
rơi về tìm theo từ khoá trên `gold/chunks.jsonl` (`store.GoldJsonlClient`, kém chính xác hơn).

Chạy không dùng Docker (Linux, macOS có `uv`): `uv sync --all-extras` rồi `make api` (cổng 8000), giao diện chạy
`npm run dev` không cần `VITE_AGENT_URL`. Trên Windows, Smart App Control có thể chặn DLL của torch trong venv, nên
dùng Docker.

Tự dựng lại dữ liệu từ nguồn (trong Docker thì thay `uv run python` bằng
`docker run --rm --gpus all -v "${PWD}:/app" -v carepulse_hf_cache:/hf carepulse-pharmacist:py3.12 python`):

```bash
uv run python -m core.clinical_domains.pharmacy.rag.ingest.fetch      # tải openFDA, NCBI, PDF Bộ Y tế; dựng bảng Clcr, DDInter
uv run python -m core.clinical_domains.pharmacy.rag.ingest.chunking   # cắt chunk -> data/pharmacist/gold/chunks.jsonl
uv run python -m core.clinical_domains.pharmacy.rag.ingest.index      # embed và nạp Qdrant (chỉ chunk mới)
uv run python -m core.clinical_domains.pharmacy.rag.ingest.evaluate   # Recall@6 trên bộ câu hỏi mẫu
```

Dừng backend trước khi chạy `ingest.index` (mỗi lúc chỉ một tiến trình mở được `qdrant_local`). Hai bảng không tải
tự động được, phải đặt tệp gốc vào `data/pharmacist/bronze/docs/` trước khi chạy `fetch`: bản chuyển chữ Datalab
`datalab-convert-VanBanGoc_548898.json` (BHYT) và bản Word `qd_5948_2021_tuong_tac_ccd.docx` (QĐ 5948). Xem
`rag/bhyt.py` và `rag/contraindicated.py`.

## Kiểm thử

```bash
uv run pytest tests/clinical/pharmacy -q
# hoặc trong Docker (toàn bộ test, chặn mạng)
docker run --rm --network none -v "${PWD}:/app" carepulse-pharmacist:py3.12 python -m pytest tests -q -p no:cacheprovider
```

Các test dùng embedding giả và Qdrant trong bộ nhớ, không cần GPU, mạng hay dữ liệu thật. Test gọi endpoint thật
phải thay `engine.get_engine` (xem `tests/e2e/test_golden_flow.py`): máy có `data/pharmacist` và `.env` sẽ nạp
BGE-M3 thật và gửi câu hỏi ra LLM. `--network none` khi chạy Docker là lớp chặn thêm. Chưa cài nhóm
`[pharmacist]` thì cả thư mục tự bỏ qua.

## Việc còn chờ

- Dược sĩ rà: danh mục BHYT (44 dòng cột hạng bệnh viện), bảng liều theo Clcr, bảng QĐ 5948 (dựng từ bản Word gõ lại).
- Câu hỏi thật của dược sĩ để đo lại truy xuất (bộ hiện có gồm 22 câu tự soạn).
- Mentor xác nhận việc gửi dữ liệu hư cấu ra NVIDIA NIM.
