import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AnnotationTask(Base):
    __tablename__ = "annotation_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    original_s3_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    new_s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    status: Mapped[str] = mapped_column(
        Enum("pending", "in_progress", "completed", "skipped", name="task_status_enum"),
        nullable=False,
        default="pending",
        server_default="pending",
        index=True,
    )

    locked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    label: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationship
    locked_by_user: Mapped["User | None"] = relationship(  # noqa: F821
        "User",
        back_populates="locked_tasks",
        foreign_keys=[locked_by_user_id],
    )

    def __repr__(self) -> str:
        return (
            f"<AnnotationTask id={self.id} status={self.status!r} "
            f"key={self.original_s3_key!r}>"
        )
