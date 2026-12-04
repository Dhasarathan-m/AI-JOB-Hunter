"""Database initialization and safe additive schema migration helpers."""

import logging
from pathlib import Path

from sqlalchemy import inspect, select, text
from sqlalchemy.engine import make_url

from backend.config import settings
from backend.database.base import Base
from backend.database.config import normalize_database_url
from backend.database.job_repository import JobRecord  # noqa: F401
from backend.database.resume_repository import ResumeMatchRecord, ResumeRecord  # noqa: F401
from backend.database.session import AsyncSessionLocal, engine
from backend.utils.job_classifier import classify_and_score_job

# Import repository models so SQLAlchemy registers them with Base.metadata.

logger = logging.getLogger(__name__)


def _migrate_job_records_sync(connection) -> None:
    """Safely add new job_records columns on existing SQLite/PostgreSQL databases."""
    inspector = inspect(connection)
    if not inspector.has_table("job_records"):
        return

    existing_cols = {col["name"] for col in inspector.get_columns("job_records")}
    dialect = connection.dialect.name
    ts_type = "TIMESTAMP WITH TIME ZONE" if dialect == "postgresql" else "DATETIME"
    bool_default = "TRUE" if dialect == "postgresql" else "1"

    additions: list[tuple[str, str]] = [
        ("category", "VARCHAR(50)"),
        ("experience_level", "VARCHAR(50)"),
        ("location_type", "VARCHAR(50)"),
        ("india_eligible", f"BOOLEAN NOT NULL DEFAULT {bool_default}"),
        ("job_type", "VARCHAR(50)"),
        ("status", "VARCHAR(30) NOT NULL DEFAULT 'active'"),
        ("relevance_score", "INTEGER NOT NULL DEFAULT 0"),
        ("match_explanation", "TEXT"),
        ("notified_at", ts_type),
    ]

    for col_name, col_def in additions:
        if col_name not in existing_cols:
            connection.execute(text(f"ALTER TABLE job_records ADD COLUMN {col_name} {col_def}"))
            logger.info("Added column job_records.%s via safe migration", col_name)


async def _backfill_existing_jobs() -> None:
    """Classify any existing job rows that lack candidate-profile metadata."""
    async with AsyncSessionLocal() as session:
        statement = select(JobRecord).where(
            (JobRecord.category.is_(None))
            | (JobRecord.experience_level.is_(None))
            | (JobRecord.location_type.is_(None))
        )
        result = await session.execute(statement)
        records = list(result.scalars().all())
        if not records:
            return

        for record in records:
            classification = classify_and_score_job(
                title=record.title,
                location=record.location,
                description=record.description,
                raw_experience=record.experience,
                posted_date=record.posted_date,
                existing_skills=record.skills,
            )
            record.category = classification.category
            record.experience_level = classification.experience_level
            record.experience = classification.experience_label[:255]
            record.location_type = classification.location_type
            record.india_eligible = classification.india_eligible
            record.job_type = classification.job_type
            record.status = classification.status
            record.relevance_score = classification.relevance_score
            record.match_explanation = classification.match_explanation
            if not record.skills and classification.skills:
                record.skills = classification.skills

        await session.commit()
        logger.info("Backfilled classification metadata for %d existing jobs", len(records))


async def init_db() -> None:
    """Create all missing tables, apply safe additive migrations, and backfill metadata."""
    normalized_url, _ = normalize_database_url(settings.database_url)
    if normalized_url.startswith("sqlite"):
        db_file = make_url(normalized_url).database
        if db_file and db_file != ":memory:":
            sqlite_path = Path(db_file)
            sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(_migrate_job_records_sync)

    await _backfill_existing_jobs()
    logger.info("Database tables initialized")


async def close_db() -> None:
    """Dispose of the connection pool on application shutdown."""
    await engine.dispose()
    logger.info("Database connections closed")
