"""Add generation heartbeat and lease fields."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0022_generation_heartbeat_lease"
down_revision: Union[str, None] = "0021_generation_worker_claim"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("lease_token", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column(
            "attempt_number",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.create_index(
        "ix_generations_status_lease_expires",
        "generations",
        ["generation_status", "lease_expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_generations_status_lease_expires", table_name="generations")
    op.drop_column("generations", "attempt_number")
    op.drop_column("generations", "lease_token")
    op.drop_column("generations", "lease_expires_at")
    op.drop_column("generations", "heartbeat_at")
