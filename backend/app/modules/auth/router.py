import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import AtharError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_origin_and_csrf,
    verify_password,
)
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import RefreshToken, StudentProfile, User
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterStudentRequest,
    StudentProfileOut,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_out(user: User) -> UserOut:
    profile = None
    if user.profile:
        profile = StudentProfileOut(
            university_id=user.profile.university_id,
            major_id=user.profile.major_id,
            target_career_path_id=user.profile.target_career_path_id,
        )
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        profile=profile,
    )


def _set_auth_cookies(response: Response, refresh_raw: str, csrf_token: str) -> None:
    max_age = settings.refresh_token_expire_days * 24 * 60 * 60
    response.set_cookie(
        key="athar_refresh_token",
        value=refresh_raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path=f"{settings.api_v1_prefix}/auth",
        max_age=max_age,
    )
    response.set_cookie(
        key="athar_csrf_token",
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
        max_age=max_age,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        key="athar_refresh_token",
        path=f"{settings.api_v1_prefix}/auth",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
    response.delete_cookie(
        key="athar_csrf_token",
        path="/",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register_student(
    payload: RegisterStudentRequest,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise AtharError(
            status_code=status.HTTP_409_CONFLICT,
            code="EMAIL_EXISTS",
            message_ar="البريد الإلكتروني مسجل مسبقًا.",
        )

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="student",
        is_active=True,
    )
    db.add(user)
    await db.flush()

    profile = StudentProfile(
        user_id=user.id,
        university_id=payload.university_id,
        major_id=payload.major_id,
    )
    db.add(profile)
    await db.commit()

    stmt = select(User).options(selectinload(User.profile)).where(User.id == user.id)
    created = (await db.execute(stmt)).scalar_one()
    return _to_user_out(created)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .options(selectinload(User.profile))
        .where(User.email == payload.email.lower())
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message_ar="البريد الإلكتروني أو كلمة المرور غير صحيحة.",
        )
    if not user.is_active:
        raise AtharError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="USER_DISABLED",
            message_ar="تم تعطيل هذا الحساب.",
        )

    refresh_raw = generate_opaque_token()
    csrf_token = generate_opaque_token()
    rt = RefreshToken(
        user_id=user.id,
        token_family_id=uuid.uuid4(),
        token_hash=hash_token(refresh_raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(rt)
    await db.commit()

    access_token = create_access_token(
        user_id=str(user.id),
        role=user.role,
        token_version=user.token_version,
    )
    _set_auth_cookies(response, refresh_raw, csrf_token)
    return TokenResponse(
        access_token=access_token,
        csrf_token=csrf_token,
        user=_to_user_out(user),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    verify_origin_and_csrf(request)
    raw_refresh = request.cookies.get("athar_refresh_token")
    if not raw_refresh:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="MISSING_REFRESH_TOKEN",
            message_ar="رمز التحديث مفقود.",
        )

    token_h = hash_token(raw_refresh)
    stmt = (
        select(RefreshToken)
        .options(selectinload(RefreshToken.user).selectinload(User.profile))
        .where(RefreshToken.token_hash == token_h)
    )
    rt = (await db.execute(stmt)).scalar_one_or_none()
    if not rt:
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_REFRESH_TOKEN",
            message_ar="رمز التحديث غير صالح.",
        )

    now = datetime.now(timezone.utc)
    if rt.revoked_at is not None:
        # Reuse detection: revoke all tokens in this family
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.token_family_id == rt.token_family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now, revoked_reason="reuse_detected")
        )
        await db.commit()
        _clear_auth_cookies(response)
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="REFRESH_REUSE_DETECTED",
            message_ar="تم رصد استخدام مكرر لرمز التحديث وإلغاء الجلسة.",
        )

    exp = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
    if exp < now or not rt.user.is_active:
        rt.revoked_at = now
        rt.revoked_reason = "expired_or_inactive"
        await db.commit()
        _clear_auth_cookies(response)
        raise AtharError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="REFRESH_EXPIRED",
            message_ar="انتهت صلاحية الجلسة، يرجى إعادة تسجيل الدخول.",
        )

    # Rotate refresh token
    rt.revoked_at = now
    rt.revoked_reason = "rotated"
    new_refresh_raw = generate_opaque_token()
    new_csrf = generate_opaque_token()
    new_rt = RefreshToken(
        user_id=rt.user_id,
        token_family_id=rt.token_family_id,
        token_hash=hash_token(new_refresh_raw),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(new_rt)
    await db.commit()

    access_token = create_access_token(
        user_id=str(rt.user.id),
        role=rt.user.role,
        token_version=rt.user.token_version,
    )
    _set_auth_cookies(response, new_refresh_raw, new_csrf)
    return TokenResponse(
        access_token=access_token,
        csrf_token=new_csrf,
        user=_to_user_out(rt.user),
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    all_sessions: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    verify_origin_and_csrf(request)
    now = datetime.now(timezone.utc)
    raw_refresh = request.cookies.get("athar_refresh_token")

    if all_sessions:
        current_user.token_version += 1
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == current_user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now, revoked_reason="logout_all")
        )
    elif raw_refresh:
        token_h = hash_token(raw_refresh)
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == token_h, RefreshToken.user_id == current_user.id)
            .values(revoked_at=now, revoked_reason="logout")
        )

    await db.commit()
    _clear_auth_cookies(response)
    return {"message_ar": "تم تسجيل الخروج بنجاح."}


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)):
    return _to_user_out(current_user)
