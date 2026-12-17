"""Add generation progress and idempotency key storage.

Revision ID: 0016_idempotency
Revises: 0015_add_generation_provider
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0016_idempotency"
down_revision: Union[str, None] = "0015_add_generation_provider"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


generation_status = sa.Enum(
    "processing",
    "completed",
    "failed",
    "idle",
    name="generation_status",
)


def upgrade() -> None:
    generation_status.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "generations",
        sa.Column(
            "generation_status",
            generation_status,
            server_default="idle",
            nullable=False,
        ),
    )

    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("request_path", sa.String(length=500), nullable=False),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("response_status_code", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", "user_id", name="uq_idempotency_key_user"),
    )
    op.create_index(
        "ix_idempotency_keys_key", "idempotency_keys", ["key"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_idempotency_keys_key", table_name="idempotency_keys")
    op.drop_table("idempotency_keys")
    op.drop_column("generations", "generation_status")
    generation_status.drop(op.get_bind(), checkfirst=True)
