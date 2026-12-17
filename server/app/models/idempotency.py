from datetime import datetime 
from app.db.base import Base, generate_random_uuid 
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class IdempotencyKey(Base):

    __tablename__ = "idempotency_keys"
    __table_args__ = (
        UniqueConstraint("key", "user_id", name="uq_idempotency_key_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_random_uuid)

    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    request_path: Mapped[str] = mapped_column(String(500), nullable=False)

    request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    generation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("generations.id", ondelete="SET NULL"), nullable=True
    )

    response_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    def is_complete(self) -> bool:
        return self.response_body is not None

    def __repr__(self) -> str:
        return f"<IdempotencyKey key={self.key} complete={self.is_complete()}>"
