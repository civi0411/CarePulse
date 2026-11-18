# CarePulse · Hướng dẫn cho Claude Code

Đọc **AGENTS.md** trước: 7 bất biến an toàn và các việc agent tuyệt đối không được làm. File này chỉ bổ sung cách làm việc.

## Hiện trạng
- **UX/UI v1** = một chatbox Trợ lý điều dưỡng (điểm chung CarePulse × gp1): tra cứu quy trình có nguồn (Module 1),
  gợi ý kế hoạch chăm sóc NANDA-I · NOC · NIC (Module 2). Module 3 (kiểm tra y lệnh) **tắt** tới khi Khoa Dược duyệt tiêu chí.
- Tri thức đọc thẳng từ `knowledge/nurse/cp03_database/` (dữ liệu giả lập CP03, CHƯA DUYỆT). Không có LLM: trả lời trích nguyên văn.

## Cấu trúc chính
| Đường dẫn | Nội dung |
|---|---|
| `core/ward/` | Chức năng theo ca (PRD F2–F7) gọi từ chatbox khi gắn ngữ cảnh ca (`chat.py`): y lệnh nháp từ phác đồ, soát an toàn bằng luật, duyệt ba vai, kế hoạch điều dưỡng, phiếu chăm sóc 09/BV-01, xuất FHIR |
| `backend/app/presentation/ward_api.py` | API `/api/v1/ward/*` (vai gửi kèm request vì chưa có SSO; backend kiểm quyền theo vai) |
| `core/nurse_assistant/` | Agent chatbox: nạp CP03, tra cứu, kế hoạch chăm sóc, phân loại, chốt chặn đầu ra |
| `core/governance/pii_redactor.py` | Ẩn định danh (lớp 2, máy chủ). `scrub()` dùng cho chatbox |
| `backend/app/presentation/nurse_api.py` | API `/api/v1/nurse/*` (SSE theo AG-UI) |
| `frontend/` | Vite + React 19 + Tailwind 4 + assistant-ui. Phong cách "Ca trực ban ngày" từ gp1 |
| `tests/test_nurse_assistant.py` | Test chatbox (gồm bộ câu hỏi chuẩn CP03 ≥ 90%) |
| `tests/test_ward.py` | Test luồng theo người bệnh: không tự duyệt, chặn CRITICAL, đặt lại xác nhận, ORDER_REQUIRED, sự kiện không chứa văn bản |

## Lệnh
```bash
make api        # backend FastAPI cổng 8000
make fe-dev     # frontend http://localhost:5173 (proxy /api → 8000)
make test       # pytest
make hooks      # bật pre-commit quét bí mật + PHI (một lần mỗi máy)
python scripts/security/scan_repo.py   # quét toàn repo
```

## Harness (đã cài)
- `.claude/hooks/phi_guard.py`: chặn Write/Edit có SĐT, CCCD, mã người bệnh, ngày sinh, họ tên sau "bệnh nhân". Miễn trừ `tests/`.
- `.claude/hooks/boundary_guard.py`: chặn sửa `core/contracts.py`, `knowledge/{doctor,pharmacist,nurse,shared_standards}/`,
  chặn UPDATE/DELETE trên Event Store, chặn `git --no-verify`. **Không tắt hook để lách.**
- `.githooks/pre-commit` + `.github/workflows/ci.yml`: quét bí mật/PHI, pytest, build frontend, npm audit.

## Quy ước
- Trả lời và viết tài liệu bằng tiếng Việt; code, tên biến tiếng Anh. Windows console cp1252: script in tiếng Việt phải `reconfigure(encoding="utf-8")`.
- Mọi câu trả lời lâm sàng phải có nguồn (`source_id`); không có căn cứ → từ chối. Mã NANDA/ICD/LOINC chỉ lấy từ `knowledge/`.
- Không ghi câu hỏi gốc (chưa lọc) vào sự kiện, nhật ký, phản hồi. Event Store chỉ ghi thêm, payload chỉ chứa mã và số đếm.
- Frontend không lưu nội dung chat/kế hoạch vào localStorage/sessionStorage (chỉ lưu lựa chọn giao diện như ca đêm).
- Dữ liệu định danh bịa để kiểm thử bộ lọc chỉ đặt trong `tests/`.
- Đổi hành vi tra cứu/phân loại → chạy lại `pytest tests/test_nurse_assistant.py` (bộ câu hỏi chuẩn CP03).
