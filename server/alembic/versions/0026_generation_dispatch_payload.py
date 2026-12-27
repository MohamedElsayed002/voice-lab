"""Persist generation outbox payloads for reconciliation."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0026_generation_dispatch_payload"
down_revision: Union[str, None] = "0025_add_outbox_published_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column("dispatch_payload", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("generations", "dispatch_payload")
