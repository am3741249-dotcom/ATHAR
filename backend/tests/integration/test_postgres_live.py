import asyncio
import importlib.util
import os
import uuid
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, text
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.db.session import create_engine_and_sessionmaker
from app.modules.auth.models import StudentProfile, User
from app.modules.catalog.models import Major, ReferencePlan, University


def _get_live_postgres_url() -> str | None:
    explicit = os.environ.get("ATHAR_TEST_POSTGRES_URL", "").strip()
    if explicit:
        return explicit
    fallback = os.environ.get("DATABASE_URL", "").strip()
    if fallback.startswith("postgres"):
        return fallback
    return None


def test_live_postgresql_migrations_constraints_and_persistence(monkeypatch):
    pg_url = _get_live_postgres_url()
    if not pg_url:
        pytest.skip("Skipped: set ATHAR_TEST_POSTGRES_URL to run live PostgreSQL integration tests.")
    if importlib.util.find_spec("asyncpg") is None:
        pytest.skip("Skipped: asyncpg driver is not installed in this Python environment.")

    backend_dir = Path(__file__).resolve().parents[2]
    monkeypatch.setenv("ATHAR_DATABASE_URL", pg_url)

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(cfg, "head")

    async def _verify_live_postgres() -> None:
        engine, session_maker = create_engine_and_sessionmaker(pg_url)
        marker = uuid.uuid4().hex[:8]
        test_email = f"pg_live_{marker}@example.com"
        univ_code = f"PG-{marker}"
        major_slug = f"pg-major-{marker}"

        try:
            async with session_maker() as db:
                ping = await db.execute(text("SELECT 1"))
                assert ping.scalar() == 1

                user = User(
                    email=test_email,
                    password_hash=hash_password("StrongPgPass123!"),
                    full_name="PostgreSQL Test Student",
                    role="student",
                    is_active=True,
                )
                db.add(user)
                await db.flush()
                db.add(StudentProfile(user_id=user.id))

                univ = University(
                    code=univ_code,
                    name_ar="جامعة اختبار PostgreSQL",
                    name_en="PostgreSQL Test University",
                    normalized_name="postgresql test university",
                    country="SA",
                )
                major = Major(
                    slug=major_slug,
                    name_ar="اختبار PostgreSQL",
                    name_en="PostgreSQL Test",
                    normalized_name="postgresql test",
                    description_ar="تحقق حي من قاعدة PostgreSQL",
                )
                db.add_all([univ, major])
                await db.commit()

                # Boolean constraint must allow draft (NOT is_published)
                draft_plan = ReferencePlan(
                    major_id=major.id,
                    university_id=univ.id,
                    plan_scope="university_specific",
                    university_name_display=univ.name_ar,
                    title_ar="مسودة PostgreSQL",
                    version=f"v-{marker}",
                    total_credits=120,
                    mandatory_credits_required=100,
                    elective_credits_required=20,
                    source_title="مصدر اختباري",
                    source_url="https://example.edu/pg-test.pdf",
                    academic_year="2025-2026",
                    collected_at=date(2026, 1, 1),
                    verification_status="draft",
                    is_published=False,
                )
                db.add(draft_plan)
                await db.commit()

                # Boolean constraint must reject unverified published plan
                bad_plan = ReferencePlan(
                    major_id=major.id,
                    university_id=univ.id,
                    plan_scope="university_specific",
                    university_name_display=univ.name_ar,
                    title_ar="خطة منشورة غير موثقة",
                    version=f"v-bad-{marker}",
                    total_credits=120,
                    mandatory_credits_required=100,
                    elective_credits_required=20,
                    source_title="مصدر اختباري",
                    source_url="https://example.edu/pg-test.pdf",
                    academic_year="2025-2026",
                    collected_at=date(2026, 1, 1),
                    verification_status="draft",
                    is_published=True,
                )
                db.add(bad_plan)
                with pytest.raises(IntegrityError):
                    await db.commit()
                await db.rollback()
        finally:
            async with session_maker() as db:
                await db.execute(delete(ReferencePlan).where(ReferencePlan.version == f"v-{marker}"))
                await db.execute(delete(Major).where(Major.slug == major_slug))
                await db.execute(delete(University).where(University.code == univ_code))
                await db.execute(delete(User).where(User.email == test_email))
                await db.commit()
            await engine.dispose()

    asyncio.run(_verify_live_postgres())
