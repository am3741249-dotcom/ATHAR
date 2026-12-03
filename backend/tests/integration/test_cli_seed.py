from sqlalchemy import select

from app import cli
from app.core.normalization import normalize_text
from app.modules.auth.models import User
from app.modules.catalog.models import Major, ReferencePlan

EXPECTED_FOUR_SLUGS = {
    "information-technology",
    "computer-science",
    "business-administration",
    "artificial-intelligence",
}


async def test_cli_create_admin_and_seed_demo(client, test_db, monkeypatch):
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

        all_majors = (await db.execute(select(Major))).scalars().all()
        assert {m.slug for m in all_majors} == EXPECTED_FOUR_SLUGS
        assert "it" not in {m.slug for m in all_majors}

        majors_by_slug = {m.slug: m for m in all_majors}
        assert majors_by_slug["information-technology"].is_demo is True
        assert majors_by_slug["computer-science"].is_demo is False
        assert majors_by_slug["business-administration"].is_demo is False
        assert majors_by_slug["artificial-intelligence"].is_demo is False

        first_ids = {m.slug: m.id for m in all_majors}

        # Only information-technology should have a demo reference plan; no fabricated curricula for others
        ref_plans = (await db.execute(select(ReferencePlan))).scalars().all()
        assert len(ref_plans) == 1
        assert ref_plans[0].major_id == majors_by_slug["information-technology"].id
        assert ref_plans[0].is_demo is True
        assert ref_plans[0].is_published is True
        assert ref_plans[0].verification_status == "verified"

    # Run seed_demo a second time -> must remain strictly idempotent
    await cli.seed_demo()

    async with test_db() as db:
        majors_after = (await db.execute(select(Major))).scalars().all()
        assert len(majors_after) == 4
        assert {m.slug: m.id for m in majors_after} == first_ids
        plans_after = (await db.execute(select(ReferencePlan))).scalars().all()
        assert len(plans_after) == 1

    # Verify API endpoints return all 4 active majors and support both slug and UUID lookup
    list_res = await client.get("/api/v1/majors")
    assert list_res.status_code == 200
    api_majors = list_res.json()
    assert {m["slug"] for m in api_majors} == EXPECTED_FOUR_SLUGS

    for item in api_majors:
        by_slug = await client.get(f"/api/v1/majors/{item['slug']}")
        assert by_slug.status_code == 200
        assert by_slug.json()["major"]["id"] == item["id"]

        by_uuid = await client.get(f"/api/v1/majors/{item['id']}")
        assert by_uuid.status_code == 200
        assert by_uuid.json()["major"]["slug"] == item["slug"]


async def test_seed_demo_preserves_existing_it_major_id_and_adds_missing_majors(test_db, monkeypatch):
    monkeypatch.setattr(cli, "AsyncSessionLocal", test_db)
    monkeypatch.setenv("ATHAR_ADMIN_PASSWORD", "CliAdminSecret123!")

    await cli.create_admin("upgrade_admin@example.com", "مدير الترقية")

    async with test_db() as db:
        existing_it = Major(
            slug="information-technology",
            name_ar="تقنية المعلومات الحالية",
            name_en="Information Technology",
            normalized_name=normalize_text("تقنية المعلومات Information Technology"),
            description_ar="سجل تخصص حالي يجب الحفاظ على معرفه.",
            is_demo=True,
            is_active=True,
        )
        db.add(existing_it)
        await db.commit()
        preserved_it_id = existing_it.id

    await cli.seed_demo()

    async with test_db() as db:
        majors = (await db.execute(select(Major))).scalars().all()
        assert {m.slug for m in majors} == EXPECTED_FOUR_SLUGS
        it_row = next(m for m in majors if m.slug == "information-technology")
        assert it_row.id == preserved_it_id
        assert it_row.name_ar == "تقنية المعلومات الحالية"
