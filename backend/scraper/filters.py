"""Keyword and candidate-profile filters for scraped job listings."""

from __future__ import annotations

import re

from backend.scraper.targets import CYBERSECURITY_KEYWORDS
from backend.utils.job_classifier import classify_and_score_job


def is_cybersecurity_job(title: str, description: str | None = None) -> bool:
    """Return True when the job title matches security keywords using word boundaries."""
    title_lower = title.lower()
    return any(
        re.search(rf"(?<![a-z0-9]){re.escape(keyword.lower())}(?![a-z0-9])", title_lower)
        for keyword in CYBERSECURITY_KEYWORDS
    )


def is_suitable_fresher_job(
    title: str,
    location: str | None = None,
    description: str | None = None,
    raw_experience: str | None = None,
) -> bool:
    """Return True when a job fits the fresher technical India/Remote profile."""
    classification = classify_and_score_job(
        title=title,
        location=location,
        description=description,
        raw_experience=raw_experience,
    )
    return classification.status == "active"
