import os
import pytest
from sqlalchemy import select

from app import cli
from app.modules.auth.models import User
from app.modules.catalog.models import Major, ReferencePlan


@pytest.mark.asyncio
async def test_cli_create_admin_and_seed_demo(test_db, monkeypatch):
    monkeypatch.setattr(cli, "AsyncSessionLocal", test_db)
    monkeypatch.setenv("ATHAR_ADMIN_PASSWORD", "CliAdminSecret123!")

    await cli.create_admin("cli_admin@example.com", "مدير CLI")
    await cli.seed_demo()

    async with test_db() as db:
        admin = (
            await db.execute(select(User).where(User.email == "cli_admin@example.com"))
        ).scalar_one_or_none()
        assert admin is not None
        assert admin.role == "admin"

        major = (
            await db.execute(select(Major).where(Major.slug == "information-technology"))
        ).scalar_one_or_none()
        assert major is not None
        assert major.is_demo is True

        ref_plan = (
            await db.execute(select(ReferencePlan).where(ReferencePlan.major_id == major.id))
        ).scalar_one_or_none()
        assert ref_plan is not None
        assert ref_plan.is_demo is True
        assert ref_plan.is_published is True
        assert ref_plan.verification_status == "verified"
