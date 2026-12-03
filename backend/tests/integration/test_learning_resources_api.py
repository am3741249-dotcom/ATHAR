import pytest


@pytest.mark.asyncio
async def test_list_learning_resources_and_filter_by_skill(client, admin_user, test_db):
    from app.modules.skills_careers.models import LearningResource, Skill, SkillResource

    async with test_db() as db:
        s1 = Skill(
            slug="net-defense",
            name_ar="أمن الشبكات",
            name_en="Network Security",
            normalized_name="network security",
            category="networking",
            description_ar="مهارة حماية الشبكات",
        )
        s2 = Skill(
            slug="app-sec",
            name_ar="أمن التطبيقات",
            name_en="Application Security",
            normalized_name="application security",
            category="security",
            description_ar="مهارة أمن التطبيقات",
        )
        db.add_all([s1, s2])
        await db.flush()

        r1 = LearningResource(
            title_ar="مختبر تحليل الحزم",
            url="https://example.org/netlab",
            provider="NetAcad",
            resource_type="lab",
            language="en",
            is_free=True,
            is_active=True,
        )
        r2 = LearningResource(
            title_ar="دليل اختبار تطبيقات الويب",
            url="https://example.org/owasp",
            provider="OWASP",
            resource_type="book",
            language="en",
            is_free=True,
            is_active=True,
        )
        r_inactive = LearningResource(
            title_ar="مصدر غير مفعل",
            url="https://example.org/inactive",
            provider="Test",
            resource_type="course",
            language="ar",
            is_free=True,
            is_active=False,
        )
        db.add_all([r1, r2, r_inactive])
        await db.flush()

        db.add_all([
            SkillResource(
                skill_id=s1.id,
                learning_resource_id=r1.id,
                addresses_theoretical=True,
                addresses_practical=True,
            ),
            SkillResource(
                skill_id=s2.id,
                learning_resource_id=r2.id,
                addresses_theoretical=False,
                addresses_practical=True,
            ),
        ])
        await db.commit()
        s1_id = str(s1.id)

    all_res = await client.get("/api/v1/learning-resources")
    assert all_res.status_code == 200
    items = all_res.json()
    titles = [item["title_ar"] for item in items]
    assert "مختبر تحليل الحزم" in titles
    assert "دليل اختبار تطبيقات الويب" in titles
    assert "مصدر غير مفعل" not in titles

    filtered = await client.get(f"/api/v1/learning-resources?skill_id={s1_id}")
    assert filtered.status_code == 200
    filtered_items = filtered.json()
    assert len(filtered_items) == 1
    assert filtered_items[0]["title_ar"] == "مختبر تحليل الحزم"
    assert filtered_items[0]["addresses_practical"] is True
    assert s1_id in filtered_items[0]["skill_ids"]
