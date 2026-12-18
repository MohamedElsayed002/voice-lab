"""Use queued as the default status for new generations."""

from typing import Sequence, Union

from alembic import op


revision: str = "0020_queued_generation_default"
down_revision: Union[str, None] = "0019_idempotency_timestamps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "generations",
        "generation_status",
        server_default="queued",
    )


def downgrade() -> None:
    op.alter_column(
        "generations",
        "generation_status",
        server_default="idle",
    )
