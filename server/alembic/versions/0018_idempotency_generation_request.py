"""Associate idempotency keys with request payloads and generations."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0018_idem_gen_request"
down_revision: Union[str, None] = "0017_queued_generation_status"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "idempotency_keys",
        sa.Column("request_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "idempotency_keys",
        sa.Column("generation_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_idempotency_keys_generation_id_generations",
        "idempotency_keys",
        "generations",
        ["generation_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_idempotency_keys_generation_id_generations",
        "idempotency_keys",
        type_="foreignkey",
    )
    op.drop_column("idempotency_keys", "generation_id")
    op.drop_column("idempotency_keys", "request_hash")
