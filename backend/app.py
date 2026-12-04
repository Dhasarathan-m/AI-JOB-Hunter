"""FastAPI application entry point."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.automation import router as automation_router
from backend.api.jobs import router as jobs_router
from backend.api.resume import router as resume_router
from backend.api.scraper import router as scraper_router
from backend.config import settings
from backend.database.init_db import close_db, init_db
from backend.services.automation_service import daily_scheduler_loop
from backend.utils.logging import setup_logging

setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage startup and shutdown resources."""
    logger.info("Starting %s (debug=%s)", settings.app_name, settings.debug)
    await init_db()

    scheduler_task: asyncio.Task[None] | None = None
    if settings.enable_daily_scheduler:
        logger.info(
            "Starting daily scheduler loop (interval=%dh)",
            settings.daily_scrape_interval_hours,
        )
        scheduler_task = asyncio.create_task(
            daily_scheduler_loop(settings.daily_scrape_interval_hours)
        )

    yield

    if scheduler_task is not None:
        scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await scheduler_task

    await close_db()
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_origin_regex=settings.cors_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs_router, prefix="/api/v1", tags=["Jobs"])
app.include_router(scraper_router)
app.include_router(resume_router)
app.include_router(automation_router)


@app.get("/health", tags=["system"])
async def health_check() -> dict[str, str]:
    """Return service health status for monitoring and load balancers."""
    return {"status": "ok"}
