"""Remotive public API job scraper."""

from __future__ import annotations

import logging
from typing import Any

from backend.models.job import Job
from backend.scraper.base import BaseScraper

logger = logging.getLogger(__name__)

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"


class RemotiveScraper(BaseScraper):
    """Fetch remote job listings from the Remotive public JSON API."""

    source_name = "remotive"

    async def scrape(self) -> list[Job]:
        """Fetch jobs from Remotive and normalize them into Job models."""
        logger.info("Fetching Remotive jobs from %s", REMOTIVE_API_URL)
        try:
            payload = await self.fetch_json(REMOTIVE_API_URL, params={"limit": 100})
        except Exception as exc:
            logger.error("Remotive request failed: %s", exc)
            return []

        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            logger.warning("Unexpected Remotive payload format")
            return []

        jobs: list[Job] = []
        for item in payload["jobs"]:
            job = self._to_job_model(item)
            if job is not None:
                jobs.append(job)

        logger.info("Remotive scrape completed: %d jobs parsed", len(jobs))
        return jobs

    def _to_job_model(self, item: Any) -> Job | None:
        if not isinstance(item, dict):
            return None

        title = self.normalize_text(item.get("title"))
        company = self.normalize_text(item.get("company_name"))
        apply_link = self.normalize_text(item.get("url"))
        if not title or not company or not apply_link:
            return None

        location = self.normalize_text(item.get("candidate_required_location")) or "Remote"
        if location.lower() in {"worldwide", "anywhere"}:
            location = f"Remote ({location})"
        elif "remote" not in location.lower():
            location = f"Remote - {location}"

        raw_tags = item.get("tags")
        skills = (
            [str(tag).strip() for tag in raw_tags if str(tag).strip()]
            if isinstance(raw_tags, list)
            else None
        )

        return self.create_job(
            title=title,
            company=company,
            apply_link=apply_link,
            source=self.source_name,
            location=location,
            description=self.normalize_text(item.get("description")),
            salary=self.normalize_text(item.get("salary")),
            skills=skills or None,
            posted_date=self.normalize_text(item.get("publication_date")),
        )
