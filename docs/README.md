# Tài liệu Hệ thống CarePulse (Unified Documentation Suite)

Thư mục này là nguồn tài liệu chuẩn duy nhất cho kiến trúc, hợp đồng dữ liệu, quy tắc phát triển Agent và chính sách bảo mật của **CarePulse — Clinical AI Co-Pilot Ecosystem (System of Intelligence Overlay v4.1)**.

### 1. Kiến trúc Tổng thể & Tiêu chuẩn Nền tảng
| Tài liệu | Mục đích | Đối tượng đọc |
|---|---|---|
| [PRODUCT_SYSTEM_DESIGN.md](./PRODUCT_SYSTEM_DESIGN.md) | Kiến trúc đích OOP hợp nhất, bounded contexts, ports, hợp đồng Speech Intake và lộ trình di cư Voice vào Encounter | Product, Tech Lead, toàn bộ nhóm phát triển |
| [prd_vi.md](./prd_vi.md) | Tài liệu Yêu cầu Sản phẩm (PRD v5.0) đầy đủ | Product, Hội đồng Y khoa, Engineers |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Kiến trúc đích hợp nhất v4.1 (SOI Overlay, 4 bảng Thin AI Store, Canonical DTO, 3-Tier KG, Single-Source Safety Grid, 6 Typed LLM Tools & 4-Stage Verifier) | Tech Lead, Backend/AI Engineers, Hospital IT |
| [AI_REASONING_AND_PRODUCT_FLOW.md](./AI_REASONING_AND_PRODUCT_FLOW.md) | Tư duy sản phẩm (3 giây nắm ca, hiển thị EMR rõ ràng vs Zero-PHI cho AI), Knowledge Graph, Hybrid RAG/VectorDB, suy luận F0–F7 & Bayesian DDx, LLM Airlock | Toàn bộ team phát triển & kiểm định AI |
| [CONTRACTS.md](./CONTRACTS.md) | Hợp đồng dữ liệu liên vai (Bác sĩ – Dược sĩ – Điều dưỡng) và các Domain Models chuẩn | Fullstack & Core Engineers |
| [PRIVACY.md](./PRIVACY.md) | Chính sách bảo mật thông tin bệnh nhân (PHI), Airlock khử định danh và cơ chế TTL/Purge | Toàn bộ đội ngũ, Compliance |
| [AGENT_RULEBOOK.md](./AGENT_RULEBOOK.md) | Quy tắc bất biến khi xây dựng Clinical Agents, Pipeline Interceptors và kiểm chứng tiền định | AI Engineers, Contributors |
| [prd_vi.md](./prd_vi.md) | Tài liệu yêu cầu sản phẩm nền tảng và phụ lục tiến hóa v4.1 | Product & Clinical Advisors |

### 2. Bộ Ba Đặc tả Phân hệ Lâm sàng (Tri-Role Clinical Subsystems)
CarePulse đồng hành cùng 3 vai trò chuyên môn bình đẳng tại bệnh viện:

| Phân hệ Lâm sàng | Tài liệu Đặc tả | Chức năng Kỹ thuật & Lâm sàng Trọng tâm |
|---|---|---|
| **Bác sĩ Điều trị** | [DOCTOR.md](./DOCTOR.md) | Phân tầng CURB-65/PSI, Chẩn đoán phân biệt 8 bước, CPOE y lệnh nháp, Kháng sinh đồ WISCA, Theo dõi $\Delta\text{Lab}$, Xuống thang IV-to-PO, Bệnh án xuất viện Mẫu 01/BV-BYT, Duyệt Gates (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) |
| **Dược sĩ Lâm sàng** | [PHARMACIST.md](./PHARMACIST.md) | Lưới An toàn Thuốc Tiền định Duy nhất (`safety_grid.py`), DDI 2 tầng (320k cặp DDInter + QĐ 5948), Chỉnh liều eGFR (46 thuốc QĐ 2147), Phả hệ dị ứng chuỗi R1, Tương kỵ IV Y-site, BHYT TT 20/2022, Tư vấn RAG Hybrid, Đồng thuận duyệt `GATE_4` |
| **Điều dưỡng Viên** | [NURSE.md](./NURSE.md) | Giám sát Quy tắc 5 Đúng, Phân rã y lệnh thành Lịch tiêm truyền 24h (MAR), Đánh giá dung nạp đường uống `oral_tolerance` & vi phân tầng micro-triage, Kế hoạch chăm sóc NANDA-I/NIC/NOC, Soạn thảo Phiếu chăm sóc Mẫu 09/BV-01 qua CP03 Hybrid RAG, Duyệt `GATE_4` & `GATE_6` |

---
> Xem thêm sổ tay định vị nhanh codebase tại [AGENTS.md](../AGENTS.md) ở thư mục gốc.


