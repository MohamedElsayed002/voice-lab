"""Track the Inngest run that atomically claims a generation."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0021_generation_worker_claim"
down_revision: Union[str, None] = "0020_queued_generation_default"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column("worker_run_id", sa.String(length=128), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("generations", "worker_run_id")
