import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: uuid.UUID
    video_url: str
    original_key: str


class TaskSubmit(BaseModel):
    s3_task_id: str  # The original task string from the filename
    episode_no: str
    direction: str


class TaskStats(BaseModel):
    completed_today: int
    total_pending: int


class TaskDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_s3_key: str
    new_s3_key: str | None
    status: str
    locked_by_user_id: uuid.UUID | None
    locked_at: datetime | None
    label: str | None
    created_at: datetime
    updated_at: datetime