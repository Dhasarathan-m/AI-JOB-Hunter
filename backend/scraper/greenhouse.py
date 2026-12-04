"""Greenhouse job board scraper using the public JSON API."""

import logging

from backend.scraper.base import BaseScraper, ScrapedJob
from backend.scraper.targets import GreenhouseTarget

logger = logging.getLogger(__name__)

GREENHOUSE_API_URL = "https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs"


class GreenhouseScraper(BaseScraper):
    """Fetch jobs from Greenhouse boards via their documented public API.

    Why API instead of Playwright here?
    - Faster and more reliable (no browser overhead)
    - Greenhouse exposes structured JSON intentionally
    - Playwright is reserved for sites without APIs (see career_page.py)
    """

    source_name = "greenhouse"

    def __init__(self, target: GreenhouseTarget) -> None:
        self._target = target

    async def scrape(self) -> list[ScrapedJob]:
        """Download and normalize all jobs for the configured board."""
        url = GREENHOUSE_API_URL.format(board_token=self._target.board_token)
        logger.info("Fetching Greenhouse board: %s", self._target.board_token)

        payload = await self.fetch_json(url, params={"content": "true"})
        if not isinstance(payload, dict):
            logger.warning("Unexpected Greenhouse payload for %s", self._target.board_token)
            return []

        jobs: list[ScrapedJob] = []
        for item in payload.get("jobs", []):
            if not isinstance(item, dict):
                continue
            title = self.normalize_text(item.get("title"))
            apply_link = self.normalize_text(item.get("absolute_url"))
            if not title or not apply_link:
                continue

            location_data = item.get("location") or {}
            location = self.normalize_text(
                location_data.get("name") if isinstance(location_data, dict) else None
            )
            posted_date = self.normalize_text(
                item.get("updated_at") or item.get("first_published")
            )
            jobs.append(
                self.create_job(
                    title=title,
                    company=self._target.company,
                    apply_link=apply_link,
                    source=self.source_name,
                    location=location or "Remote",
                    description=self.normalize_text(item.get("content")),
                    posted_date=posted_date,
                )
            )

        logger.info(
            "Greenhouse %s: found %d jobs",
            self._target.company,
            len(jobs),
        )
        return jobs
