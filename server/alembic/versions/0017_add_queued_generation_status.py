"""Add queued generation status.

Revision ID: 0017_queued_generation_status
Revises: 0016_idempotency
"""
from typing import Sequence, Union

from alembic import op


revision: str = "0017_queued_generation_status"
down_revision: Union[str, None] = "0016_idempotency"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'queued'")


def downgrade() -> None:
    # PostgreSQL enum values cannot be removed without recreating the type.
    pass
