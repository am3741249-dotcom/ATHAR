import asyncio
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import create_engine_and_sessionmaker
from app.main import app
from app.modules.auth.models import User
from app.modules.catalog.models import Major, ReferencePlan, University


def test_alembic_upgrade_head_and_boolean_constraint(tmp_path: Path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[2]
    db_file = tmp_path / "alembic_migrated.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("ATHAR_DATABASE_URL", db_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(cfg, "head")

    async def _verify_migrated_db() -> None:
        engine, session_maker = create_engine_and_sessionmaker(db_url)
        try:
            async with session_maker() as db:
                reviewer = User(
                    email="reviewer@example.com",
                    password_hash=hash_password("StrongPass123!"),
                    full_name="مراجع الخطة",
                    role="admin",
                    is_active=True,
                )
                univ = University(
                    code="ALEMBIC-U",
                    name_ar="جامعة اختبار الترحيل",
                    name_en="Migration University",
                    normalized_name="migration university",
                    country="SA",
                )
                major = Major(
                    slug="it-migration-test",
                    name_ar="تقنية المعلومات",
                    name_en="Information Technology",
                    normalized_name="information technology",
                    description_ar="تخصص للاختبار",
                )
                db.add_all([reviewer, univ, major])
                await db.commit()
                reviewer_id = reviewer.id
                univ_id = univ.id
                univ_name = univ.name_ar
                major_id = major.id

                # Draft unpublished plan should succeed with NOT is_published
                draft_plan = ReferencePlan(
                    major_id=major_id,
                    university_id=univ_id,
                    plan_scope="university_specific",
                    university_name_display=univ_name,
                    title_ar="خطة مسودة",
                    version="2026",
                    total_credits=120,
                    mandatory_credits_required=100,
                    elective_credits_required=20,
                    source_title="دليل الخطة",
                    source_url="https://example.edu/plan.pdf",
                    academic_year="2025-2026",
                    collected_at=date(2026, 1, 1),
                    verification_status="draft",
                    is_published=False,
                )
                db.add(draft_plan)
                await db.commit()

                # Publishing an unverified plan without reviewer MUST violate ck_ref_plan_publish_requires_verified
                bad_published = ReferencePlan(
                    major_id=major_id,
                    university_id=univ_id,
                    plan_scope="university_specific",
                    university_name_display=univ_name,
                    title_ar="خطة منشورة غير موثقة",
                    version="2026-bad",
                    total_credits=120,
                    mandatory_credits_required=100,
                    elective_credits_required=20,
                    source_title="دليل الخطة",
                    source_url="https://example.edu/plan.pdf",
                    academic_year="2025-2026",
                    collected_at=date(2026, 1, 1),
                    verification_status="draft",
                    is_published=True,
                )
                db.add(bad_published)
                with pytest.raises(IntegrityError):
                    await db.commit()
                await db.rollback()

                # Verified + reviewed + published MUST succeed
                good_published = ReferencePlan(
                    major_id=major_id,
                    university_id=univ_id,
                    plan_scope="university_specific",
                    university_name_display=univ_name,
                    title_ar="خطة معتمدة ومنشورة",
                    version="2026-ok",
                    total_credits=120,
                    mandatory_credits_required=100,
                    elective_credits_required=20,
                    source_title="دليل الخطة",
                    source_url="https://example.edu/plan.pdf",
                    academic_year="2025-2026",
                    collected_at=date(2026, 1, 1),
                    verification_status="verified",
                    reviewed_by_user_id=reviewer_id,
                    reviewed_at=datetime.now(timezone.utc),
                    is_published=True,
                )
                db.add(good_published)
                await db.commit()
        finally:
            await engine.dispose()

    asyncio.run(_verify_migrated_db())


@pytest.mark.asyncio
async def test_cross_origin_register_login_refresh_and_logout(test_db, monkeypatch):
    frontend_origin = "https://athar-web.onrender.com"
    original_origins = list(settings.allowed_origins)
    settings.allowed_origins[:] = [frontend_origin]
    app.middleware_stack = None
    monkeypatch.setattr(settings, "cookie_samesite", "none")
    monkeypatch.setattr(settings, "cookie_secure", True)

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="https://athar-api.onrender.com",
        ) as cross_client:
            reg = await cross_client.post(
                "/api/v1/auth/register",
                headers={"Origin": frontend_origin},
                json={
                    "email": "cross@example.com",
                    "password": "StrongCrossPass123!",
                    "full_name": "طالب عبر النطاقات",
                },
            )
            assert reg.status_code == 201
            assert reg.headers.get("access-control-allow-origin") == frontend_origin

            login = await cross_client.post(
                "/api/v1/auth/login",
                headers={"Origin": frontend_origin},
                json={
                    "email": "cross@example.com",
                    "password": "StrongCrossPass123!",
                },
            )
            assert login.status_code == 200
            assert login.headers.get("access-control-allow-origin") == frontend_origin
            set_cookies_joined = " | ".join(login.headers.get_list("set-cookie")).lower()
            assert "samesite=none" in set_cookies_joined
            assert "secure" in set_cookies_joined

            csrf1 = login.json()["csrf_token"]

            blocked_refresh = await cross_client.post(
                "/api/v1/auth/refresh",
                headers={"Origin": "https://evil.example.com", "X-CSRF-Token": csrf1},
            )
            assert blocked_refresh.status_code == 403
            assert blocked_refresh.json()["error"]["code"] == "INVALID_ORIGIN"

            refreshed = await cross_client.post(
                "/api/v1/auth/refresh",
                headers={"Origin": frontend_origin, "X-CSRF-Token": csrf1},
            )
            assert refreshed.status_code == 200
            assert refreshed.headers.get("access-control-allow-origin") == frontend_origin
            access2 = refreshed.json()["access_token"]
            csrf2 = refreshed.json()["csrf_token"]

            logout = await cross_client.post(
                "/api/v1/auth/logout",
                headers={
                    "Origin": frontend_origin,
                    "Authorization": f"Bearer {access2}",
                    "X-CSRF-Token": csrf2,
                },
            )
            assert logout.status_code == 200
            cleared_cookies = " | ".join(logout.headers.get_list("set-cookie")).lower()
            assert "samesite=none" in cleared_cookies
            assert "secure" in cleared_cookies
    finally:
        settings.allowed_origins[:] = original_origins
        app.middleware_stack = None
