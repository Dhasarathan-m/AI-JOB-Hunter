from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.job_repository import JobRecord, JobRepository
from backend.database.resume_repository import ResumeMatchRecord, ResumeRecord, ResumeRepository
from backend.utils.job_classifier import classify_and_score_job
from backend.utils.resume_parser import ResumeParser
from backend.utils.skill_extractor import (
    extract_education_from_text,
    extract_skills_from_text,
)

logger = logging.getLogger(__name__)


class ResumeMatchService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._parser = ResumeParser()
        self._resume_repository = ResumeRepository(session)
        self._job_repository = JobRepository(session)

    async def upload_resume(self, file: Any) -> dict[str, Any]:
        parsed = await self._parser.parse(file)
        record = await self._resume_repository.create_resume(
            filename=file.filename or "resume",
            content_type=file.content_type or "application/octet-stream",
            parsed_data=parsed,
        )
        return {
            "resume_id": record.id,
            "filename": record.filename,
            "parsed_data": record.parsed_data,
            "created_at": record.created_at.isoformat(),
        }

    async def list_resumes(self) -> list[dict[str, Any]]:
        records = await self._resume_repository.list_resumes()
        return [
            {
                "resume_id": record.id,
                "filename": record.filename,
                "name": record.parsed_data.get("name"),
                "skills": record.parsed_data.get("skills", []),
                "created_at": record.created_at.isoformat(),
            }
            for record in records
        ]

    async def match_resume(self, resume_id: int, refresh: bool = False) -> dict[str, Any]:
        resume = await self._get_resume(resume_id)
        if resume is None:
            raise ValueError("Resume not found")

        jobs = await self._job_repository.get_job_records(limit=200)
        active_jobs = [job for job in jobs if getattr(job, "status", "active") != "excluded"]
        if not active_jobs:
            active_jobs = jobs

        existing_records = await self._get_resume_matches(resume_id)
        existing_by_job_id = {record.job_id: record for record in existing_records}
        jobs_by_id = {job.id: job for job in active_jobs}

        raw_text = str(resume.parsed_data.get("raw_text") or "")
        parsed_skills = {
            skill.lower().strip()
            for skill in resume.parsed_data.get("skills", [])
            if isinstance(skill, str) and skill.strip()
        }
        parsed_skills.update(skill.lower() for skill in extract_skills_from_text(raw_text))
        parsed_education = {
            education.lower().strip()
            for education in resume.parsed_data.get("education", [])
            if isinstance(education, str) and education.strip()
        }
        parsed_experience = {
            experience.lower().strip()
            for experience in resume.parsed_data.get("experience", [])
            if isinstance(experience, str) and experience.strip()
        }

        match_records: list[ResumeMatchRecord] = []
        for job in active_jobs:
            existing = existing_by_job_id.get(job.id)
            if existing is not None and not refresh:
                match_records.append(existing)
                continue

            payload = self._score_job(
                job=job,
                parsed_skills=parsed_skills,
                parsed_education=parsed_education,
                parsed_experience=parsed_experience,
                raw_text=raw_text.lower(),
            )
            match_record = await self._resume_repository.upsert_match(
                resume_id=resume.id,
                job_id=job.id,
                match_payload=payload,
            )
            match_records.append(match_record)

        match_records.sort(key=lambda item: item.match_score, reverse=True)
        return {
            "resume_id": resume.id,
            "matches": [
                self._format_match(record, jobs_by_id.get(record.job_id))
                for record in match_records
            ],
        }

    async def list_matches(self, resume_id: int) -> list[dict[str, Any]]:
        resume = await self._get_resume(resume_id)
        if resume is None:
            raise ValueError("Resume not found")

        match_records = await self._resume_repository.get_matches_by_resume(resume_id)
        jobs = await self._job_repository.get_job_records(limit=200)
        jobs_by_id = {job.id: job for job in jobs}
        return [
            self._format_match(record, jobs_by_id.get(record.job_id))
            for record in match_records
        ]

    async def _get_resume(self, resume_id: int) -> ResumeRecord | None:
        return await self._resume_repository.get_by_id(resume_id)

    async def _get_resume_matches(self, resume_id: int) -> list[ResumeMatchRecord]:
        return await self._resume_repository.get_matches_by_resume(resume_id)

    def _score_job(
        self,
        job: JobRecord,
        parsed_skills: set[str],
        parsed_education: set[str],
        parsed_experience: set[str],
        raw_text: str = "",
    ) -> dict[str, Any]:
        combined_text = f"{job.title or ''}\n{job.description or ''}"
        classification = classify_and_score_job(
            title=job.title or "",
            location=job.location,
            description=job.description,
            raw_experience=job.experience,
            posted_date=job.posted_date,
            existing_skills=getattr(job, "skills", None),
            resume_skills=parsed_skills,
        )
        job_skills = {skill.lower().strip() for skill in classification.skills if skill.strip()}

        matched_skills = sorted(
            skill for skill in job_skills
            if skill in parsed_skills or (raw_text and re.search(rf"\b{re.escape(skill)}\b", raw_text))
        )
        missing_skills = sorted(job_skills.difference(matched_skills))

        if job_skills:
            skill_score = int(100 * len(matched_skills) / len(job_skills))
        else:
            title_tokens = {
                token
                for token in re.findall(r"[a-z0-9]+", (job.title or "").lower())
                if len(token) > 2
            }
            resume_tokens = set(re.findall(r"[a-z0-9]+", raw_text)) | parsed_skills
            overlap = title_tokens.intersection(resume_tokens)
            skill_score = int(100 * len(overlap) / len(title_tokens)) if title_tokens else 0

        if classification.experience_level in {"fresher", "0-1"}:
            experience_match = "Good"
            experience_score = 100
        elif classification.experience_level == "0-2":
            experience_match = "Eligible (0-2 yrs)"
            experience_score = 80
        elif classification.experience_level == "not_specified":
            experience_match = "Not Specified"
            experience_score = 65
        else:
            experience_match = "Overqualified / Senior"
            experience_score = 0

        job_education = getattr(job, "education", None) or extract_education_from_text(combined_text)
        if not job_education:
            education_match = "Yes" if parsed_education else "Not Specified"
            education_score = 75 if parsed_education else 55
        elif parsed_education:
            edu_text = " ".join(parsed_education)
            edu_keywords = [w for w in str(job_education).lower().split() if len(w) > 2]
            if any(keyword in edu_text for keyword in edu_keywords) or any(keyword in str(job_education).lower() for keyword in parsed_education):
                education_match = "Yes"
                education_score = 100
            else:
                education_match = "Partial"
                education_score = 60
        else:
            education_match = "No"
            education_score = 20

        # Blend resume alignment (60%) + candidate profile eligibility score (40%)
        resume_component = 0.55 * skill_score + 0.30 * experience_score + 0.15 * education_score
        score = int(round(0.60 * resume_component + 0.40 * classification.relevance_score))
        if classification.status == "excluded":
            score = min(score, 25)
        score = min(100, max(0, score))

        recommendation = self._recommendation(score)
        priority = self._priority(score)
        explanation = (
            f"Skills match {len(matched_skills)} of {len(job_skills)}; "
            f"experience: {experience_match}; education: {education_match}. "
            f"Profile fit ({classification.relevance_score}/100): {classification.match_explanation}"
        )

        return {
            "match_score": score,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "experience_match": experience_match,
            "education_match": education_match,
            "recommendation": recommendation,
            "priority": priority,
            "explanation": explanation,
        }

    @staticmethod
    def _recommendation(score: int) -> str:
        if score >= 80:
            return "Your resume aligns well with the role. Highlight your skills and submit the application."
        if score >= 50:
            return "You have a decent fit but should strengthen your skills and experience in the missing areas."
        return "Focus on improving the listed skills and experience before applying."

    @staticmethod
    def _priority(score: int) -> str:
        if score >= 80:
            return "High"
        if score >= 50:
            return "Medium"
        return "Low"

    @staticmethod
    def _format_match(record: ResumeMatchRecord, job: JobRecord | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "job_id": record.job_id,
            "match_score": record.match_score,
            "matched_skills": record.matched_skills,
            "missing_skills": record.missing_skills,
            "experience_match": record.experience_match,
            "education_match": record.education_match,
            "recommendation": record.recommendation,
            "priority": record.priority,
            "explanation": record.explanation,
            "created_at": record.created_at.isoformat(),
        }
        if job is not None:
            payload.update(
                {
                    "job_title": job.title,
                    "company": job.company,
                    "location": job.location or "Remote",
                    "apply_link": job.job_url,
                    "category": job.category,
                    "experience_level": job.experience_level,
                    "posted_date": job.posted_date,
                }
            )
        return payload
