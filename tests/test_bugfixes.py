import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest import mock

from docx import Document
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.config import Settings
from backend.database.base import Base
from backend.database.config import normalize_database_url
from backend.database.job_repository import JobRepository
from backend.database.session import create_engine_for_url
from backend.models.job import Job
from backend.scraper.greenhouse import GreenhouseScraper
from backend.scraper.lever import LeverScraper
from backend.scraper.rss import RssScraper
from backend.scraper.targets import GreenhouseTarget, LeverTarget, RssTarget
from backend.services.resume_service import ResumeMatchService
from backend.services.scraper_service import ScraperService
from backend.utils.resume_parser import ResumeParser


class DummySourceScraper:
    def __init__(self, source_name: str, company: str, jobs: list[Job]):
        self.source_name = source_name
        self.enabled = True
        self._target = SimpleNamespace(company=company)
        self._jobs = jobs

    async def scrape(self) -> list[Job]:
        return self._jobs


class BugfixRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_engine_for_url("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def asyncTearDown(self):
        await self.engine.dispose()

    def test_normalize_database_url_for_render_postgres_and_sqlite(self):
        pg_url, pg_args = normalize_database_url(
            "postgres://user:pass@host:5432/db?sslmode=require&channel_binding=require"
        )
        self.assertEqual(pg_url, "postgresql+asyncpg://user:pass@host:5432/db")
        self.assertEqual(pg_args, {"ssl": "require"})

        pg2_url, _ = normalize_database_url("postgresql://user:pass@host:5432/db")
        self.assertEqual(pg2_url, "postgresql+asyncpg://user:pass@host:5432/db")

        sqlite_url, sqlite_args = normalize_database_url("sqlite:///./data/test.db")
        self.assertEqual(sqlite_url, "sqlite+aiosqlite:///./data/test.db")
        self.assertEqual(sqlite_args, {"timeout": 30})

    def test_settings_parses_comma_separated_cors_and_ignores_extra_env(self):
        cfg = Settings(
            cors_allowed_origins="https://app.vercel.app, http://localhost:3000",
            GEMINI_API_KEY="test-key",
        )
        self.assertEqual(
            cfg.cors_allowed_origins,
            ["https://app.vercel.app", "http://localhost:3000"],
        )

    async def test_greenhouse_and_lever_scrapers_build_valid_jobs(self):
        gh = GreenhouseScraper(GreenhouseTarget(board_token="cloudflare", company="Cloudflare"))
        gh_payload = {
            "jobs": [
                {
                    "title": "Security Engineer",
                    "absolute_url": "https://boards.greenhouse.io/cloudflare/jobs/123",
                    "location": {"name": None},
                    "content": "<p>Python AWS SIEM</p>",
                    "updated_at": "2026-11-01T00:00:00Z",
                }
            ]
        }
        with mock.patch.object(gh, "fetch_json", return_value=gh_payload):
            gh_jobs = await gh.scrape()

        self.assertEqual(len(gh_jobs), 1)
        self.assertEqual(gh_jobs[0].apply_link, "https://boards.greenhouse.io/cloudflare/jobs/123")
        self.assertEqual(gh_jobs[0].location, "Remote")

        lever = LeverScraper(LeverTarget(slug="example", company="ExampleSec"))
        lever_payload = [
            {
                "text": "AppSec Engineer",
                "hostedUrl": "https://jobs.lever.co/example/456",
                "categories": {},
                "descriptionPlain": "OWASP Python",
            }
        ]
        with mock.patch.object(lever, "fetch_json", return_value=lever_payload):
            lever_jobs = await lever.scrape()

        self.assertEqual(len(lever_jobs), 1)
        self.assertEqual(lever_jobs[0].apply_link, "https://jobs.lever.co/example/456")
        self.assertEqual(lever_jobs[0].location, "Remote")

    async def test_rss_scraper_builds_valid_jobs(self):
        rss = RssScraper(RssTarget(url="https://example.com/feed.xml", company="SecCorp"))
        fake_feed = SimpleNamespace(
            bozo=False,
            entries=[
                SimpleNamespace(
                    title="SOC Analyst",
                    link="https://example.com/jobs/1",
                    summary="Incident response and SIEM",
                    published="2026-11-01",
                )
            ],
        )
        with mock.patch("backend.scraper.rss.feedparser.parse", return_value=fake_feed):
            jobs = await rss.scrape()

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].apply_link, "https://example.com/jobs/1")
        self.assertEqual(jobs[0].location, "Remote")

    async def test_scraper_service_filters_deduplicates_and_persists(self):
        jobs_a = [
            Job(
                title="Junior Security Engineer",
                company="Cloudflare",
                location="Remote (India)",
                description="0-1 years experience. Looking for Python, AWS, and SIEM expertise.",
                apply_link="https://example.com/jobs/sec-1",
                source="greenhouse",
            ),
            Job(
                title="Senior Security Engineer",
                company="Cloudflare",
                location="Remote (India)",
                description="Requires 5+ years of experience.",
                apply_link="https://example.com/jobs/sec-senior",
                source="greenhouse",
            ),
            Job(
                title="Account Executive",
                company="Cloudflare",
                location="Remote",
                description="Quota carrying sales role.",
                apply_link="https://example.com/jobs/sales-1",
                source="greenhouse",
            ),
        ]
        jobs_b = [
            Job(
                title="Junior Security Engineer",
                company="cloudflare",
                location="Remote (India)",
                description="Duplicate job from another source.",
                apply_link="HTTPS://EXAMPLE.COM/jobs/sec-1",
                source="career_page",
            ),
        ]

        async with self.session_factory() as session:
            service = ScraperService(
                session=session,
                scrapers=[
                    DummySourceScraper("greenhouse", "Cloudflare", jobs_a),
                    DummySourceScraper("career_page", "Cloudflare", jobs_b),
                ],
            )
            first_run = await service.run_all()
            second_run = await service.run_all()

            repo = JobRepository(session)
            stored = await repo.get_all_jobs()

        self.assertEqual(first_run.total_found, 4)
        self.assertEqual(first_run.total_filtered, 2)
        self.assertEqual(first_run.total_created, 1)
        self.assertEqual(first_run.total_skipped, 1)
        self.assertEqual(len(first_run.results), 2)
        self.assertEqual(second_run.total_created, 0)
        self.assertEqual(second_run.total_skipped, 2)
        self.assertEqual(len(stored), 1)
        self.assertIsNotNone(stored[0].id)
        self.assertEqual(stored[0].category, "cybersecurity")
        self.assertIn("Python", stored[0].skills or [])

    async def test_resume_upload_and_matching_against_scraped_jobs(self):
        doc = Document()
        doc.add_paragraph("Jane Security")
        doc.add_paragraph("jane@sec.example")
        doc.add_paragraph("Skills: Python, AWS, SIEM, Incident Response")
        doc.add_paragraph("Experience:")
        doc.add_paragraph("4 years of security engineering experience")
        doc.add_paragraph("Education:")
        doc.add_paragraph("Bachelor of Science in Computer Science")
        buf = BytesIO()
        doc.save(buf)
        buf.seek(0)

        upload = UploadFile(
            filename="jane_resume.docx",
            file=buf,
            headers={"content-type": "application/octet-stream"},
        )

        async with self.session_factory() as session:
            repo = JobRepository(session)
            await repo.save_jobs(
                [
                    Job(
                        title="Junior Cloud Security Engineer",
                        company="Datadog",
                        location="Remote (India)",
                        description="Requires 0-1 years experience with Python, AWS, SIEM, and Docker. Bachelor degree preferred.",
                        apply_link="https://example.com/jobs/cloud-sec",
                        source="greenhouse",
                    )
                ]
            )

            service = ResumeMatchService(session)
            uploaded = await service.upload_resume(upload)
            resume_id = uploaded["resume_id"]
            match_result = await service.match_resume(resume_id)

            self.assertEqual(len(match_result["matches"]), 1)
            first_match = match_result["matches"][0]
            self.assertGreater(first_match["match_score"], 50)
            self.assertIn("python", first_match["matched_skills"])
            self.assertIn("aws", first_match["matched_skills"])
            self.assertIn("docker", first_match["missing_skills"])
            self.assertEqual(first_match["job_title"], "Junior Cloud Security Engineer")

            # Add another job and confirm match_resume picks up the new job instead of returning stale cache
            await repo.save_jobs(
                [
                    Job(
                        title="IAM Engineer",
                        company="Okta",
                        location="Remote",
                        description="Okta, IAM, SAML",
                        apply_link="https://example.com/jobs/iam",
                        source="greenhouse",
                    )
                ]
            )
            updated_match_result = await service.match_resume(resume_id)
            self.assertEqual(len(updated_match_result["matches"]), 2)

            # Verify parser rejects invalid extension
            bad_upload = UploadFile(
                filename="notes.txt",
                file=BytesIO(b"plain text"),
                headers={"content-type": "text/plain"},
            )
            with self.assertRaises(Exception):
                await ResumeParser().parse(bad_upload)
