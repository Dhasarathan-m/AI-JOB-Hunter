import unittest

from backend.scraper.filters import is_cybersecurity_job
from backend.utils.job_classifier import (
    classify_and_score_job,
    classify_category,
    classify_experience,
    classify_location,
)


class JobClassifierTests(unittest.TestCase):
    def test_fresher_and_0_1_year_detection(self):
        level, label = classify_experience("SOC Analyst L1", "Looking for freshers / 0-1 years experience")
        self.assertEqual(level, "fresher")
        self.assertIn("Fresher", label)

        level2, _ = classify_experience("Junior Python Developer", "1 year of experience in Python and FastAPI")
        self.assertEqual(level2, "0-1")

    def test_eligible_0_2_years_vs_strict_2_plus_years(self):
        level_ok, _ = classify_experience(
            "Associate Software Engineer",
            "0-2 years of experience. Freshers and entry-level graduates are encouraged to apply.",
        )
        self.assertEqual(level_ok, "0-2")

        level_strict, _ = classify_experience(
            "Backend Developer",
            "Minimum 2 years of production experience required.",
        )
        self.assertEqual(level_strict, "senior")

    def test_senior_and_conflicting_junior_rejection(self):
        for title in [
            "Senior Security Engineer",
            "Staff Network Engineer",
            "Principal Python Developer",
            "Tech Lead - Infrastructure",
            "Engineering Manager",
            "Security Architect",
        ]:
            level, _ = classify_experience(title, "")
            self.assertEqual(level, "senior", msg=title)

        # Junior title with explicit 3+ years requirement must be rejected as senior
        level_conflict, _ = classify_experience(
            "Junior Security Analyst",
            "Candidate must have at least 4+ years of SOC experience.",
        )
        self.assertEqual(level_conflict, "senior")

    def test_missing_experience_and_unrelated_numbers(self):
        level, label = classify_experience(
            "Python Developer",
            "Founded in 2026. Salary up to 600000 INR. Notice period 30 days.",
        )
        self.assertEqual(level, "not_specified")
        self.assertEqual(label, "Not Specified")

        level_batch, _ = classify_experience(
            "Python Developer",
            "2026 batch graduates welcome. Salary 6 LPA.",
        )
        self.assertEqual(level_batch, "fresher")

        # Only 2026 year without fresher keyword
        level2, label2 = classify_experience(
            "IT Support Engineer",
            "Posted in 2026. Compensation 50000 per month. 15 days notice.",
        )
        self.assertEqual(level2, "not_specified")
        self.assertEqual(label2, "Not Specified")

    def test_india_remote_and_international_location_detection(self):
        loc_in, eligible_in = classify_location("Bengaluru, Karnataka, India")
        self.assertEqual(loc_in, "india")
        self.assertTrue(eligible_in)

        loc_rem_in, eligible_rem_in = classify_location("Remote - India", "Network Engineer L1")
        self.assertEqual(loc_rem_in, "remote_india")
        self.assertTrue(eligible_rem_in)

        loc_world, eligible_world = classify_location("Remote", "Python Developer", "Work from anywhere worldwide.")
        self.assertEqual(loc_world, "remote_global")
        self.assertTrue(eligible_world)

        loc_us, eligible_us = classify_location("US Only", "Security Analyst")
        self.assertEqual(loc_us, "international_restricted")
        self.assertFalse(eligible_us)

        loc_remote_us, eligible_remote_us = classify_location(
            "Remote",
            "IT Support Engineer",
            "Applicants must be authorized to work in the United States.",
        )
        self.assertEqual(loc_remote_us, "international_restricted")
        self.assertFalse(eligible_remote_us)

        loc_city_intl, eligible_city_intl = classify_location("London, UK", "Junior QA Engineer")
        self.assertEqual(loc_city_intl, "international_restricted")
        self.assertFalse(eligible_city_intl)

    def test_categories_and_false_positive_prevention(self):
        self.assertEqual(classify_category("SOC Analyst L1"), "cybersecurity")
        self.assertEqual(classify_category("NOC Engineer L1"), "networking")
        self.assertEqual(classify_category("Desktop Support Engineer"), "it_support")
        self.assertEqual(classify_category("Junior Python Developer"), "python_dev")
        self.assertEqual(classify_category("Graduate Engineer Trainee"), "other_fresher")
        self.assertEqual(classify_category("Associate Society Marketing Manager"), "excluded")
        self.assertEqual(classify_category("Partnerships Operations Associate"), "excluded")
        self.assertFalse(is_cybersecurity_job("Associate Society Marketing Manager"))

    def test_full_classification_ranking_and_exclusions(self):
        good = classify_and_score_job(
            title="Junior SOC Analyst",
            location="Hyderabad, India",
            description="Fresher 0-1 years experience with SIEM, Python, and Linux.",
        )
        self.assertEqual(good.status, "active")
        self.assertGreaterEqual(good.relevance_score, 80)
        self.assertIn("Experience:", good.match_explanation)

        bad = classify_and_score_job(
            title="Senior Security Engineer",
            location="US Only",
            description="Requires 5+ years of experience.",
        )
        self.assertEqual(bad.status, "excluded")
        self.assertLessEqual(bad.relevance_score, 25)
