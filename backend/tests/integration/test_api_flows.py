from datetime import date
import fitz
import pytest


def _make_sample_it_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "IT101 | Introduction to Programming | 3 credits | Passed",
        "IT102 | Data Structures and Algorithms | 3 credits | Passed",
        "IT202 | Computer Networks | 3 credits | Passed",
    ]
    y = 72
    for ln in lines:
        page.insert_text((50, y), ln, fontsize=11)
        y += 22
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.asyncio
async def test_governance_search_pdf_verification_and_analysis_e2e(client, admin_user, test_db):
    # 1. Admin logs in
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "StrongAdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # 2. Admin creates University, Major (IT), Courses, Skills, and a Draft Reference Plan
    univ = (
        await client.post(
            "/api/v1/admin/universities",
            headers=admin_headers,
            json={
                "code": "DEMO-U",
                "name_ar": "جامعة تجريبية",
                "name_en": "Demo University",
                "country": "SA",
                "is_demo": True,
            },
        )
    ).json()
    major = (
        await client.post(
            "/api/v1/admin/majors",
            headers=admin_headers,
            json={
                "slug": "information-technology",
                "name_ar": "تقنية المعلومات",
                "name_en": "Information Technology",
                "description_ar": "تخصص تقنية المعلومات التجريبي",
                "is_demo": True,
            },
        )
    ).json()
    c1 = (
        await client.post(
            "/api/v1/admin/courses",
            headers=admin_headers,
            json={
                "university_id": univ["id"],
                "code": "IT101",
                "title_ar": "مقدمة في البرمجة",
                "title_en": "Introduction to Programming",
                "credit_hours": "3",
                "theory_hours": "2",
                "practical_hours": "1",
                "level": 1,
                "is_demo": True,
            },
        )
    ).json()
    c2 = (
        await client.post(
            "/api/v1/admin/courses",
            headers=admin_headers,
            json={
                "university_id": univ["id"],
                "code": "IT202",
                "title_ar": "شبكات الحاسب",
                "title_en": "Computer Networks",
                "credit_hours": "3",
                "theory_hours": "3",
                "practical_hours": "0",
                "level": 3,
                "is_demo": True,
            },
        )
    ).json()
    s1 = (
        await client.post(
            "/api/v1/admin/skills",
            headers=admin_headers,
            json={
                "slug": "python-prog",
                "name_ar": "البرمجة بلغة بايثون",
                "name_en": "Python Programming",
                "category": "software",
                "description_ar": "برمجة",
            },
        )
    ).json()
    await client.post(
        "/api/v1/admin/course-skill-mappings",
        headers=admin_headers,
        json={
            "course_id": c1["id"],
            "skill_id": s1["id"],
            "curriculum_coverage_type": "both",
            "coverage_depth": "intermediate",
            "evidence_note": "معمل برمجة",
        },
    )

    ref_plan = (
        await client.post(
            "/api/v1/admin/reference-plans",
            headers=admin_headers,
            json={
                "major_id": major["id"],
                "university_id": univ["id"],
                "plan_scope": "university_specific",
                "university_name_display": univ["name_ar"],
                "title_ar": "خطة IT تجريبية",
                "version": "1.0",
                "total_credits": 6,
                "mandatory_credits_required": 6,
                "elective_credits_required": 0,
                "source_title": "وثيقة تجريبية",
                "source_document_ref": "demo://it-v1",
                "academic_year": "2025-2026",
                "collected_at": str(date(2026, 2, 1)),
                "is_demo": True,
            },
        )
    ).json()
    await client.post(
        f"/api/v1/admin/reference-plans/{ref_plan['id']}/courses",
        headers=admin_headers,
        json={"course_id": c1["id"], "requirement_type": "mandatory", "recommended_semester": 1},
    )
    await client.post(
        f"/api/v1/admin/reference-plans/{ref_plan['id']}/courses",
        headers=admin_headers,
        json={"course_id": c2["id"], "requirement_type": "mandatory", "recommended_semester": 3},
    )

    # Governance check: CANNOT publish before verification!
    pub_unverified = await client.post(
        f"/api/v1/admin/reference-plans/{ref_plan['id']}/publish",
        headers=admin_headers,
    )
    assert pub_unverified.status_code == 422

    # Unverified plan MUST NOT appear on public /majors/information-technology
    major_before = (await client.get("/api/v1/majors/information-technology")).json()
    assert major_before["reference_plans"] == []

    # Verify then publish
    ver_res = await client.post(
        f"/api/v1/admin/reference-plans/{ref_plan['id']}/verify",
        headers=admin_headers,
        json={"review_notes": "موثقة ومعتمدة"},
    )
    assert ver_res.status_code == 200
    pub_res = await client.post(
        f"/api/v1/admin/reference-plans/{ref_plan['id']}/publish",
        headers=admin_headers,
    )
    assert pub_res.status_code == 200

    major_after = (await client.get("/api/v1/majors/information-technology")).json()
    assert len(major_after["reference_plans"]) == 1

    # 3. Search in Arabic & English
    ar_search = (await client.get("/api/v1/search?q=تقنيه")).json()
    assert ar_search["total"] >= 1
    en_search = (await client.get("/api/v1/search?q=Networks")).json()
    assert en_search["total"] >= 1

    # 4. Student registration & login
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "student1@example.com",
            "password": "StudentPass123!",
            "full_name": "طالب تقنية معلومات",
        },
    )
    assert reg.status_code == 201
    st_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "student1@example.com", "password": "StudentPass123!"},
    )
    assert st_login.status_code == 200
    st_headers = {"Authorization": f"Bearer {st_login.json()['access_token']}"}

    # 5. Upload PDF plan (sync_extract=true for deterministic test)
    pdf_bytes = _make_sample_it_pdf()
    up = await client.post(
        "/api/v1/plans/upload",
        headers=st_headers,
        data={"major_id": major["id"], "sync_extract": "true"},
        files={"file": ("my_plan.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 202
    plan_id = up.json()["plan_id"]

    plan_detail = (await client.get(f"/api/v1/plans/{plan_id}", headers=st_headers)).json()
    assert plan_detail["extraction_status"] == "extracted"
    assert len(plan_detail["extracted_courses"]) == 3
    assert all(ec["snippet_verified_in_pdf"] is True for ec in plan_detail["extracted_courses"])

    # Cannot analyze before student verification
    pre_analyze = await client.post(
        f"/api/v1/plans/{plan_id}/analyze",
        headers=st_headers,
        json={"reference_plan_id": ref_plan["id"]},
    )
    assert pre_analyze.status_code == 422

    # 6. Student verifies extracted courses
    patch_payload = {
        "approve_all": True,
        "courses": [
            {
                "id": ec["id"],
                "action": "upsert",
                "raw_code": ec["raw_code"],
                "raw_title": ec["raw_title"],
                "raw_credits": ec["raw_credits"],
                "raw_status": ec["raw_status"],
                "source_page": ec["source_page"],
                "source_snippet": ec["source_snippet"],
            }
            for ec in plan_detail["extracted_courses"]
        ],
    }
    ver_courses = await client.patch(
        f"/api/v1/plans/{plan_id}/extracted-courses",
        headers=st_headers,
        json=patch_payload,
    )
    assert ver_courses.status_code == 200

    # 7. Analyze & check report
    analyze_res = await client.post(
        f"/api/v1/plans/{plan_id}/analyze",
        headers=st_headers,
        json={"reference_plan_id": ref_plan["id"]},
    )
    assert analyze_res.status_code == 201
    report = analyze_res.json()
    assert report["alignment_computable"] is True
    assert float(report["plan_alignment_score"]) == 100.0
    assert report["skill_assessments"][0]["practical_curriculum_coverage"] == "covered"
    assert report["skill_assessments"][0]["verified_individual_mastery"] == "unverified"

    # Saved report retrievable
    reports_list = (await client.get("/api/v1/reports", headers=st_headers)).json()
    assert len(reports_list) == 1

    # 8. Practical Evidence -> Admin Review -> Verified Individual Mastery
    async with test_db() as db:
        from app.modules.skills_careers.models import PracticalRubricCriterion
        import uuid
        rubric = PracticalRubricCriterion(
            skill_id=uuid.UUID(s1["id"]),
            title_ar="معيار بايثون",
            criterion_description_ar="مشروع عملي",
            minimum_passing_evidence="رابط مستودع",
        )
        db.add(rubric)
        await db.commit()
        await db.refresh(rubric)
        rubric_id = str(rubric.id)

    ev_res = await client.post(
        "/api/v1/practical-evidences",
        headers=st_headers,
        json={
            "skill_id": s1["id"],
            "rubric_criterion_id": rubric_id,
            "evidence_type": "capstone_project",
            "title_ar": "مشروع بايثون موثق",
            "artifact_url_or_ref": "https://github.com/example/python-project",
        },
    )
    assert ev_res.status_code == 201
    ev_id = ev_res.json()["id"]

    rev_res = await client.patch(
        f"/api/v1/admin/practical-evidences/{ev_id}/review",
        headers=admin_headers,
        json={
            "verification_status": "verified",
            "evaluation_score": 92,
            "verifier_notes": "مستوفٍ للمعيار",
        },
    )
    assert rev_res.status_code == 200

    re_analyze = await client.post(
        f"/api/v1/plans/{plan_id}/analyze",
        headers=st_headers,
        json={"reference_plan_id": ref_plan["id"]},
    )
    assert re_analyze.status_code == 201
    assert float(re_analyze.json()["individual_mastery_score"]) == 100.0
    assert re_analyze.json()["skill_assessments"][0]["verified_individual_mastery"] == "verified"
