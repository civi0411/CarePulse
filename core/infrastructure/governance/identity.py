"""Xác thực danh tính bằng token ký HMAC-SHA256 (adapter của cổng IdentityVerifier).

Token = base64url(JSON {sub, role, exp}) + "." + base64url(chữ ký). Khóa ký lấy từ biến môi trường
CAREPULSE_AUTH_SECRET; thiếu khóa thì từ chối mọi token (fail closed). Khi liên kết SSO, thay adapter này
bằng adapter đọc phiên SSO, không phải sửa nghiệp vụ.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

from core.domain.ports import IdentityVerifier, InvalidCredentials, Principal

SECRET_ENV = "CAREPULSE_AUTH_SECRET"
MIN_SECRET_BYTES = 32


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class HmacTokenVerifier(IdentityVerifier):
    def __init__(self, secret: bytes):
        if len(secret) < MIN_SECRET_BYTES:
            raise ValueError(f"Khóa ký token phải dài tối thiểu {MIN_SECRET_BYTES} byte")
        self._secret = secret

    @classmethod
    def from_env(cls) -> HmacTokenVerifier:
        secret = os.getenv(SECRET_ENV, "")
        if not secret:
            raise InvalidCredentials(f"Chưa cấu hình {SECRET_ENV}")
        return cls(secret.encode("utf-8"))

    def _sign(self, body: str) -> str:
        return _b64encode(hmac.new(self._secret, body.encode("utf-8"), hashlib.sha256).digest())

    def issue(self, principal: Principal, ttl_seconds: int) -> str:
        claims = {"sub": principal.user_id, "role": principal.role, "exp": int(time.time()) + ttl_seconds}
        body = _b64encode(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
        return f"{body}.{self._sign(body)}"

    def verify(self, token: str) -> Principal:
        body, _, signature = token.partition(".")
        if not body or not hmac.compare_digest(signature.encode("utf-8"), self._sign(body).encode("utf-8")):
            raise InvalidCredentials("Chữ ký token không hợp lệ")
        try:
            claims = json.loads(_b64decode(body))
            user_id, role, expires_at = str(claims["sub"]), str(claims["role"]), int(claims["exp"])
        except (ValueError, KeyError, TypeError) as e:
            raise InvalidCredentials("Nội dung token không hợp lệ") from e
        if expires_at < time.time():
            raise InvalidCredentials("Token đã hết hạn")
        if not user_id or not role:
            raise InvalidCredentials("Token thiếu danh tính")
        return Principal(user_id=user_id, role=role)
