"""Xác thực người gọi API: đọc token Bearer, xác minh qua cổng IdentityVerifier, trả Principal.

Vai của người thao tác chỉ lấy từ token đã ký, không bao giờ lấy từ body hay query.
"""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.domain.ports import InvalidCredentials, Principal
from core.infrastructure.governance.identity import HmacTokenVerifier

_bearer = HTTPBearer(auto_error=False)


def current_principal(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Principal:
    if credentials is None:
        raise HTTPException(401, "Cần đăng nhập", headers={"WWW-Authenticate": "Bearer"})
    try:
        return HmacTokenVerifier.from_env().verify(credentials.credentials)
    except InvalidCredentials as e:
        raise HTTPException(401, str(e), headers={"WWW-Authenticate": "Bearer"}) from e


def optional_principal(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Principal | None:
    """Như current_principal nhưng cho phép gọi không token (None). Token có mà sai vẫn bị từ chối 401."""
    return None if credentials is None else current_principal(credentials)
