import fitz
import pytest


def _simple_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), "IT101 | Programming | 3 credits | Passed", fontsize=11)
    b = doc.tobytes()
    doc.close()
    return b


@pytest.mark.asyncio
async def test_public_registration_blocks_admin_role(client):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "password": "Password123!",
            "full_name": "Attacker",
            "role": "admin",
        },
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_rbac_blocks_student_from_admin_routes(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "s@example.com",
            "password": "StudentPass123!",
            "full_name": "طالب",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "s@example.com", "password": "StudentPass123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    res = await client.get("/api/v1/admin/audit-logs", headers=headers)
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_csrf_origin_rotation_and_session_revocation(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "sess@example.com",
            "password": "StudentPass123!",
            "full_name": "طالب جلسة",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "sess@example.com", "password": "StudentPass123!"},
    )
    assert login.status_code == 200
    access1 = login.json()["access_token"]
    csrf1 = login.json()["csrf_token"]

    # Missing Origin/CSRF -> 403
    bad_origin = await client.post("/api/v1/auth/refresh")
    assert bad_origin.status_code == 403

    bad_csrf = await client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": "wrong-csrf"},
    )
    assert bad_csrf.status_code == 403

    # Valid refresh rotates token
    ok_refresh = await client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": csrf1},
    )
    assert ok_refresh.status_code == 200
    access2 = ok_refresh.json()["access_token"]
    csrf2 = ok_refresh.json()["csrf_token"]

    # Logout all sessions increments token_version and immediately invalidates access2
    out = await client.post(
        "/api/v1/auth/logout?all_sessions=true",
        headers={
            "Authorization": f"Bearer {access2}",
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": csrf2,
        },
    )
    assert out.status_code == 200

    me_after = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access1}"},
    )
    assert me_after.status_code == 401


@pytest.mark.asyncio
async def test_idor_prevents_student_accessing_other_student_plans_and_invalid_pdf(client, admin_user):
    # Admin creates IT major
    adm_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "StrongAdminPass123!"},
    )
    adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}
    major = (
        await client.post(
            "/api/v1/admin/majors",
            headers=adm_headers,
            json={
                "slug": "it-sec-test",
                "name_ar": "تقنية المعلومات",
                "name_en": "IT",
                "description_ar": "تخصص للاختبار",
                "is_demo": True,
            },
        )
    ).json()

    # Register Student A & Student B
    for idx in ("a", "b"):
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"student_{idx}@example.com",
                "password": "StudentPass123!",
                "full_name": f"Student {idx}",
            },
        )

    tok_a = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "student_a@example.com", "password": "StudentPass123!"},
        )
    ).json()["access_token"]
    tok_b = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "student_b@example.com", "password": "StudentPass123!"},
        )
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {tok_a}"}
    headers_b = {"Authorization": f"Bearer {tok_b}"}

    # Reject fake PDF (non-PDF magic bytes)
    bad_upload = await client.post(
        "/api/v1/plans/upload",
        headers=headers_a,
        data={"major_id": major["id"]},
        files={"file": ("malware.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert bad_upload.status_code == 400

    # Student A uploads valid PDF
    good_upload = await client.post(
        "/api/v1/plans/upload",
        headers=headers_a,
        data={"major_id": major["id"], "sync_extract": "true"},
        files={"file": ("plan_a.pdf", _simple_pdf(), "application/pdf")},
    )
    assert good_upload.status_code == 202
    plan_a_id = good_upload.json()["plan_id"]

    # Student B attempts IDOR GET, PATCH, DELETE on Student A's plan -> MUST fail 404
    assert (await client.get(f"/api/v1/plans/{plan_a_id}", headers=headers_b)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/plans/{plan_a_id}/extracted-courses",
            headers=headers_b,
            json={"courses": [{"raw_title": "Hack", "raw_credits": 3}]},
        )
    ).status_code == 404
    assert (await client.delete(f"/api/v1/plans/{plan_a_id}", headers=headers_b)).status_code == 404
