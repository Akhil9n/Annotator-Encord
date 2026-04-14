import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.task import AnnotationTask
from app.models.user import User
from app.schemas.task import TaskRead, TaskStats, TaskSubmit
from app.services.s3 import get_presigned_url, copy_and_rename_video # <-- Updated Import

router = APIRouter(prefix="/tasks", tags=["tasks"])

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/next", response_model=TaskRead)
async def get_next_task(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Claim and return the oldest pending annotation task."""
    stmt = (
        select(AnnotationTask)
        .where(AnnotationTask.status == "pending")
        .order_by(AnnotationTask.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    result = await db.execute(stmt)
    task: AnnotationTask | None = result.scalar_one_or_none()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending tasks available",
        )

    now = datetime.now(timezone.utc)
    task.status = "in_progress"
    task.locked_by_user_id = current_user.id
    task.locked_at = now
    task.updated_at = now

    await db.flush()

    video_url = get_presigned_url(task.original_s3_key)

    return {
        "task_id": task.id,
        "video_url": video_url,
        "original_key": task.original_s3_key,
    }


@router.post("/{task_id}/submit")
async def submit_task(
    task_id: uuid.UUID,
    body: TaskSubmit,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Submit a label for a task the current user has locked.

    Copies the video to the new structured directory in S3 and marks the
    task as completed.
    """
    result = await db.execute(
        select(AnnotationTask).where(AnnotationTask.id == task_id)
    )
    task: AnnotationTask | None = result.scalar_one_or_none()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    if task.locked_by_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this task",
        )

    if task.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Task is not in progress (current status: {task.status!r})",
        )

    # Validate new payload fields
    s3_task_id = body.s3_task_id.strip()
    episode_no = body.episode_no.strip()
    direction = body.direction.strip()

    if not all([s3_task_id, episode_no, direction]):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="s3_task_id, episode_no, and direction must not be empty",
        )

    # Perform the S3 copy and get the new destination key
    dest_key = copy_and_rename_video(
        source_key=task.original_s3_key,
        task_id=s3_task_id,
        episode_no=episode_no,
        direction=direction
    )

    # Update the task record
    now = datetime.now(timezone.utc)
    task.status = "completed"
    
    # Store the composite string in your existing DB 'label' column
    # so we don't have to write a database migration just for this!
    task.label = f"{s3_task_id}_{episode_no}_{direction}" 
    task.new_s3_key = dest_key
    task.updated_at = now

    await db.flush()

    return {"message": "submitted", "new_path": dest_key}


@router.post("/{task_id}/skip")
async def skip_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Release a task back to the pending pool without labeling it."""
    result = await db.execute(
        select(AnnotationTask).where(AnnotationTask.id == task_id)
    )
    task: AnnotationTask | None = result.scalar_one_or_none()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    if task.locked_by_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this task",
        )

    if task.status not in ("in_progress",):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot skip a task with status {task.status!r}",
        )

    now = datetime.now(timezone.utc)
    task.status = "skipped"
    task.locked_by_user_id = None
    task.locked_at = None
    task.updated_at = now

    await db.flush()

    return {"message": "skipped"}


@router.get("/stats", response_model=TaskStats)
async def get_stats(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return per-user stats: tasks completed today and total pending tasks."""
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    completed_today_result = await db.execute(
        select(func.count(AnnotationTask.id)).where(
            AnnotationTask.status == "completed",
            AnnotationTask.locked_by_user_id == current_user.id,
            AnnotationTask.updated_at >= today_start,
        )
    )
    completed_today: int = completed_today_result.scalar_one() or 0

    pending_result = await db.execute(
        select(func.count(AnnotationTask.id)).where(
            AnnotationTask.status == "pending"
        )
    )
    total_pending: int = pending_result.scalar_one() or 0

    return {
        "completed_today": completed_today,
        "total_pending": total_pending,
    }