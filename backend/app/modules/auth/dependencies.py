import uuid

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AtharError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.auth.models import User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="NOT_AUTHENTICATED",
            message_ar="يرجى تسجيل الدخول للمتابعة.",
        )

    payload = decode_access_token(credentials.credentials)
    sub = payload.get("sub")
    ver = payload.get("ver")
    if not sub or ver is None:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message_ar="رمز المصادقة غير مكتمل.",
        )

    try:
        user_id = uuid.UUID(sub)
    except ValueError as exc:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message_ar="معرف المستخدم في الرمز غير صالح.",
        ) from exc

    stmt = select(User).options(selectinload(User.profile)).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="USER_INACTIVE",
            message_ar="الحساب غير موجود أو معطل.",
        )

    if user.token_version != ver:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="SESSION_REVOKED",
            message_ar="تم إبطال هذه الجلسة، يرجى تسجيل الدخول مجددًا.",
        )
    return user


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if not credentials or not credentials.credentials:
        return None
    return await get_current_user(credentials, db)


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise AtharError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ADMIN_REQUIRED",
            message_ar="هذه العملية مقيدة بمدير المنصة فقط.",
        )
    return current_user


def require_student(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "student":
        raise AtharError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="STUDENT_REQUIRED",
            message_ar="هذه المساحة مخصصة لحسابات الطلاب.",
        )
    return current_user
