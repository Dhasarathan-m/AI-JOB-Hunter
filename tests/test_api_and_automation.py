import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app import app
from backend.database.base import Base
from backend.database.job_repository import JobRepository
from backend.database.session import create_engine_for_url, get_db
from backend.models.job import Job
from backend.models.schemas import ScrapeRunResponse
from backend.services.automation_service import AutomationService


class ApiAndAutomationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_engine_for_url("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        async with self.session_factory() as session:
            repo = JobRepository(session)
            await repo.save_jobs(
                [
                    Job(
                        title="Junior SOC Analyst",
                        company="SecIndia",
                        location="Bengaluru, India",
                        description="Fresher 0-1 years SIEM Linux Python",
                        apply_link="https://example.com/jobs/soc-in",
                        source="greenhouse",
                    ),
                    Job(
                        title="NOC Engineer L1",
                        company="NetOps",
                        location="Remote - India",
                        description="Entry level networking CCNA",
                        apply_link="https://example.com/jobs/noc-in",
                        source="lever",
                    ),
                    Job(
                        title="Junior Python Developer",
                        company="PyCloud",
                        location="Remote (Worldwide)",
                        description="0-2 years experience, freshers welcome. Python FastAPI SQL.",
                        apply_link="https://example.com/jobs/py-remote",
                        source="remotive",
                    ),
                    Job(
                        title="IT Support Engineer",
                        company="DeskTech",
                        location="Hyderabad, India",
                        description="Technical support for Windows and Linux",
                        apply_link="https://example.com/jobs/it-in",
                        source="jobicy",
                    ),
                    Job(
                        title="Senior Security Architect",
                        company="USCorp",
                        location="US Only",
                        description="Requires 7+ years experience",
                        apply_link="https://example.com/jobs/sr-us",
                        source="remoteok",
                    ),
                ]
            )

        async def _override_get_db():
            async with self.session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = _override_get_db

    async def asyncTearDown(self):
        app.dependency_overrides.clear()
        await self.engine.dispose()

    def test_jobs_api_filters_validation_and_excel_export(self):
        client = TestClient(app)

        # Default returns active suitable jobs only (4, excludes Senior US Only)
        r_all = client.get("/api/v1/jobs")
        self.assertEqual(r_all.status_code, 200)
        self.assertEqual(len(r_all.json()), 4)

        # Category filter
        r_net = client.get("/api/v1/jobs", params={"category": "networking", "fresher_only": "true"})
        self.assertEqual(r_net.status_code, 200)
        self.assertEqual(len(r_net.json()), 1)
        self.assertEqual(r_net.json()[0]["title"], "NOC Engineer L1")

        # Experience + India location filter
        r_fresher_in = client.get("/api/v1/jobs", params={"experience": "fresher", "location": "India"})
        self.assertEqual(r_fresher_in.status_code, 200)
        self.assertGreaterEqual(len(r_fresher_in.json()), 1)

        # Search + remote filter
        r_py_rem = client.get("/api/v1/jobs", params={"search": "python", "location": "remote"})
        self.assertEqual(r_py_rem.status_code, 200)
        self.assertEqual(len(r_py_rem.json()), 1)
        self.assertEqual(r_py_rem.json()[0]["title"], "Junior Python Developer")

        # Invalid category returns 422
        r_bad = client.get("/api/v1/jobs", params={"category": "invalid_cat"})
        self.assertEqual(r_bad.status_code, 422)

        # Excel export endpoint returns valid xlsx
        r_export = client.get("/api/v1/jobs/export", params={"fresher_only": "true"})
        self.assertEqual(r_export.status_code, 200)
        wb = load_workbook(io.BytesIO(r_export.content))
        ws = wb.active
        self.assertEqual(ws.cell(1, 2).value, "Title")
        self.assertEqual(ws.max_row, 5)  # 1 header + 4 active rows

    async def test_automation_pipeline_exports_excel_and_avoids_duplicate_notifications(self):
        empty_scrape = ScrapeRunResponse(
            total_found=0,
            total_created=0,
            total_skipped=0,
            total_filtered=0,
            results=[],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            async with self.session_factory() as session:
                with mock.patch("backend.services.automation_service.settings.export_dir", tmpdir), mock.patch(
                    "backend.services.automation_service.ScraperService.run_all",
                    return_value=empty_scrape,
                ):
                    service = AutomationService(session=session)
                    run1 = await service.run_daily_pipeline()
                    run2 = await service.run_daily_pipeline()

                    self.assertEqual(run1["active_fresher_jobs"], 4)
                    self.assertEqual(run1["new_unnotified_jobs"], 4)
                    self.assertTrue(Path(run1["excel_export_path"]).exists())

                    # Second run must not re-notify already notified jobs
                    self.assertEqual(run2["new_unnotified_jobs"], 0)
