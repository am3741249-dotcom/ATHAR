from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy.pool import NullPool

from app.core.config import (
    DEFAULT_SQLITE_URL,
    Settings,
    build_async_db_url_and_connect_args,
    normalize_database_url,
)
from app.db.session import build_async_engine_kwargs
from app.modules.catalog.models import ReferencePlan


def test_normalize_database_url_preserves_encoded_passwords_and_schemes():
    assert normalize_database_url("") == DEFAULT_SQLITE_URL
    assert normalize_database_url("sqlite+aiosqlite:///./athar_dev.db") == "sqlite+aiosqlite:///./athar_dev.db"

    pg_legacy = "postgres://athar_user:p%40ss%25word@dpg-123.oregon-postgres.render.com:5432/athar_db"
    assert normalize_database_url(pg_legacy) == (
        "postgresql+asyncpg://athar_user:p%40ss%25word@dpg-123.oregon-postgres.render.com:5432/athar_db"
    )

    pg_standard = "postgresql://athar_user:p%2540ss@host.internal:5432/athar_db"
    assert normalize_database_url(pg_standard) == (
        "postgresql+asyncpg://athar_user:p%2540ss@host.internal:5432/athar_db"
    )


def test_build_async_db_url_and_sslmode_handling():
    url_req, args_req = build_async_db_url_and_connect_args(
        "postgres://u:p%2520@db.render.com:5432/athar?sslmode=require&application_name=athar"
    )
    assert url_req == "postgresql+asyncpg://u:p%2520@db.render.com:5432/athar?application_name=athar"
    assert args_req == {"ssl": "require"}

    url_dis, args_dis = build_async_db_url_and_connect_args(
        "postgresql://u:p@db.render.com:5432/athar?sslmode=disable"
    )
    assert url_dis == "postgresql+asyncpg://u:p@db.render.com:5432/athar"
    assert args_dis == {"ssl": False}

    url_flag, args_flag = build_async_db_url_and_connect_args(
        "postgresql://u:p@db.render.com:5432/athar",
        database_ssl=True,
    )
    assert url_flag == "postgresql+asyncpg://u:p@db.render.com:5432/athar"
    assert args_flag == {"ssl": "require"}

    sqlite_url, sqlite_args = build_async_db_url_and_connect_args(DEFAULT_SQLITE_URL, database_ssl=True)
    assert sqlite_url == DEFAULT_SQLITE_URL
    assert sqlite_args == {"check_same_thread": False}

    with pytest.raises(ValueError, match="Unsupported PostgreSQL sslmode"):
        build_async_db_url_and_connect_args("postgresql://u:p@host:5432/db?sslmode=invalid")


def test_settings_database_url_fallback_and_precedence(monkeypatch):
    monkeypatch.delenv("ATHAR_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:p%25@host:5432/db?sslmode=require")
    s_fallback = Settings(_env_file=None)
    assert s_fallback.database_url == "postgresql+asyncpg://user:p%25@host:5432/db?sslmode=require"

    monkeypatch.setenv("ATHAR_DATABASE_URL", "postgresql://other:pw@host2:5432/db2")
    s_override = Settings(_env_file=None)
    assert s_override.database_url == "postgresql+asyncpg://other:pw@host2:5432/db2"


def test_build_async_engine_kwargs_for_postgres_and_sqlite():
    pg_url, pg_kwargs = build_async_engine_kwargs(
        "postgres://u:p%25@host:5432/db?sslmode=require"
    )
    assert pg_url == "postgresql+asyncpg://u:p%25@host:5432/db"
    assert pg_kwargs["pool_pre_ping"] is True
    assert pg_kwargs["connect_args"] == {"ssl": "require"}
    assert "poolclass" not in pg_kwargs

    sq_url, sq_kwargs = build_async_engine_kwargs(DEFAULT_SQLITE_URL)
    assert sq_url == DEFAULT_SQLITE_URL
    assert sq_kwargs["poolclass"] is NullPool
    assert sq_kwargs["connect_args"] == {"check_same_thread": False}
    assert "pool_pre_ping" not in sq_kwargs


def test_production_cookie_and_cors_settings():
    prod_default = Settings(_env_file=None, env="production")
    assert prod_default.cookie_secure is True
    assert prod_default.cookie_samesite == "lax"

    prod_cross_site = Settings(
        _env_file=None,
        env="production",
        cookie_samesite="NONE",
        allowed_origins="https://athar-web.onrender.com/, https://athar.example.com/",
    )
    assert prod_cross_site.cookie_secure is True
    assert prod_cross_site.cookie_samesite == "none"
    assert prod_cross_site.allowed_origins == [
        "https://athar-web.onrender.com",
        "https://athar.example.com",
    ]

    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="production", cookie_samesite="none", cookie_secure=False)


def test_reference_plan_boolean_constraint_uses_not_is_published():
    constraints = [
        c for c in ReferencePlan.__table__.constraints if c.name == "ck_ref_plan_publish_requires_verified"
    ]
    assert len(constraints) == 1
    sql_text = str(constraints[0].sqltext)
    assert "NOT is_published" in sql_text
    assert "is_published = 0" not in sql_text

    migration_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "0645aba47bbb_initial_athar_schema.py"
    )
    migration_text = migration_path.read_text(encoding="utf-8")
    assert "NOT is_published" in migration_text
    assert "is_published = 0" not in migration_text
