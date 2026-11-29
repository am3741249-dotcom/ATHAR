import secrets
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    database_url: str = "sqlite+aiosqlite:///./athar_dev.db"
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://127.0.0.1:5173", "http://localhost:5173"]
    )

    storage_backend: Literal["local"] = "local"
    storage_local_dir: str = "./storage_uploads"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_pdf_pages: int = 40

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_local_dir).resolve()


settings = Settings()
