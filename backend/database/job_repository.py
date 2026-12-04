"""Repository for persisting and retrieving jobs using SQLAlchemy."""

from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, UniqueConstraint, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, synonym

from backend.database.base import Base
from backend.models.job import Job
from backend.utils.job_classifier import classify_and_score_job
from backend.utils.skill_extractor import extract_education_from_text

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _strip_html(raw: str | None) -> str | None:
    if not raw:
        return None
    unescaped = html.unescape(raw)
    cleaned = re.sub(r"<[^>]+>", " ", unescaped)
    normalized = re.sub(r"\s+", " ", cleaned).strip()
    return normalized or None


def _truncate(value: str | None, max_length: int) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return cleaned[:max_length]


class JobRecord(Base):
    """SQLAlchemy model for storing job listings."""

    __tablename__ = "job_records"
    __table_args__ = (
        UniqueConstraint("company", "title", "job_url", name="uq_job_identity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    experience: Mapped[str | None] = mapped_column(String(255), nullable=True)
    salary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    education: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    skills: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    job_url: Mapped[str] = mapped_column("job_url", String(2048), nullable=False, index=True)
    apply_link = synonym("job_url")
    source: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    posted_date: Mapped[str | None] = mapped_column(String(100), nullable=True)
    category: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    experience_level: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    location_type: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    india_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    job_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)
    relevance_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    match_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)


class JobRepository:
    """Persist jobs and provide lookup helpers for duplicate prevention."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the repository with an async SQLAlchemy session."""
        self._session = session

    async def save_jobs(self, jobs: list[Job]) -> int:
        """Persist new jobs while skipping duplicates by identity fields or URL."""
        if not jobs:
            logger.info("No jobs to save")
            return 0

        existing_identities, existing_urls = await self._fetch_existing_keys(jobs)
        seen_identities: set[tuple[str, str, str]] = set(existing_identities)
        seen_urls: set[str] = set(existing_urls)
        saved_count = 0

        for job in jobs:
            title = _truncate(job.title, 500)
            company = _truncate(job.company, 255)
            job_url = _truncate(job.apply_link, 2048)
            if not title or not company or not job_url:
                continue

            identity = self._normalize_values(company, title, job_url)
            normalized_url = job_url.lower()
            if identity in seen_identities or normalized_url in seen_urls:
                logger.debug(
                    "Skipping duplicate job: company=%s title=%s job_url=%s",
                    company,
                    title,
                    job_url,
                )
                continue

            seen_identities.add(identity)
            seen_urls.add(normalized_url)

            clean_description = _strip_html(job.description)
            combined_text = f"{title}\n{clean_description or ''}"
            classification = classify_and_score_job(
                title=title,
                location=job.location,
                description=clean_description or job.description,
                raw_experience=job.experience,
                posted_date=job.posted_date,
                existing_skills=job.skills,
            )
            education = _truncate(job.education, 255) or extract_education_from_text(combined_text)

            record = JobRecord(
                title=title,
                company=company,
                location=_truncate(job.location, 255) or "Remote",
                experience=_truncate(classification.experience_label, 255),
                salary=_truncate(job.salary, 255),
                education=education,
                description=clean_description or job.description,
                skills=classification.skills or None,
                job_url=job_url,
                source=_truncate(job.source, 100) or "unknown",
                posted_date=_truncate(job.posted_date, 100),
                category=job.category or classification.category,
                experience_level=job.experience_level or classification.experience_level,
                location_type=job.location_type or classification.location_type,
                india_eligible=classification.india_eligible if job.india_eligible is None else job.india_eligible,
                job_type=job.job_type or classification.job_type,
                status=job.status or classification.status,
                relevance_score=classification.relevance_score if job.relevance_score is None else job.relevance_score,
                match_explanation=job.match_explanation or classification.match_explanation,
            )
            self._session.add(record)
            saved_count += 1

        if saved_count:
            try:
                await self._session.commit()
            except IntegrityError as exc:
                await self._session.rollback()
                logger.exception("Failed to commit jobs: %s", exc)
                raise
            logger.info("Saved %d jobs to the database", saved_count)
        else:
            logger.info("No new jobs to save")

        return saved_count

    async def get_all_jobs(
        self,
        skip: int = 0,
        limit: int = 100,
        search: str | None = None,
        source: str | None = None,
        company: str | None = None,
        experience: str | None = None,
        location: str | None = None,
        job_type: str | None = None,
        category: str | None = None,
        fresher_only: bool | None = None,
        include_excluded: bool = False,
    ) -> list[Job]:
        """Return stored jobs as domain models with filtering, ranking, and pagination."""
        statement = select(JobRecord)

        if not include_excluded:
            statement = statement.where(JobRecord.status != "excluded")

        if search and search.strip():
            term = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    JobRecord.title.ilike(term),
                    JobRecord.company.ilike(term),
                    JobRecord.location.ilike(term),
                    JobRecord.description.ilike(term),
                )
            )
        if source and source.strip():
            statement = statement.where(func.lower(JobRecord.source) == source.strip().lower())
        if company and company.strip():
            statement = statement.where(JobRecord.company.ilike(f"%{company.strip()}%"))

        if experience and experience.strip():
            exp_norm = experience.strip().lower()
            if exp_norm in {"fresher", "0-1", "0-2", "senior", "not_specified"}:
                if exp_norm == "fresher":
                    statement = statement.where(JobRecord.experience_level.in_(["fresher", "0-1"]))
                else:
                    statement = statement.where(JobRecord.experience_level == exp_norm)
            else:
                statement = statement.where(JobRecord.experience.ilike(f"%{experience.strip()}%"))

        if location and location.strip():
            loc_norm = location.strip().lower()
            if loc_norm == "india":
                statement = statement.where(
                    or_(
                        JobRecord.location_type.in_(["india", "remote_india"]),
                        JobRecord.location.ilike("%india%"),
                        JobRecord.india_eligible.is_(True),
                    )
                )
            elif loc_norm == "remote":
                statement = statement.where(
                    or_(
                        JobRecord.location_type.in_(["remote_india", "remote_global", "remote_unspecified"]),
                        JobRecord.location.ilike("%remote%"),
                    )
                )
            elif loc_norm in {"onsite", "on-site"}:
                statement = statement.where(
                    JobRecord.location_type == "india",
                    ~JobRecord.location.ilike("%remote%"),
                )
            else:
                statement = statement.where(JobRecord.location.ilike(f"%{location.strip()}%"))

        if job_type and job_type.strip():
            statement = statement.where(func.lower(JobRecord.job_type) == job_type.strip().lower())

        if category and category.strip():
            statement = statement.where(func.lower(JobRecord.category) == category.strip().lower())

        if fresher_only:
            statement = statement.where(
                JobRecord.experience_level.in_(["fresher", "0-1", "0-2", "not_specified"]),
                JobRecord.status != "excluded",
            )

        statement = (
            statement.order_by(JobRecord.relevance_score.desc(), JobRecord.id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self._session.execute(statement)
        records = result.scalars().all()

        return [self._to_domain(record) for record in records]

    async def get_job_by_id(self, job_id: int) -> Job | None:
        """Return a single job domain model by primary key."""
        record = await self.get_by_id(job_id)
        return self._to_domain(record) if record is not None else None

    async def get_job_records(self, skip: int = 0, limit: int = 100) -> list[JobRecord]:
        """Return raw job records for internal matching and analysis."""
        statement = select(JobRecord).order_by(JobRecord.id.desc()).offset(skip).limit(limit)
        result = await self._session.execute(statement)
        return list(result.scalars().all())

    async def get_by_id(self, job_id: int) -> JobRecord | None:
        statement = select(JobRecord).where(JobRecord.id == job_id)
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_url(self, job_url: str) -> JobRecord | None:
        statement = select(JobRecord).where(JobRecord.job_url == job_url)
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def create_job(
        self,
        title: str,
        company: str,
        job_url: str,
        source: str,
        location: str | None = None,
        description: str | None = None,
        experience: str | None = None,
        salary: str | None = None,
        skills: list[str] | None = None,
        posted_date: str | None = None,
    ) -> JobRecord:
        record = JobRecord(
            title=title,
            company=company,
            location=location,
            experience=experience,
            salary=salary,
            description=description,
            job_url=job_url,
            source=source,
            skills=skills,
            posted_date=posted_date,
        )
        self._session.add(record)
        try:
            await self._session.commit()
            await self._session.refresh(record)
        except IntegrityError:
            await self._session.rollback()
            logger.exception("Failed to create job record")
            raise
        return record

    async def create_many(self, jobs: list[Job]) -> int:
        return await self.save_jobs(jobs)

    async def update_job(self, job_id: int, updates: dict[str, Any]) -> JobRecord | None:
        record = await self.get_by_id(job_id)
        if record is None:
            return None

        for key, value in updates.items():
            if hasattr(record, key):
                setattr(record, key, value)

        try:
            await self._session.commit()
            await self._session.refresh(record)
        except IntegrityError:
            await self._session.rollback()
            logger.exception("Failed to update job record")
            raise

        return record

    async def delete_job(self, job_id: int) -> bool:
        record = await self.get_by_id(job_id)
        if record is None:
            return False

        await self._session.delete(record)
        await self._session.commit()
        return True

    async def job_exists(self, company: str, title: str, apply_link: str) -> bool:
        """Return whether a job with the same identity already exists."""
        statement = select(JobRecord).where(
            func.lower(JobRecord.company) == company.strip().lower(),
            func.lower(JobRecord.title) == title.strip().lower(),
            func.lower(JobRecord.job_url) == apply_link.strip().lower(),
        )
        result = await self._session.execute(statement)
        return result.scalar_one_or_none() is not None

    async def _fetch_existing_keys(
        self, jobs: list[Job]
    ) -> tuple[set[tuple[str, str, str]], set[str]]:
        """Fetch normalized identities and URLs already stored in the database."""
        urls = list({job.apply_link.strip().lower()[:2048] for job in jobs if job.apply_link.strip()})
        if not urls:
            return set(), set()

        identities: set[tuple[str, str, str]] = set()
        existing_urls: set[str] = set()
        chunk_size = 200

        for start in range(0, len(urls), chunk_size):
            chunk = urls[start : start + chunk_size]
            statement = select(
                JobRecord.company,
                JobRecord.title,
                JobRecord.job_url,
            ).where(func.lower(JobRecord.job_url).in_(chunk))
            result = await self._session.execute(statement)
            for company, title, job_url in result.all():
                identities.add(self._normalize_values(company, title, job_url))
                existing_urls.add(job_url.strip().lower())

        return identities, existing_urls

    @staticmethod
    def _to_domain(record: JobRecord) -> Job:
        return Job(
            id=record.id,
            title=record.title,
            company=record.company,
            location=record.location or "",
            experience=record.experience or "Not Specified",
            experience_level=record.experience_level,
            salary=record.salary,
            education=record.education,
            description=record.description,
            skills=record.skills,
            category=record.category,
            location_type=record.location_type,
            india_eligible=record.india_eligible,
            job_type=record.job_type,
            status=record.status,
            relevance_score=record.relevance_score,
            match_explanation=record.match_explanation,
            apply_link=record.job_url,
            source=record.source,
            posted_date=record.posted_date,
            created_at=record.created_at,
        )

    @staticmethod
    def _normalize_values(company: str, title: str, apply_link: str) -> tuple[str, str, str]:
        return (
            company.strip().lower(),
            title.strip().lower(),
            apply_link.strip().lower(),
        )

    @staticmethod
    def _normalize_identity(job: Job) -> tuple[str, str, str]:
        """Normalize job identity fields for duplicate detection."""
        return JobRepository._normalize_values(job.company, job.title, job.apply_link)
