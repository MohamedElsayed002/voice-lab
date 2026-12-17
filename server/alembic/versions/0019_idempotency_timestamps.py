"""Add shared timestamp columns to idempotency keys.

Revision ID: 0019_idempotency_timestamps
Revises: 0018_idem_gen_request
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0019_idempotency_timestamps"
down_revision: Union[str, None] = "0018_idem_gen_request"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "idempotency_keys",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "idempotency_keys",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("idempotency_keys", "updated_at")
    op.drop_column("idempotency_keys", "created_at")
