# Phân hệ Dược lâm sàng (`core/clinical_domains/pharmacy/`)

Phân hệ Dược lâm sàng cung cấp **Phanh An toàn Tiền định (`DeterministicSafetyGrid`)**, **Trợ lý Dược sĩ Hướng đối tượng (`PharmacistAssistant`)**, và **Kho Tri thức Dược có nguồn (`RAG + Lookup Tables`)** được bọc vào giao diện chuẩn `ClinicalAgent` thông qua **`PharmacistConsultantAgent`** (`core/agents/clinical/pharmacist_consultant.py`).

---

## 1. Kiến trúc OOP & Hệ thống Đa tác nhân (Agent System Design)

```text
core/
├── agents/clinical/
│   └── pharmacist_consultant.py     # PharmacistConsultantAgent(ClinicalAgent)
├── clinical_domains/pharmacy/
│   ├── safety_grid.py               # DeterministicSafetyGrid (KG/YAML DDI, eGFR, Dị ứng chéo)
│   ├── chat/
│   │   ├── assistant.py             # PharmacistAssistant (OOP Service: review_tables + ask)
│   │   ├── answer.py                # Soạn câu trả lời có trích dẫn & hậu kiểm số liệu
│   │   └── evidence.py              # Trích câu căn cứ & tạo Text Fragment URL
│   ├── rag/
│   │   ├── config.py                # Cấu hình đường dẫn gốc ROOT, DATA, QDRANT_PATH
│   │   ├── drugs.py                 # Danh mục 53 hoạt chất, biệt dược, thành phần phối hợp
│   │   ├── contraindicated.py       # Bảng tra 633 cặp chống chỉ định QĐ 5948/QĐ-BYT
│   │   ├── interactions.py          # Bảng tra 320.470 cặp tương tác DDInter 2.0 (SQLite)
│   │   ├── renal.py                 # Bảng tra 46 dòng chỉnh liều Clcr QĐ 2147/QĐ-BYT
│   │   ├── bhyt.py                  # Bảng tra 1.037 hoạt chất BHYT TT 20/2022/TT-BYT
│   │   ├── engine.py                # Singleton Engine quản lý BGE-M3, Reranker & Qdrant
│   │   └── ingest/                  # Pipeline ETL: fetch -> chunking -> index -> evaluate
│   └── common/
│       └── env.py                   # Trình đọc biến môi trường chuẩn hóa
└── infrastructure/
    ├── governance/pii_redactor.py   # Động cơ khử định danh Zero-PHI hợp nhất
    └── llm/client.py                # Cổng kết nối LLM (NVIDIA NIM / Claude)
```

---

## 2. Quy trình Xử lý Tuần tự & Các Bất biến An toàn

Mỗi lượt hỏi đáp hoặc soát y lệnh chạy tuần tự qua 5 bước kiểm soát:

1. **Khử định danh Zero-PHI (Bất biến số 4):** `pii_redactor` ẩn danh họ tên, mã visit, SĐT, CCCD, ngày tháng và khái quát hóa tuổi/cân nặng thành khoảng trước khi xử lý.
2. **Nhận diện hoạt chất (`rag/drugs.py`):** Ánh xạ tên thương mại, biệt dược và cách viết tiếng Việt sang khóa hoạt chất chuẩn.
3. **Tra bảng Luật cố định (`PharmacistAssistant.review_tables` - 100% không qua LLM):**
   - **QĐ 5948/QĐ-BYT (`qd5948_ccd.json`):** 633 cặp tương tác thuốc chống chỉ định bắt buộc kèm cơ chế, hậu quả, xử trí (`S-BYT-5948-2021`).
   - **DDInter 2.0 (`ddinter.sqlite`):** 320.470 cặp tương tác phân tầng Major / Moderate / Minor (`S-DDINTER`).
   - **Phụ lục 1 QĐ 2147/QĐ-BYT (`renal_dosing.json`):** 46 dòng liều kháng sinh theo ngưỡng độ thanh thải Creatinin Clcr (`S-BYT-2147-2026`).
   - **Phụ lục I TT 20/2022/TT-BYT (`bhyt_tt20_2022.json`):** 1.037 hoạt chất trong danh mục BHYT theo 4 hạng bệnh viện (`S-BYT-TT20-2022`).
4. **Truy xuất Lai (Hybrid Retrieval & Rerank):** Kết hợp BGE-M3 dense + sparse trên Qdrant cục bộ (`data/pharmacist/qdrant_local/`, 3.126 chunks), hợp nhất RRF và xếp hạng lại bằng `bge-reranker-v2-m3`.
5. **Soạn câu trả lời & Hậu kiểm Trích dẫn (Bất biến số 3):** LLM chỉ được phép tổng hợp từ các nguồn đánh số `[1], [2]...` khớp `knowledge/pharmacist/chatbox/sources.yaml`. Mọi con số liều lượng hoặc mã nguồn không khớp đều bị gắn cờ hoặc từ chối.

---

## 3. Phân tách Dữ liệu Runtime (`data/pharmacist/`)

Thư mục `data/pharmacist/` (136 MB) được cấu hình trong `.gitignore` (không commit vào Git do chứa dữ liệu phi thương mại DDInter CC BY-NC-SA 4.0 và văn bản quét):

- `data/pharmacist/bronze/` (56 MB): Nhãn thuốc gốc openFDA (53 tệp), LactMed (52 tệp), LiverTox (39 tệp), 8 tệp CSV DDInter và văn bản PDF/DOCX của Bộ Y tế.
- `data/pharmacist/gold/chunks.jsonl` (8,7 MB): 3.126 chunks đã cắt chuẩn hóa thuộc 146 mã nguồn.
- `data/pharmacist/lookup/` (32 MB): `ddinter.sqlite`, `qd5948_ccd.json`, `renal_dosing.json`, `bhyt_tt20_2022.json`.
- `data/pharmacist/qdrant_local/` (41 MB): Kho vector Qdrant chế độ tệp cục bộ (`collection: knowledge_v1`).

### Tái tạo dữ liệu từ đầu (ETL Pipeline)

```bash
uv run python -m core.clinical_domains.pharmacy.rag.ingest.fetch      # Tải nguồn & dựng bảng lookup/
uv run python -m core.clinical_domains.pharmacy.rag.ingest.chunking   # Cắt chunk -> gold/chunks.jsonl
uv run python -m core.clinical_domains.pharmacy.rag.ingest.index      # Embed & nạp qdrant_local/
uv run python -m core.clinical_domains.pharmacy.rag.ingest.evaluate   # Đo Recall@6 trên golden_set.jsonl
```

---

## 4. Vận hành với Docker GPU & Kiểm thử

### Chạy bằng Docker (`docker/pharmacist.Dockerfile`)

```bash
docker build -f docker/pharmacist.Dockerfile -t carepulse-pharmacist:py3.12 .
docker run --rm --gpus all -p 127.0.0.1:8001:8000 -v "$PWD:/app" -v carepulse_hf_cache:/hf carepulse-pharmacist:py3.12
```

### Chạy Kiểm thử Tự động (64 bài test chuyên biệt, không cần GPU)

```bash
uv run pytest tests/clinical/pharmacy/ -v
```
