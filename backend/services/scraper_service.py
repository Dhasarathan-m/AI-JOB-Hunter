"""Service layer for orchestrating job scraping from multiple providers."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.database.job_repository import JobRepository
from backend.database.session import AsyncSessionLocal
from backend.models.job import Job
from backend.models.schemas import ScrapeRunResponse, ScrapeSourceResult
from backend.scraper.base import BaseScraper
from backend.scraper.filters import is_suitable_fresher_job
from backend.scraper.manager import ScraperManager

logger = logging.getLogger(__name__)


class ScraperService:
    """Coordinate scraping operations, filtering, deduplication, and persistence."""

    def __init__(self, session: AsyncSession | None = None, scrapers: list[BaseScraper] | None = None) -> None:
        """Initialize the service with an optional session and a list of scrapers."""
        self._session = session
        self._scrapers = scrapers

    async def run_all(self, include_playwright: bool = False) -> ScrapeRunResponse:
        """Run configured scrapers, filter, deduplicate, save new jobs, and return a summary."""
        manager = ScraperManager(
            scrapers=self._scrapers,
            include_playwright=include_playwright,
        )
        scraper_runs = await manager.run_with_details()

        total_found = 0
        total_filtered = 0
        total_created = 0
        total_skipped = 0
        results: list[ScrapeSourceResult] = []

        seen_keys: set[tuple[str, str, str]] = set()
        seen_urls: set[str] = set()

        async with self._get_session() as session:
            repository = JobRepository(session)

            for scraper, raw_jobs, error in scraper_runs:
                source_name = getattr(scraper, "source_name", scraper.__class__.__name__.lower())
                company_name = self._extract_company(scraper, source_name)
                found_count = len(raw_jobs)
                total_found += found_count

                if settings.scrape_filter_cybersecurity_only:
                    relevant_jobs = [
                        job
                        for job in raw_jobs
                        if is_suitable_fresher_job(
                            job.title,
                            job.location,
                            job.description,
                            job.experience,
                        )
                    ]
                else:
                    relevant_jobs = list(raw_jobs)

                filtered_count = found_count - len(relevant_jobs)
                total_filtered += filtered_count

                deduped_for_source: list[Job] = []
                in_batch_dups = 0
                for job in relevant_jobs:
                    key = (
                        job.company.lower().strip(),
                        job.title.lower().strip(),
                        job.apply_link.lower().strip(),
                    )
                    norm_url = job.apply_link.lower().strip()
                    if key in seen_keys or norm_url in seen_urls:
                        in_batch_dups += 1
                        continue
                    seen_keys.add(key)
                    seen_urls.add(norm_url)
                    deduped_for_source.append(job)

                created_count = 0
                if deduped_for_source:
                    created_count = await repository.save_jobs(deduped_for_source)

                skipped_count = in_batch_dups + (len(deduped_for_source) - created_count)
                total_created += created_count
                total_skipped += skipped_count

                results.append(
                    ScrapeSourceResult(
                        source=source_name,
                        company=company_name,
                        jobs_found=found_count,
                        jobs_created=created_count,
                        jobs_skipped=skipped_count,
                        jobs_filtered=filtered_count,
                        error=error,
                    )
                )

        logger.info("Persisted %d jobs through the repository", total_created)

        return ScrapeRunResponse(
            total_found=total_found,
            total_created=total_created,
            total_skipped=total_skipped,
            total_filtered=total_filtered,
            results=results,
        )

    @staticmethod
    def _deduplicate_jobs(jobs: Iterable[Job]) -> list[Job]:
        """Remove jobs that share the same company, title, and apply link."""
        seen: set[tuple[str, str, str]] = set()
        seen_urls: set[str] = set()
        deduped: list[Job] = []

        for job in jobs:
            key = (
                job.company.lower().strip(),
                job.title.lower().strip(),
                job.apply_link.lower().strip(),
            )
            norm_url = job.apply_link.lower().strip()
            if key in seen or norm_url in seen_urls:
                continue
            seen.add(key)
            seen_urls.add(norm_url)
            deduped.append(job)

        return deduped

    @asynccontextmanager
    async def _get_session(self) -> AsyncIterator[AsyncSession]:
        """Yield the configured session or open and close a new session."""
        if self._session is not None:
            yield self._session
            return

        async with AsyncSessionLocal() as session:
            yield session

    @staticmethod
    def _extract_company(scraper: BaseScraper, fallback: str = "unknown") -> str:
        """Extract the scraper's configured company name when available."""
        target = getattr(scraper, "_target", None)
        if target is None:
            return fallback
        company = getattr(target, "company", None)
        return str(company) if company is not None else fallback
