import json
import os
import secrets
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_SQLITE_URL = "sqlite+aiosqlite:///./athar_dev.db"
_VALID_PG_SSLMODES = {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs to SQLAlchemy asyncpg while preserving credentials."""
    raw = raw_url.strip()
    if not raw:
        return DEFAULT_SQLITE_URL
    if raw.startswith("sqlite"):
        return raw

    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme in {"postgres", "postgresql"}:
        scheme = "postgresql+asyncpg"
    return urlunsplit((scheme, parts.netloc, parts.path, parts.query, parts.fragment))


def build_async_db_url_and_connect_args(
    raw_url: str,
    *,
    database_ssl: bool | None = None,
) -> tuple[str, dict[str, object]]:
    """Build SQLAlchemy async URL and driver connect_args from a DB URL."""
    url = normalize_database_url(raw_url)
    if url.startswith("sqlite"):
        return url, {"check_same_thread": False}

    parts = urlsplit(url)
    remaining_params: list[tuple[str, str]] = []
    sslmode_value: str | None = None

    for key, val in parse_qsl(parts.query, keep_blank_values=True):
        if key.lower() == "sslmode":
            sslmode_value = val.strip().lower()
        else:
            remaining_params.append((key, val))

    connect_args: dict[str, object] = {}
    if sslmode_value is not None:
        if sslmode_value not in _VALID_PG_SSLMODES:
            raise ValueError(f"Unsupported PostgreSQL sslmode: {sslmode_value}")
        connect_args["ssl"] = False if sslmode_value == "disable" else sslmode_value
    elif database_ssl is not None:
        connect_args["ssl"] = "require" if database_ssl else False

    clean_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(remaining_params), parts.fragment)
    )
    return clean_url, connect_args


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="ATHAR_",
        case_sensitive=False,
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    app_name: str = "ATHAR API"
    api_v1_prefix: str = "/api/v1"

    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    database_url: str = Field(
        default=DEFAULT_SQLITE_URL,
        validation_alias=AliasChoices("ATHAR_DATABASE_URL", "DATABASE_URL", "database_url"),
    )
    database_ssl: bool | None = None
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://127.0.0.1:5173", "http://localhost:5173"]
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: object) -> str:
        raw = str(value).strip() if value is not None else ""
        if not raw:
            raw = os.environ.get("DATABASE_URL", "").strip() or DEFAULT_SQLITE_URL
        return normalize_database_url(raw)

    @field_validator("cookie_samesite", mode="before")
    @classmethod
    def _normalize_cookie_samesite(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _parse_allowed_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                items = parsed if isinstance(parsed, list) else [str(parsed)]
            else:
                items = raw.split(",")
        elif isinstance(value, (list, tuple, set)):
            items = list(value)
        else:
            raise ValueError("allowed_origins must be a list or string")

        normalized: list[str] = []
        for item in items:
            cleaned = str(item).strip().rstrip("/")
            if cleaned:
                normalized.append(cleaned)
        return normalized

    @model_validator(mode="after")
    def _validate_production_cookie_policy(self) -> "Settings":
        if self.env == "production" and "cookie_secure" not in self.model_fields_set:
            self.cookie_secure = True
        if self.env == "production" and self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("cookie_secure must be True when cookie_samesite='none' in production")
        return self

    storage_backend: Literal["local"] = "local"
    storage_local_dir: str = "./storage_uploads"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_pdf_pages: int = 40

    # AI Advisor configuration (disabled by default until explicitly enabled & configured)
    ai_enabled: bool = False
    ai_provider: Literal["gemini", "openai"] = "gemini"
    ai_model: str = ""
    gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GEMINI_API_KEY", "ATHAR_GEMINI_API_KEY", "gemini_api_key"),
        repr=False,
    )
    openai_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_API_KEY", "ATHAR_OPENAI_API_KEY", "openai_api_key"),
        repr=False,
    )
    ai_timeout_seconds: float = 25.0
    ai_max_retries: int = 2
    ai_max_input_chars: int = 2000
    ai_max_history_messages: int = 10
    ai_max_output_tokens: int = 1200
    ai_rate_limit_per_minute: int = 10
    ai_daily_limit_per_user: int = 50

    @field_validator("ai_provider", mode="before")
    @classmethod
    def _normalize_ai_provider(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @property
    def effective_ai_model(self) -> str:
        configured = self.ai_model.strip()
        if configured:
            return configured
        return "gemini-3.5-flash-lite" if self.ai_provider == "gemini" else "gpt-4o-mini"

    @property
    def active_ai_api_key(self) -> str | None:
        raw = self.gemini_api_key if self.ai_provider == "gemini" else self.openai_api_key
        cleaned = raw.strip() if raw else ""
        return cleaned or None

    @property
    def ai_is_configured(self) -> bool:
        return bool(self.ai_enabled and self.active_ai_api_key)

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_local_dir).resolve()


settings = Settings()
