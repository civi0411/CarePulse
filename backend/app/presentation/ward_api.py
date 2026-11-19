"""Backward-compatibility facade for ward API router.

Tất cả logic đã được chuyển chuẩn hóa sang backend/app/presentation/api_v1/routers/ward_router.py.
File này giữ vai trò re-export để đảm bảo không làm gãy các import cũ.
"""
from backend.app.presentation.api_v1.routers.ward_router import (
    AddBody,
    ClassifyBody,
    ConfirmBody,
    EditBody,
    LineFields,
    NO_STORE,
    PlanBody,
    ReasonBody,
    ResolveBody,
    Role,
    RoleBody,
    TextBody,
    router,
)

__all__ = [
    "router",
    "Role",
    "RoleBody",
    "LineFields",
    "EditBody",
    "AddBody",
    "ReasonBody",
    "ConfirmBody",
    "TextBody",
    "PlanBody",
    "ResolveBody",
    "ClassifyBody",
    "NO_STORE",
]
