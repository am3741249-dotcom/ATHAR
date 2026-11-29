import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Request, status

from app.core.config import settings

_ph = PasswordHasher()


def hash_password(plain_password: str) -> str:
    return _ph.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def create_access_token(
    *,
    user_id: str,
    role: str,
    token_version: int,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "ver": token_version,
        "jti": secrets.token_hex(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_EXPIRED", "message_ar": "انتهت صلاحية الجلسة، يرجى تجديد الدخول."},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message_ar": "رمز المصادقة غير صالح."},
        ) from exc


def _extract_origin(header_value: str | None) -> str | None:
    if not header_value:
        return None
    parsed = urlparse(header_value)
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}".lower()


def verify_origin_and_csrf(request: Request) -> None:
    """Enforce Origin/Referer allowlist and Double-Submit CSRF token on cookie-based endpoints."""
    allowed = {o.rstrip("/").lower() for o in settings.allowed_origins}
    origin = _extract_origin(request.headers.get("origin"))
    referer_origin = _extract_origin(request.headers.get("referer"))

    effective_origin = origin or referer_origin
    if not effective_origin or effective_origin not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "INVALID_ORIGIN",
                "message_ar": "مصدر الطلب غير مصرح به.",
            },
        )

    csrf_cookie = request.cookies.get("athar_csrf_token")
    csrf_header = request.headers.get("x-csrf-token")
    if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "CSRF_VALIDATION_FAILED",
                "message_ar": "فشل التحقق الأمني (CSRF).",
            },
        )
