# Module dược sĩ (`core/pharmacist`)

Kho tri thức thuốc có nguồn (RAG) và chatbox giúp dược sĩ soát y lệnh. Chép từ `Vinmec_AI_assistant/AI_service`
(`app/shared/{rag,chat,llm,privacy}`) ngày 17/11/2026, đổi tên gói, giữ nguyên logic.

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

| Thư mục | Nội dung |
|---|---|
| `rag/` | bảng thuốc, embedding, Qdrant, truy xuất, các bảng tra (`contraindicated`, `interactions`, `renal`, `bhyt`) |
| `rag/ingest/` | tải nguồn, cắt chunk, nạp Qdrant, đo Recall |
| `chat/` | `assistant.ask`, soạn câu trả lời, câu căn cứ, router FastAPI |
| `llm/` | NVIDIA NIM (tạm thời) hoặc Claude |
| `privacy/` | khử định danh trước khi gọi LLM |
| `common/` | đọc biến môi trường, file `.env` |

Danh mục nguồn được phép và bộ câu hỏi mẫu: `knowledge/pharmacist/chatbox/`.

## Endpoint (gắn trong `backend/app/presentation/main.py`)

- `GET /api/v1/pharmacist/chat/status`: kho tri thức và LLM có sẵn sàng không (không trả khoá).
- `POST /api/v1/pharmacist/chat/ask` `{question, order}`: kết quả tra bảng (`contraindications`, `interactions`,
  `renal`, `bhyt`), các đoạn nguồn (`passages`), câu trả lời (`answer`), nguồn đã trích (`sources`, kèm câu căn cứ),
  số liệu chưa khớp nguồn (`unverified`).

## Bất biến CarePulse (AGENTS.md)

- **3, nguồn:** chỉ trả lời từ đoạn đánh số; số nguồn không tồn tại thì bỏ câu trả lời (`ok=false`); không có nguồn
  thì trả "không tìm thấy nguồn". Mã nguồn nằm trong `knowledge/pharmacist/chatbox/sources.yaml`.
- **4, định danh:** `pii_redactor` của CarePulse chạy ngay khi request vào. Trước khi gọi LLM, `privacy/redact`
  che thêm tên sau danh xưng, mã visit, ngày, và gộp tuổi, cân nặng thành khoảng. Không lưu hội thoại;
  log chỉ ghi loại lỗi.
- **7, Safe Mode:** thiếu thư viện, dữ liệu hay Qdrant thì `status` trả `degraded`, `ask` trả 503; backend vẫn chạy.
- Kiểm tra an toàn thuốc dùng luật cố định. LLM chỉ diễn đạt lại kết quả tra bảng, không tự suy ra liều.

## Cài và dựng dữ liệu

```bash
uv sync --all-extras          # nhóm [pharmacist]: qdrant-client, FlagEmbedding (torch), pymupdf, lxml, anthropic
```

Dữ liệu nằm ở `data/pharmacist/` (đổi bằng `PHARMACIST_DATA_DIR`), **không commit**: DDInter chỉ cho dùng
phi thương mại, còn danh mục BHYT là văn bản quét. Dựng theo thứ tự:

```bash
uv run python -m core.pharmacist.rag.ingest.fetch        # tải openFDA, NCBI, PDF Bộ Y tế; dựng bảng Clcr, DDInter
uv run python -m core.pharmacist.rag.ingest.chunking     # cắt chunk -> data/pharmacist/gold/chunks.jsonl
uv run python -m core.pharmacist.rag.ingest.index        # embed và nạp Qdrant (chỉ chunk mới)
uv run python -m core.pharmacist.rag.ingest.evaluate     # Recall@6 trên bộ câu hỏi mẫu
```

Hai bảng không tải tự động được, phải đặt tệp gốc vào `data/pharmacist/bronze/docs/` trước khi chạy `fetch`:

- BHYT: bản chuyển chữ Datalab `datalab-convert-VanBanGoc_548898.json`;
- QĐ 5948: bản Word `qd_5948_2021_tuong_tac_ccd.docx`.

Xem `rag/bhyt.py` và `rag/contraindicated.py`.

Biến môi trường chính (file `.env` ở gốc repo):

| Biến | Ý nghĩa |
|---|---|
| `QDRANT_URL` | Qdrant server. Hiện dùng chung Qdrant của Vinmec AI_service: `http://localhost:6333` (backend trong Docker: `http://host.docker.internal:6333`), collection `knowledge_v1`. Để trống thì dùng file cục bộ `data/pharmacist/qdrant_local` |
| `NVIDIA_API_KEY` hoặc `LLM_API_KEY` | khoá LLM; không có thì chatbox chỉ trả đoạn nguồn, không gọi LLM |
| `LLM_PROVIDER`, `LLM_MODEL` | `nim` hoặc `anthropic`; tên model |
| `PHARMACIST_DATA_DIR` | thư mục dữ liệu |

BGE-M3 và reranker cần khoảng 4 GB VRAM. Lần gọi đầu tiên sẽ tải model (khoảng 4,5 GB).

## Kiểm thử

```bash
uv run pytest tests/pharmacist -q
```

Các test dùng embedding giả và Qdrant trong bộ nhớ, không cần GPU, mạng hay dữ liệu thật. Chưa cài nhóm
`[pharmacist]` thì cả thư mục tự bỏ qua.

## Việc còn chờ

- Dược sĩ rà: danh mục BHYT (44 dòng cột hạng bệnh viện), bảng liều theo Clcr, bảng QĐ 5948 (dựng từ bản Word gõ lại).
- Câu hỏi thật của dược sĩ để đo lại truy xuất (bộ hiện có gồm 22 câu tự soạn).
- Mentor xác nhận việc gửi dữ liệu hư cấu ra NVIDIA NIM.
