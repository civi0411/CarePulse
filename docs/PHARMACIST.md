# Module dược sĩ (`core/clinical_domains/pharmacy`)

Kho tri thức thuốc có nguồn (RAG) và chatbox giúp dược sĩ soát y lệnh. Chép từ `Vinmec_AI_assistant/AI_service`
(`app/shared/{rag,chat,llm,privacy}`) ngày 17/11/2026, đổi tên gói, giữ nguyên logic. Ngày 18/11/2026 chuyển từ
`core/pharmacist` sang đây theo cấu trúc Clean Architecture của nhóm (test kiến trúc cấm import `core.pharmacist`).

## Làm gì

Dược sĩ dán y lệnh (tuỳ chọn) và hỏi. Mỗi lượt gọi tuần tự, không dùng tool calling:

1. Nhận diện thuốc (luật: tên hoạt chất, biệt dược).
2. Tra bảng bằng luật cố định, không qua LLM:
   - tương tác chống chỉ định QĐ 5948/QĐ-BYT (633 cặp);
   - DDInter 2.0 (mức độ tương tác);
   - liều theo Clcr (Phụ lục 1, QĐ 2147);
   - danh mục BHYT (Phụ lục I, TT 20/2022).
3. Truy xuất: BGE-M3 dense + sparse trên Qdrant, gộp RRF, rerank bằng bge-reranker-v2-m3.
4. LLM viết câu trả lời chỉ từ các đoạn nguồn đã đánh số.
5. Kiểm trích dẫn và con số bằng luật cố định; tìm câu căn cứ, tạo link tô sáng câu đó trên trang gốc.

| Thư mục trong `core/clinical_domains/pharmacy/` | Nội dung |
|---|---|
| `rag/` | bảng thuốc, embedding, Qdrant, truy xuất, các bảng tra (`contraindicated`, `interactions`, `renal`, `bhyt`) |
| `rag/ingest/` | tải nguồn, cắt chunk, nạp Qdrant, đo Recall |
| `chat/` | `assistant.ask`, soạn câu trả lời, câu căn cứ |
| `common/` | đọc biến môi trường, file `.env`; `ROOT` dò ngược tới thư mục có `pyproject.toml` |

Nằm ngoài `core/clinical_domains/pharmacy/` sau khi chuyển:

| Đường dẫn | Nội dung |
|---|---|
| `core/infrastructure/llm/client.py` | gọi LLM: NVIDIA NIM (tạm thời) hoặc Claude |
| `core/infrastructure/governance/pii_redactor.py` | `redact_clinical_text`: khử định danh trước khi gọi LLM (thay `privacy/redact` cũ) |
| `backend/app/presentation/api_v1/routers/pharmacist_router.py` | router FastAPI |

`safety_grid.py` ở gốc `core/clinical_domains/pharmacy/` cung cấp phanh an toàn YAML/KG. Luồng chung `POST /api/v1/chat` (vai `pharmacist`) dùng `PharmacistConsultantAgent` kết hợp cả `safety_grid.py` và `PharmacistAssistant.review_tables()` (tra 4 bảng `rag/`).

Danh mục nguồn được phép và bộ câu hỏi mẫu: `knowledge/pharmacist/chatbox/`.

## Endpoint (`pharmacist_router.py`, đăng ký trong `api_v1/routers/__init__.py`)

- `GET /api/v1/pharmacist/chat/status`: kho tri thức và LLM có sẵn sàng không (không trả khoá).
- `POST /api/v1/pharmacist/chat/ask` `{question, order}`: kết quả tra bảng (`contraindications`, `interactions`,
  `renal`, `bhyt`), các đoạn nguồn (`passages`), câu trả lời (`answer`), nguồn đã trích (`sources`, kèm câu căn cứ),
  số liệu chưa khớp nguồn (`unverified`).

## Bất biến CarePulse (AGENTS.md)

- **3, nguồn:** chỉ trả lời từ đoạn đánh số; số nguồn không tồn tại thì bỏ câu trả lời (`ok=false`); không có nguồn
  thì trả "không tìm thấy nguồn". Mã nguồn nằm trong `knowledge/pharmacist/chatbox/sources.yaml`.
- **4, định danh:** `pii_redactor` của CarePulse chạy ngay khi request vào. Trước khi gọi LLM,
  `pii_redactor.redact_clinical_text` che thêm tên sau danh xưng, mã visit, ngày, và gộp tuổi, cân nặng thành khoảng. Không lưu hội thoại;
  log chỉ ghi loại lỗi.
  `chat/answer.py` gọi thẳng `core/infrastructure/llm/client.generate_text`, chưa qua `llm_gateway` (quy tắc 6,
  `docs/AGENT_RULEBOOK.md`), vì gateway hiện gọi sai chữ ký `client.generate` nên luôn trả "[Safe Mode Fallback]",
  che định danh cả đoạn nguồn (đổi "dưới 12 tuổi" thành "dưới 10-14 tuổi", "60 kg" thành "60-65 kg") và chỉ trả chuỗi,
  mất `stop` dùng để bắt LLM từ chối. Chuyển sang gateway khi gateway chỉ che văn bản người dùng và trả kèm `stop`.
- **7, Safe Mode:** thiếu thư viện, dữ liệu hay Qdrant thì `status` trả `degraded`, `ask` trả 503; backend vẫn chạy.
- Kiểm tra an toàn thuốc dùng luật cố định. LLM chỉ diễn đạt lại kết quả tra bảng, không tự suy ra liều.

## Cài và dựng dữ liệu

```bash
uv sync --all-extras          # nhóm [pharmacist]: qdrant-client, FlagEmbedding (torch), pymupdf, lxml, anthropic
```

Dữ liệu nằm ở `data/pharmacist/` (đổi bằng `PHARMACIST_DATA_DIR`), **không commit**: DDInter chỉ cho dùng
phi thương mại, còn danh mục BHYT là văn bản quét. Dựng theo thứ tự:

```bash
uv run python -m core.clinical_domains.pharmacy.rag.ingest.fetch      # tải openFDA, NCBI, PDF Bộ Y tế; dựng bảng Clcr, DDInter
uv run python -m core.clinical_domains.pharmacy.rag.ingest.chunking   # cắt chunk -> data/pharmacist/gold/chunks.jsonl
uv run python -m core.clinical_domains.pharmacy.rag.ingest.index      # embed và nạp Qdrant (chỉ chunk mới)
uv run python -m core.clinical_domains.pharmacy.rag.ingest.evaluate   # Recall@6 trên bộ câu hỏi mẫu
```

Hai bảng không tải tự động được, phải đặt tệp gốc vào `data/pharmacist/bronze/docs/` trước khi chạy `fetch`:

- BHYT: bản chuyển chữ Datalab `datalab-convert-VanBanGoc_548898.json`;
- QĐ 5948: bản Word `qd_5948_2021_tuong_tac_ccd.docx`.

Xem `core/clinical_domains/pharmacy/rag/bhyt.py` và `core/clinical_domains/pharmacy/rag/contraindicated.py`.

Biến môi trường chính (file `.env` ở gốc repo):

| Biến | Ý nghĩa |
|---|---|
| `QDRANT_URL` | Qdrant server. **Để trống** (mặc định) thì dùng chế độ file cục bộ `data/pharmacist/qdrant_local`, không cần container; mỗi lúc chỉ một tiến trình mở được, nên dừng backend trước khi chạy `ingest.index` |
| `QDRANT_PATH`, `QDRANT_COLLECTION` | thư mục file cục bộ; tên collection (mặc định `knowledge_v1`) |
| `LLM_PROVIDER` | **bắt buộc** để dùng LLM: tên nhà cung cấp trong danh sách duyệt `config/llm.yaml`. Để trống thì chatbox chỉ trả đoạn nguồn |
| `LLM_MODEL` | model trong danh sách `models` của nhà cung cấp đó (mặc định `default_model`); ngoài danh sách thì không gọi LLM |
| `LLM_API_KEY` hoặc biến trong `api_key_env` | khoá của nhà cung cấp đã chọn |

Danh sách nhà cung cấp, model và base_url được duyệt chỉ nằm trong `config/llm.yaml` (dùng chung cho dược sĩ và điều dưỡng). Không tự chuyển sang model khác khi lỗi, không đọc base_url từ biến môi trường, biến môi trường thật luôn thắng file `.env`.
| `PHARMACIST_DATA_DIR` | thư mục dữ liệu |

BGE-M3 và reranker cần khoảng 4 GB VRAM. Lần gọi đầu tiên sẽ tải model (khoảng 4,5 GB).

### Chạy bằng Docker (Python 3.12, GPU)

`docker/pharmacist.Dockerfile` dựng image chỉ gồm thư viện, cài đúng `uv.lock` với mọi nhóm tuỳ chọn (giống CI).
Code, dữ liệu và `.env` không nằm trong image: mount repo vào `/app`, module tự đọc `.env` ở gốc repo.

```bash
docker build -f docker/pharmacist.Dockerfile -t carepulse-pharmacist:py3.12 .
docker run --rm --network none -v "$PWD:/app" carepulse-pharmacist:py3.12 python -m pytest tests -q -p no:cacheprovider
docker run --rm --gpus all -p 127.0.0.1:8001:8000 -v "$PWD:/app" -v carepulse_hf_cache:/hf carepulse-pharmacist:py3.12
```

Giao diện: `cd frontend && VITE_AGENT_URL=http://127.0.0.1:8001 npm run dev`, chọn vai "Bác sĩ · kiểm định thuốc".

## Kiểm thử

```bash
uv run pytest tests/clinical/pharmacy -q
```

Các test dùng embedding giả và Qdrant trong bộ nhớ, không cần GPU, mạng hay dữ liệu thật. Test gọi endpoint thật
phải thay `engine.get_engine` (xem `tests/e2e/test_golden_flow.py`): máy có `data/pharmacist` và `.env` sẽ nạp
BGE-M3 thật và gửi câu hỏi ra LLM. `--network none` khi chạy Docker là lớp chặn thêm. Chưa cài nhóm
`[pharmacist]` thì cả thư mục tự bỏ qua.

## Việc còn chờ

- Dược sĩ rà: danh mục BHYT (44 dòng cột hạng bệnh viện), bảng liều theo Clcr, bảng QĐ 5948 (dựng từ bản Word gõ lại).
- Câu hỏi thật của dược sĩ để đo lại truy xuất (bộ hiện có gồm 22 câu tự soạn).
- Mentor xác nhận việc gửi dữ liệu hư cấu ra NVIDIA NIM.
