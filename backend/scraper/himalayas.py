"""Himalayas public API job scraper."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from backend.models.job import Job
from backend.scraper.base import BaseScraper

logger = logging.getLogger(__name__)

HIMALAYAS_API_URL = "https://himalayas.app/jobs/api"


class HimalayasScraper(BaseScraper):
    """Fetch remote job listings from the Himalayas public JSON API."""

    source_name = "himalayas"

    async def scrape(self) -> list[Job]:
        """Fetch jobs from Himalayas and normalize them into Job models."""
        logger.info("Fetching Himalayas jobs from %s", HIMALAYAS_API_URL)
        try:
            payload = await self.fetch_json(HIMALAYAS_API_URL, params={"limit": 50})
        except Exception as exc:
            logger.error("Himalayas request failed: %s", exc)
            return []

        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            logger.warning("Unexpected Himalayas payload format")
            return []

        jobs: list[Job] = []
        for item in payload["jobs"]:
            job = self._to_job_model(item)
            if job is not None:
                jobs.append(job)

        logger.info("Himalayas scrape completed: %d jobs parsed", len(jobs))
        return jobs

    def _to_job_model(self, item: Any) -> Job | None:
        if not isinstance(item, dict):
            return None

        title = self.normalize_text(item.get("title"))
        company = self.normalize_text(item.get("companyName"))
        apply_link = self.normalize_text(item.get("applicationLink") or item.get("guid"))
        if not title or not company or not apply_link:
            return None

        restrictions = item.get("locationRestrictions")
        if isinstance(restrictions, list) and restrictions:
            cleaned_loc = ", ".join(str(loc).strip() for loc in restrictions if str(loc).strip())
            location = f"Remote - {cleaned_loc}" if cleaned_loc else "Remote (Worldwide)"
        else:
            location = "Remote (Worldwide)"

        seniority = item.get("seniority")
        experience = (
            ", ".join(str(s).strip() for s in seniority if str(s).strip())
            if isinstance(seniority, list) and seniority
            else self.normalize_text(seniority)
        )

        pub_date = item.get("pubDate")
        posted_date: str | None = None
        if isinstance(pub_date, (int, float)) and pub_date > 0:
            try:
                posted_date = datetime.fromtimestamp(pub_date, tz=timezone.utc).isoformat()
            except (OverflowError, OSError, ValueError):
                posted_date = None
        elif isinstance(pub_date, str):
            posted_date = self.normalize_text(pub_date)

        salary_min = item.get("minSalary")
        salary_max = item.get("maxSalary")
        currency = self.normalize_text(item.get("currency")) or ""
        salary: str | None = None
        if salary_min and salary_max:
            salary = f"{currency} {salary_min}-{salary_max}".strip()

        return self.create_job(
            title=title,
            company=company,
            apply_link=apply_link,
            source=self.source_name,
            location=location,
            description=self.normalize_text(item.get("description") or item.get("excerpt")),
            experience=experience,
            salary=salary,
            posted_date=posted_date,
        )
