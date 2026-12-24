"""Track the first generation claim for a total execution deadline."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0023_generation_execution_deadline"
down_revision: Union[str, None] = "0022_generation_heartbeat_lease"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column("execution_started_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("generations", "execution_started_at")
