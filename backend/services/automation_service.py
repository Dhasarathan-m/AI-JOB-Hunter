"""Daily automation pipeline: scrape, classify, match resume, export Excel, notify once."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.database.init_db import close_db, init_db
from backend.database.job_repository import JobRecord, JobRepository
from backend.database.resume_repository import ResumeRepository
from backend.database.session import AsyncSessionLocal
from backend.email.notifier import send_new_jobs_digest
from backend.excel.exporter import export_jobs_to_excel_file
from backend.services.resume_service import ResumeMatchService
from backend.services.scraper_service import ScraperService

logger = logging.getLogger(__name__)


class AutomationService:
    """Coordinate scheduled or manual daily job collection, matching, export, and notification."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        self._session = session

    async def run_daily_pipeline(self, include_playwright: bool = False) -> dict[str, Any]:
        """Run the full daily job pipeline and return a structured summary."""
        if self._session is not None:
            return await self._run_with_session(self._session, include_playwright=include_playwright)

        async with AsyncSessionLocal() as session:
            return await self._run_with_session(session, include_playwright=include_playwright)

    async def _run_with_session(self, session: AsyncSession, include_playwright: bool) -> dict[str, Any]:
        scraper_service = ScraperService(session=session)
        scrape_summary = await scraper_service.run_all(include_playwright=include_playwright)

        job_repo = JobRepository(session)
        active_jobs = await job_repo.get_all_jobs(limit=500, fresher_only=True)

        # Match latest uploaded resume if present
        resume_repo = ResumeRepository(session)
        resumes = await resume_repo.list_resumes(limit=1)
        matched_count = 0
        latest_resume_id: int | None = None
        if resumes:
            latest_resume_id = resumes[0].id
            match_service = ResumeMatchService(session)
            match_result = await match_service.match_resume(latest_resume_id)
            matched_count = len(match_result.get("matches", []))

        # Export active fresher jobs to Excel
        export_path = export_jobs_to_excel_file(active_jobs, export_dir=settings.export_dir)

        # Notify only for unnotified active jobs to avoid duplicate notifications
        unnotified_stmt = (
            select(JobRecord)
            .where(JobRecord.status == "active", JobRecord.notified_at.is_(None))
            .order_by(JobRecord.relevance_score.desc(), JobRecord.id.desc())
        )
        unnotified_records = list((await session.execute(unnotified_stmt)).scalars().all())
        unnotified_jobs = [JobRepository._to_domain(r) for r in unnotified_records]

        email_sent = await send_new_jobs_digest(unnotified_jobs)
        if unnotified_records:
            now = datetime.now(timezone.utc)
            for rec in unnotified_records:
                rec.notified_at = now
            await session.commit()

        summary = {
            "scrape": scrape_summary.model_dump(),
            "active_fresher_jobs": len(active_jobs),
            "resume_id_matched": latest_resume_id,
            "resume_matches_count": matched_count,
            "excel_export_path": str(export_path),
            "new_unnotified_jobs": len(unnotified_jobs),
            "email_sent": email_sent,
        }
        logger.info(
            "Daily automation completed: created=%d active=%d exported=%s new_notified=%d",
            scrape_summary.total_created,
            len(active_jobs),
            export_path,
            len(unnotified_jobs),
        )
        return summary


async def daily_scheduler_loop(interval_hours: int = 24) -> None:
    """Optional background scheduler loop controlled by ENABLE_DAILY_SCHEDULER."""
    delay_seconds = max(1, interval_hours) * 3600
    while True:
        try:
            await AutomationService().run_daily_pipeline(include_playwright=False)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Scheduled daily automation run failed")
        await asyncio.sleep(delay_seconds)


async def _cli_main() -> None:
    await init_db()
    try:
        result = await AutomationService().run_daily_pipeline(include_playwright=False)
        print(result)
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(_cli_main())
