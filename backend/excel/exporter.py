"""Excel (.xlsx) exporter for filtered and ranked job listings."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Sequence

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from backend.models.job import Job

_HEADERS = [
    "ID",
    "Title",
    "Company",
    "Category",
    "Experience",
    "Location",
    "Location Type",
    "Job Type",
    "Relevance Score",
    "Skills",
    "Source",
    "Posted Date",
    "Apply Link",
    "Match Explanation",
]


def build_jobs_workbook_bytes(jobs: Sequence[Job]) -> bytes:
    """Build an Excel workbook from Job models and return raw .xlsx bytes."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Matched Jobs"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    sheet.append(_HEADERS)
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = header_font

    for job in jobs:
        sheet.append(
            [
                job.id or "",
                job.title,
                job.company,
                job.category or "",
                job.experience or "Not Specified",
                job.location or "",
                job.location_type or "",
                job.job_type or "",
                job.relevance_score if job.relevance_score is not None else "",
                ", ".join(job.skills or []),
                job.source,
                job.posted_date or "",
                job.apply_link,
                job.match_explanation or "",
            ]
        )

    column_widths = {
        "A": 8,
        "B": 40,
        "C": 24,
        "D": 18,
        "E": 26,
        "F": 24,
        "G": 20,
        "H": 14,
        "I": 16,
        "J": 32,
        "K": 14,
        "L": 22,
        "M": 48,
        "N": 55,
    }
    for col_letter, width in column_widths.items():
        sheet.column_dimensions[col_letter].width = width

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def export_jobs_to_excel_file(jobs: Sequence[Job], export_dir: str | Path = "exports") -> Path:
    """Write jobs to a timestamped .xlsx file in export_dir and return its path."""
    target_dir = Path(export_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_path = target_dir / f"ai_job_hunter_matches_{timestamp}.xlsx"
    output_path.write_bytes(build_jobs_workbook_bytes(jobs))
    return output_path
