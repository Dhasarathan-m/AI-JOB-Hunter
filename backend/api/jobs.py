"""API routes for job-related operations."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.job_repository import JobRepository
from backend.database.session import get_db
from backend.excel.exporter import build_jobs_workbook_bytes
from backend.models.job import Job

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["jobs"])

_VALID_CATEGORIES = {"cybersecurity", "networking", "it_support", "python_dev", "other_fresher", "other"}
_VALID_EXPERIENCES = {"fresher", "0-1", "0-2", "not_specified", "senior"}
_VALID_JOB_TYPES = {"full_time", "internship", "contract", "trainee"}


@router.get("", response_model=list[Job], summary="List discovered jobs")
async def get_jobs(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    search: str | None = Query(default=None, max_length=200),
    source: str | None = Query(default=None, max_length=100),
    company: str | None = Query(default=None, max_length=255),
    experience: str | None = Query(default=None, max_length=50),
    location: str | None = Query(default=None, max_length=100),
    job_type: str | None = Query(default=None, max_length=50),
    category: str | None = Query(default=None, max_length=50),
    fresher_only: bool | None = Query(default=None),
    include_excluded: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> list[Job]:
    """Return jobs stored in the database with optional filtering and pagination."""
    normalized_category = category.strip().lower() if category and category.strip() else None
    if normalized_category and normalized_category not in _VALID_CATEGORIES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid category '{category}'. Allowed: {sorted(_VALID_CATEGORIES)}",
        )

    normalized_experience = experience.strip().lower() if experience and experience.strip() else None
    if normalized_experience and normalized_experience not in _VALID_EXPERIENCES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid experience '{experience}'. Allowed: {sorted(_VALID_EXPERIENCES)}",
        )

    normalized_job_type = job_type.strip().lower() if job_type and job_type.strip() else None
    if normalized_job_type and normalized_job_type not in _VALID_JOB_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid job_type '{job_type}'. Allowed: {sorted(_VALID_JOB_TYPES)}",
        )

    repository = JobRepository(db)

    try:
        jobs = await repository.get_all_jobs(
            skip=skip,
            limit=limit,
            search=search,
            source=source,
            company=company,
            experience=normalized_experience,
            location=location,
            job_type=normalized_job_type,
            category=normalized_category,
            fresher_only=fresher_only,
            include_excluded=include_excluded,
        )
    except Exception as exc:
        logger.exception("Failed to retrieve jobs")
        raise HTTPException(status_code=500, detail="Unable to fetch jobs") from exc

    return jobs


@router.get("/export", summary="Export filtered jobs to Excel (.xlsx)")
async def export_jobs_excel(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=1000),
    search: str | None = Query(default=None, max_length=200),
    source: str | None = Query(default=None, max_length=100),
    company: str | None = Query(default=None, max_length=255),
    experience: str | None = Query(default=None, max_length=50),
    location: str | None = Query(default=None, max_length=100),
    job_type: str | None = Query(default=None, max_length=50),
    category: str | None = Query(default=None, max_length=50),
    fresher_only: bool | None = Query(default=None),
    include_excluded: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Export matching jobs to an Excel (.xlsx) download."""
    jobs = await get_jobs(
        skip=skip,
        limit=limit,
        search=search,
        source=source,
        company=company,
        experience=experience,
        location=location,
        job_type=job_type,
        category=category,
        fresher_only=fresher_only,
        include_excluded=include_excluded,
        db=db,
    )
    workbook_bytes = build_jobs_workbook_bytes(jobs)
    return Response(
        content=workbook_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="ai_job_hunter_jobs.xlsx"'},
    )


@router.get("/{job_id}", response_model=Job, summary="Get job details")
async def get_job_detail(
    job_id: int,
    db: AsyncSession = Depends(get_db),
) -> Job:
    """Return a single job listing by ID."""
    repository = JobRepository(db)
    job = await repository.get_job_by_id(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
