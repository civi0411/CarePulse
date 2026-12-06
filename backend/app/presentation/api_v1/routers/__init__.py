"""Presentation API v1 routers package."""
from fastapi import FastAPI

from backend.app.presentation.api_v1.chat_api import router as chat_router
from backend.app.presentation.api_v1.routers.care_plans_router import router as care_plans_router
from backend.app.presentation.api_v1.routers.collab_router import router as collab_router
from backend.app.presentation.api_v1.routers.encounters_router import router as encounters_router
from backend.app.presentation.api_v1.routers.events_router import (
    router as events_router,
    system_router,
)
from backend.app.presentation.api_v1.routers.kg_router import router as kg_router
from backend.app.presentation.api_v1.routers.nlp_router import router as nlp_router
from backend.app.presentation.api_v1.routers.nurse_router import router as nurse_router
from backend.app.presentation.api_v1.routers.pharmacist_router import (
    exceptions_router as pharmacist_exceptions_router,
    router as pharmacist_router,
)
from backend.app.presentation.api_v1.routers.safety_router import router as safety_router
from backend.app.presentation.api_v1.routers.speech_intake_router import router as speech_intake_router
from backend.app.presentation.api_v1.routers.ward_router import router as ward_router
from backend.app.presentation.api_v1.routers.workflow_router import router as workflow_router


OPENAPI_TAGS = [
    {
        "name": "1. Bệnh phòng & Y lệnh (Làn 1)",
        "description": "Luồng Làn 1 Bệnh phòng Artifact-First (< 200ms): Hồ sơ ca bệnh, 5 Block CLS, Y lệnh 2 làn, Lịch MAR 24h, Sinh hiệu tại giường, Cấp cứu khẩn (STAT) và Kill Switch.",
    },
    {
        "name": "2. An toàn Thuốc & Hậu kiểm Dược",
        "description": "Phanh an toàn thuốc tiền định 6 lớp (QĐ 5948/QĐ-BYT, DDInter 2.0, chỉnh liều eGFR/CrCl QĐ 2147, dị ứng R1/SCAR, tương kỵ IV, thai kỳ & suy gan), HL7 CDS Hooks 2.0 và Hàng đợi Ngoại lệ Dược sĩ (NĐ 131).",
    },
    {
        "name": "3. Điều dưỡng & Kế hoạch Chăm sóc",
        "description": "Cây quy trình CP03 (NANDA-I / NIC / NOC), phân quyền điều dưỡng tự chủ vs y lệnh bác sĩ, và soạn Phiếu chăm sóc Mẫu 37/BV2 – 38/BV2 (Thông tư 32/2023/TT-BYT).",
    },
    {
        "name": "4. Trợ lý AI Đa vai trò (Làn 2)",
        "description": "Ngăn tra cứu phụ chỉ-đọc ở Làn 2 (Zero-PHI Airlock): Hỗ trợ Bác sĩ (GraphRAG theo ca bệnh), Dược sĩ (QĐ 5948, DDInter, QĐ 2147, BHYT TT 37/2024) và Điều dưỡng (SOP CP03).",
    },
    {
        "name": "5. Đồ thị Tri thức & NLP Lâm sàng",
        "description": "Truy vấn Clinical Knowledge Graph (Anomaly-Pruned Subgraph <= 25 cạnh), chuẩn hóa biệt dược ATC và bóc tách triệu chứng phủ định (Medical NegEx) / mã ICD-10.",
    },
    {
        "name": "6. Ca bệnh EMR & Cổng Kiểm soát Con người",
        "description": "Quản lý đợt khám EMR/FHIR R4, điều phối 5 giai đoạn lâm sàng, phê duyệt 4 Cổng Kiểm soát Con người (GATE_3/4/6/5) và Reset Policy khi sửa y lệnh.",
    },
    {
        "name": "7. Kiểm toán, Kiến trúc & Hỗ trợ Đặc biệt",
        "description": "Append-Only Event Store phục vụ kiểm thảo & thanh tra y tế, trạng thái kiến trúc 6 Mặt phẳng và danh mục năng lực hỗ trợ lâm sàng đặc biệt.",
    },
    {
        "name": "8. Tiếp nhận Giọng nói (Speech Intake)",
        "description": "Luồng Voice-to-Text ngoại trú: nhận dạng giọng nói / ca mẫu MOCK_*, trích xuất 53 trường có bằng chứng, gợi ý điều trị & soi an toàn Làn 1 (ClinLoop).",
    },
]


def register_routers(app: FastAPI) -> None:
    """Đăng ký router theo đúng 3 tầng sản phẩm v1.0 (Product Core -> Copilot Drawer phụ -> Headless Engines)."""
    # 1. PRODUCT CORE (Làn 1 Bệnh phòng Artifact-First, Hàng đợi Dược sĩ NĐ 131, Phiếu CS, Safety & Audit)
    for r in (
        ward_router,
        pharmacist_exceptions_router,
        care_plans_router,
        safety_router,
        collab_router,
        speech_intake_router,
        events_router,
        system_router,
    ):
        app.include_router(r)

    # 2. SECONDARY COPILOT DRAWER (Ngăn tra cứu phụ chỉ-đọc ở Làn 2 — không chặn Làn 1)
    for r in (
        chat_router,
        nurse_router,
        pharmacist_router,
    ):
        app.include_router(r)

    # 3. HEADLESS DOMAIN & DIAGNOSTIC SANDBOX ENGINES
    for r in (
        encounters_router,
        workflow_router,
        kg_router,
        nlp_router,
    ):
        app.include_router(r)


__all__ = [
    "OPENAPI_TAGS",
    "register_routers",
    "chat_router",
    "safety_router",
    "collab_router",
    "workflow_router",
    "encounters_router",
    "care_plans_router",
    "kg_router",
    "events_router",
    "nlp_router",
    "nurse_router",
    "pharmacist_router",
    "ward_router",
]
