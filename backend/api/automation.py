"""HTTP routes for manual daily automation execution."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.session import get_db
from backend.services.automation_service import AutomationService

router = APIRouter(prefix="/automation", tags=["automation"])


@router.post("/run", summary="Run daily scrape, match, export, and notification pipeline")
async def run_daily_automation(
    include_playwright: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    """Trigger the full daily automation pipeline on demand."""
    service = AutomationService(session=db)
    return await service.run_daily_pipeline(include_playwright=include_playwright)
