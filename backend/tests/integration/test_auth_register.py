import pytest

from app.core.config import Settings


@pytest.mark.asyncio
async def test_student_register_login_and_duplicate_rejection(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Student.New@Example.COM",
            "password": "StrongStudentPass123!",
            "full_name": "  طالب جديد  ",
        },
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["email"] == "student.new@example.com"
    assert body["full_name"] == "طالب جديد"
    assert body["role"] == "student"
    assert body["is_active"] is True
    assert "password_hash" not in body
    assert body["profile"] is not None

    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "student.new@example.com",
            "password": "StrongStudentPass123!",
            "full_name": "طالب مكرر",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_EXISTS"

    short_pw = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "short@example.com",
            "password": "123",
            "full_name": "طالب",
        },
    )
    assert short_pw.status_code == 422

    login = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "student.new@example.com",
            "password": "StrongStudentPass123!",
        },
    )
    assert login.status_code == 200
    login_data = login.json()
    assert login_data["access_token"]
    assert login_data["csrf_token"]
    assert "athar_refresh_token" in login.cookies
    assert "athar_csrf_token" in login.cookies

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "student.new@example.com"
    assert me.json()["role"] == "student"


@pytest.mark.asyncio
async def test_cors_preflight_and_settings_origins_parsing(client):
    csv_settings = Settings(allowed_origins="https://athar-web.onrender.com/, https://example.com/")
    assert csv_settings.allowed_origins == ["https://athar-web.onrender.com", "https://example.com"]

    json_settings = Settings(allowed_origins='["https://athar-web.onrender.com/"]')
    assert json_settings.allowed_origins == ["https://athar-web.onrender.com"]

    cookie_settings = Settings(cookie_samesite="none", cookie_secure=True)
    assert cookie_settings.cookie_samesite == "none"
    assert cookie_settings.cookie_secure is True

    preflight = await client.options(
        "/api/v1/auth/register",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert preflight.headers.get("access-control-allow-credentials") == "true"
