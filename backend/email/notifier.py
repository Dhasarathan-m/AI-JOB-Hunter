"""Optional free SMTP email digest notifier with duplicate prevention."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import Sequence

from backend.config import settings
from backend.models.job import Job

logger = logging.getLogger(__name__)


def is_smtp_configured() -> bool:
    """Return True when SMTP settings are complete enough to send email."""
    return bool(settings.smtp_host and settings.email_from and settings.email_to)


def _build_digest_body(jobs: Sequence[Job]) -> str:
    lines = [
        f"AI Job Hunter Daily Digest - {len(jobs)} new matching fresher opportunities",
        "",
    ]
    for idx, job in enumerate(jobs[:25], start=1):
        score = f"{job.relevance_score}%" if job.relevance_score is not None else "N/A"
        lines.append(
            f"{idx}. {job.title} | {job.company} | {job.location} | Score: {score} | Exp: {job.experience or 'Not Specified'}"
        )
        lines.append(f"   Apply: {job.apply_link}")
    return "\n".join(lines)


def _send_smtp_sync(subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.email_from or ""
    msg["To"] = settings.email_to or ""
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host or "", settings.smtp_port, timeout=20) as server:
        server.starttls()
        if settings.smtp_user and settings.smtp_password:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(msg)


async def send_new_jobs_digest(jobs: Sequence[Job]) -> bool:
    """Send an email digest for newly discovered unnotified jobs when SMTP is configured."""
    if not jobs:
        return False
    if not is_smtp_configured():
        logger.info("SMTP not configured; skipping email digest for %d new jobs", len(jobs))
        return False

    subject = f"AI Job Hunter: {len(jobs)} New Fresher Tech Jobs"
    body = _build_digest_body(jobs)
    try:
        await asyncio.to_thread(_send_smtp_sync, subject, body)
        logger.info("Sent email digest for %d jobs to %s", len(jobs), settings.email_to)
        return True
    except Exception:
        logger.exception("Failed to send email digest")
        return False
