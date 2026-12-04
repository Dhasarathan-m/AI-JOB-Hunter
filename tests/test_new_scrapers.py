import unittest
from unittest import mock

from backend.scraper.himalayas import HimalayasScraper
from backend.scraper.jobicy import JobicyScraper
from backend.scraper.registry import build_scrapers
from backend.scraper.remotive import RemotiveScraper


class NewScrapersTests(unittest.IsolatedAsyncioTestCase):
    async def test_remotive_scraper_normalizes_jobs(self):
        scraper = RemotiveScraper()
        payload = {
            "jobs": [
                {
                    "title": "Junior Python Developer",
                    "company_name": "TestCo",
                    "url": "https://remotive.com/jobs/1",
                    "candidate_required_location": "Worldwide",
                    "description": "Python and FastAPI role",
                    "salary": "$40k",
                    "tags": ["python", "fastapi"],
                    "publication_date": "2026-12-01T00:00:00",
                }
            ]
        }
        with mock.patch.object(scraper, "fetch_json", return_value=payload):
            jobs = await scraper.scrape()

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "remotive")
        self.assertEqual(jobs[0].location, "Remote (Worldwide)")
        self.assertIn("python", jobs[0].skills or [])

    async def test_jobicy_scraper_normalizes_jobs(self):
        scraper = JobicyScraper()
        payload = {
            "jobs": [
                {
                    "jobTitle": "SOC Analyst L1",
                    "companyName": "SecCo",
                    "url": "https://jobicy.com/jobs/10",
                    "jobGeo": "India",
                    "jobDescription": "Entry level SOC analyst",
                    "jobLevel": "Entry Level",
                    "salaryMin": 600000,
                    "salaryMax": 900000,
                    "salaryCurrency": "INR",
                    "pubDate": "2026-12-02T00:00:00+00:00",
                }
            ]
        }
        with mock.patch.object(scraper, "fetch_json", return_value=payload):
            jobs = await scraper.scrape()

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "jobicy")
        self.assertEqual(jobs[0].location, "Remote (India)")
        self.assertEqual(jobs[0].salary, "INR 600000-900000")

    async def test_himalayas_scraper_normalizes_jobs(self):
        scraper = HimalayasScraper()
        payload = {
            "jobs": [
                {
                    "title": "IT Support Engineer",
                    "companyName": "CloudCo",
                    "applicationLink": "https://himalayas.app/jobs/99",
                    "locationRestrictions": [],
                    "description": "Help desk and Linux support",
                    "seniority": ["Entry Level"],
                    "pubDate": 1764720000,
                }
            ]
        }
        with mock.patch.object(scraper, "fetch_json", return_value=payload):
            jobs = await scraper.scrape()

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "himalayas")
        self.assertEqual(jobs[0].location, "Remote (Worldwide)")
        self.assertEqual(jobs[0].experience, "Entry Level")

    def test_registry_registers_verified_sources_and_keeps_placeholders_disabled(self):
        scrapers = build_scrapers(include_playwright=False)
        names = {s.source_name: getattr(s, "enabled", True) for s in scrapers}
        for active in ("remoteok", "remotive", "jobicy", "himalayas", "greenhouse", "lever"):
            self.assertIn(active, names)
        for placeholder in ("linkedin", "indeed", "naukri", "foundit", "wellfound"):
            self.assertFalse(names[placeholder])
