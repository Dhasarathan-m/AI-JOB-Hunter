from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class Job(BaseModel):
    """Represents a job listing."""

    id: Optional[int] = None
    title: str
    company: str
    location: str
    experience: Optional[str] = None
    experience_level: Optional[str] = None
    salary: Optional[str] = None
    education: Optional[str] = None
    description: Optional[str] = None
    skills: Optional[list[str]] = None
    category: Optional[str] = None
    location_type: Optional[str] = None
    india_eligible: Optional[bool] = None
    job_type: Optional[str] = None
    status: Optional[str] = None
    relevance_score: Optional[int] = None
    match_explanation: Optional[str] = None
    apply_link: str
    source: str
    posted_date: Optional[str] = None
    created_at: Optional[datetime] = None
