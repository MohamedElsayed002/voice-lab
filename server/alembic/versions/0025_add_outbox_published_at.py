"""Add the outbox publication timestamp."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0025_add_outbox_published_at"
down_revision: Union[str, None] = "0024_create_outbox_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "outbox_events",
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("outbox_events", "published_at")
