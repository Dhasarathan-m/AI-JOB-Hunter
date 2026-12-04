"""Application configuration loaded from environment variables."""

import json
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated settings for the AI Job Hunter backend.

    Values are read from environment variables or a `.env` file.
    Pydantic validates types at startup so misconfiguration fails fast.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AI Job Hunter"
    debug: bool = False
    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000
    database_url: str = "sqlite+aiosqlite:///./data/jobs.db"
    database_pool_size: int = 5
    database_pool_max_overflow: int = 10
    scrape_filter_cybersecurity_only: bool = True
    resume_upload_max_size: int = 5_242_880  # 5 MB
    cors_allowed_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    cors_allow_origin_regex: str | None = r"https://.*\.vercel\.app"
    enable_daily_scheduler: bool = False
    daily_scrape_interval_hours: int = 24
    export_dir: str = "exports"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None
    email_to: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Support both JSON lists and comma-separated origin strings from env vars."""
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            trimmed = value.strip()
            if not trimmed:
                return []
            if trimmed.startswith("["):
                parsed = json.loads(trimmed)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in trimmed.split(",") if item.strip()]
        raise ValueError("cors_allowed_origins must be a list or comma-separated string")


settings = Settings()
