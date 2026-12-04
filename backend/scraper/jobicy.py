"""Jobicy public API job scraper."""

from __future__ import annotations

import logging
from typing import Any

from backend.models.job import Job
from backend.scraper.base import BaseScraper

logger = logging.getLogger(__name__)

JOBICY_API_URL = "https://jobicy.com/api/v2/remote-jobs"


class JobicyScraper(BaseScraper):
    """Fetch remote job listings from the Jobicy public JSON API."""

    source_name = "jobicy"

    async def scrape(self) -> list[Job]:
        """Fetch jobs from Jobicy and normalize them into Job models."""
        logger.info("Fetching Jobicy jobs from %s", JOBICY_API_URL)
        try:
            payload = await self.fetch_json(JOBICY_API_URL, params={"count": 50})
        except Exception as exc:
            logger.error("Jobicy request failed: %s", exc)
            return []

        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            logger.warning("Unexpected Jobicy payload format")
            return []

        jobs: list[Job] = []
        for item in payload["jobs"]:
            job = self._to_job_model(item)
            if job is not None:
                jobs.append(job)

        logger.info("Jobicy scrape completed: %d jobs parsed", len(jobs))
        return jobs

    def _to_job_model(self, item: Any) -> Job | None:
        if not isinstance(item, dict):
            return None

        title = self.normalize_text(item.get("jobTitle"))
        company = self.normalize_text(item.get("companyName"))
        apply_link = self.normalize_text(item.get("url"))
        if not title or not company or not apply_link:
            return None

        geo = self.normalize_text(item.get("jobGeo")) or "Anywhere"
        location = f"Remote ({geo})" if "remote" not in geo.lower() else geo

        salary_min = item.get("salaryMin")
        salary_max = item.get("salaryMax")
        currency = self.normalize_text(item.get("salaryCurrency")) or ""
        salary: str | None = None
        if salary_min and salary_max:
            salary = f"{currency} {salary_min}-{salary_max}".strip()
        elif salary_min:
            salary = f"{currency} {salary_min}+".strip()

        return self.create_job(
            title=title,
            company=company,
            apply_link=apply_link,
            source=self.source_name,
            location=location,
            description=self.normalize_text(item.get("jobDescription") or item.get("jobExcerpt")),
            experience=self.normalize_text(item.get("jobLevel")),
            salary=salary,
            posted_date=self.normalize_text(item.get("pubDate")),
        )
