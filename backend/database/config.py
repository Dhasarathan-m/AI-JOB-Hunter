"""Reusable database configuration helpers."""

from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from backend.config import settings


def normalize_database_url(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize sync/Render database URLs into async SQLAlchemy URLs and connect_args."""
    url = raw_url.strip()
    connect_args: dict[str, Any] = {}

    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    elif url.startswith("postgresql+psycopg2://"):
        url = "postgresql+asyncpg://" + url[len("postgresql+psycopg2://") :]
    elif url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
        url = "sqlite+aiosqlite://" + url[len("sqlite://") :]

    if url.startswith("postgresql+asyncpg://"):
        parsed = urlparse(url)
        query_params = parse_qsl(parsed.query, keep_blank_values=True)
        filtered_params: list[tuple[str, str]] = []
        for key, value in query_params:
            lower_key = key.lower()
            if lower_key == "sslmode":
                if value.lower() in {"require", "verify-ca", "verify-full"}:
                    connect_args["ssl"] = "require"
            elif lower_key == "channel_binding":
                continue
            else:
                filtered_params.append((key, value))
        url = urlunparse(parsed._replace(query=urlencode(filtered_params)))
    elif url.startswith("sqlite"):
        connect_args["timeout"] = 30

    return url, connect_args


database_url, database_connect_args = normalize_database_url(settings.database_url)
pool_size: int = settings.database_pool_size
max_overflow: int = settings.database_pool_max_overflow
pool_pre_ping: bool = True
