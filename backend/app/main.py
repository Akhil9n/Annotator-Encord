import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import update

from app.api.v1 import auth as auth_router
from app.api.v1 import tasks as tasks_router
from app.config import settings
from app.database import AsyncSessionLocal, Base, engine
from app.models.task import AnnotationTask  # noqa: F401 – needed for create_all
from app.models.user import User  # noqa: F401 – needed for create_all
from app.api.v1 import admin as admin_router

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Stale-lease background task
# ---------------------------------------------------------------------------

STALE_LEASE_INTERVAL_SECONDS = 5 * 60   # every 5 minutes
STALE_LEASE_THRESHOLD_MINUTES = 15


async def _reset_stale_leases() -> None:
    """Reset in_progress tasks whose lock has been held for > 15 minutes."""
    threshold = datetime.now(timezone.utc) - timedelta(minutes=STALE_LEASE_THRESHOLD_MINUTES)
    async with AsyncSessionLocal() as session:
        try:
            result = await session.execute(
                update(AnnotationTask)
                .where(
                    AnnotationTask.status == "in_progress",
                    AnnotationTask.locked_at <= threshold,
                )
                .values(
                    status="pending",
                    locked_by_user_id=None,
                    locked_at=None,
                    updated_at=datetime.now(timezone.utc),
                )
                .returning(AnnotationTask.id)
            )
            released = result.fetchall()
            await session.commit()
            if released:
                logger.info(
                    "Stale-lease reset: released %d task(s): %s",
                    len(released),
                    [str(row[0]) for row in released],
                )
        except Exception as exc:
            await session.rollback()
            logger.error("Error during stale-lease reset: %s", exc)


async def _stale_lease_loop() -> None:
    """Background loop that periodically resets stale task leases."""
    while True:
        await asyncio.sleep(STALE_LEASE_INTERVAL_SECONDS)
        await _reset_stale_leases()


# ---------------------------------------------------------------------------
# Application lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- startup ----
    logger.info("Creating database tables (if not exists) …")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ready.")

    stale_lease_task = asyncio.create_task(_stale_lease_loop())
    logger.info("Stale-lease background task started.")

    yield

    # ---- shutdown ----
    stale_lease_task.cancel()
    try:
        await stale_lease_task
    except asyncio.CancelledError:
        pass
    await engine.dispose()
    logger.info("Application shutdown complete.")


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Video Annotation Dashboard API",
    description=(
        "Backend API for managing video annotation tasks, user authentication, "
        "and S3 video storage."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(auth_router.router, prefix="/api/v1")
app.include_router(tasks_router.router, prefix="/api/v1")
app.include_router(admin_router.router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["health"])
async def health_check() -> dict:
    return {"status": "ok"}
