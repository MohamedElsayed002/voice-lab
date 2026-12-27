from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, foreign, mapped_column, relationship

from app.db.base import Base, generate_random_uuid
from app.schema.visibility import VisibilityStatus, GenerationStatus

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.voice import Voice


class Generation(Base):
    __tablename__ = "generations"
    __table_args__ = (
        Index("ix_generations_user_id", "user_id"),
        Index("ix_generations_voice_id", "voice_id"),
        Index("ix_generations_status", "status"),
        Index(
            "ix_generations_status_lease_expires",
            "generation_status",
            "lease_expires_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_random_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    voice_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("voices.id", name="fk_generations_voice_id_voices", ondelete="CASCADE"),
        nullable=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    voice_name: Mapped[str] = mapped_column(String(256), nullable=False)
    s3_object_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)
    top_p: Mapped[float] = mapped_column(Float, nullable=False)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False)
    repetition_penalty: Mapped[float] = mapped_column(Float, nullable=False)

    generation_status: Mapped[GenerationStatus] = mapped_column(
        SAEnum(
            GenerationStatus,
            name="generation_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=GenerationStatus.QUEUED,
        server_default=GenerationStatus.QUEUED.value
    )
    worker_run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    lease_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    execution_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    status: Mapped[VisibilityStatus] = mapped_column(
        SAEnum(
            VisibilityStatus,
            name="visibility_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=VisibilityStatus.PRIVATE,
        server_default=VisibilityStatus.PRIVATE.value,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    dispatch_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    user: Mapped["User"] = relationship(back_populates="generations")
    voice: Mapped["Voice"] = relationship(
        "app.models.voice.Voice",
        back_populates="generations",
        primaryjoin=lambda: _generation_voice_join(),
    )


def _generation_voice_join():
    from app.models.voice import Voice

    return Voice.id == foreign(Generation.voice_id)
