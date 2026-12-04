"""Lever job board scraper using the public JSON API."""

import logging

from backend.scraper.base import BaseScraper, ScrapedJob
from backend.scraper.targets import LeverTarget

logger = logging.getLogger(__name__)

LEVER_API_URL = "https://api.lever.co/v0/postings/{slug}"


class LeverScraper(BaseScraper):
    """Fetch jobs from Lever boards via their public postings API."""

    source_name = "lever"

    def __init__(self, target: LeverTarget) -> None:
        self._target = target

    async def scrape(self) -> list[ScrapedJob]:
        """Download and normalize all jobs for the configured Lever company."""
        url = LEVER_API_URL.format(slug=self._target.slug)
        logger.info("Fetching Lever board: %s", self._target.slug)

        payload = await self.fetch_json(url, params={"mode": "json"})

        if not isinstance(payload, list):
            logger.warning("Unexpected Lever response for %s", self._target.slug)
            return []

        jobs: list[ScrapedJob] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            title = self.normalize_text(item.get("text"))
            apply_link = self.normalize_text(item.get("hostedUrl") or item.get("applyUrl"))
            if not title or not apply_link:
                continue

            categories = item.get("categories") or {}
            location = self.normalize_text(
                categories.get("location") if isinstance(categories, dict) else None
            )
            jobs.append(
                self.create_job(
                    title=title,
                    company=self._target.company,
                    apply_link=apply_link,
                    source=self.source_name,
                    location=location or "Remote",
                    description=self.normalize_text(item.get("descriptionPlain") or item.get("description")),
                )
            )

        logger.info("Lever %s: found %d jobs", self._target.company, len(jobs))
        return jobs
