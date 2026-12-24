import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.sql.elements import ColumnElement

from app.core.database import session_factory
from app.models.generations import Generation
from app.schema.visibility import GenerationStatus

logger = logging.getLogger(__name__)

LEASE_DURATION_SECONDS = 120


@dataclass(frozen=True)
class GenerationClaim:
    id: str
    text: str
    user_id: str
    voice_id: str | None
    voice_name: str
    provider: str
    lease_token: str
    attempt_number: int
    lease_expires_at: datetime
    execution_started_at: datetime


def lease_expires_at_expression() -> ColumnElement[datetime]:
    return func.now() + text(f"INTERVAL '{LEASE_DURATION_SECONDS} seconds'")


async def claim_generation(
    generation_id: str,
    worker_run_id: str,
) -> GenerationClaim | None:
    lease_token = str(uuid4())
    async with session_factory() as db:
        result = await db.execute(
            update(Generation)
            .where(
                Generation.id == generation_id,
                or_(
                    Generation.generation_status == GenerationStatus.QUEUED,
                    and_(
                        Generation.generation_status == GenerationStatus.PROCESSING,
                        Generation.worker_run_id == worker_run_id,
                    ),
                    and_(
                        Generation.generation_status == GenerationStatus.PROCESSING,
                        Generation.lease_expires_at <= func.now(),
                    ),
                ),
            )
            .values(
                generation_status=GenerationStatus.PROCESSING,
                worker_run_id=worker_run_id,
                lease_token=lease_token,
                heartbeat_at=func.now(),
                lease_expires_at=lease_expires_at_expression(),
                attempt_number=Generation.attempt_number + 1,
                execution_started_at=func.coalesce(
                    Generation.execution_started_at,
                    func.now(),
                ),
            )
            .returning(
                Generation.id,
                Generation.text,
                Generation.user_id,
                Generation.voice_id,
                Generation.voice_name,
                Generation.provider,
                Generation.lease_token,
                Generation.attempt_number,
                Generation.lease_expires_at,
                Generation.execution_started_at,
            )
        )
        row = result.one_or_none()
        if row is None:
            return None
        await db.commit()
        if (
            row.lease_token != lease_token
            or row.lease_expires_at is None
            or row.execution_started_at is None
        ):
            raise RuntimeError("Claimed generation has incomplete lease data")
        return GenerationClaim(
            id=row.id,
            text=row.text,
            user_id=row.user_id,
            voice_id=row.voice_id,
            voice_name=row.voice_name,
            provider=row.provider,
            lease_token=row.lease_token,
            attempt_number=row.attempt_number,
            lease_expires_at=row.lease_expires_at,
            execution_started_at=row.execution_started_at,
        )


async def renew_lease(
    generation_id: str,
    worker_run_id: str,
    lease_token: str,
) -> bool:
    async with session_factory() as db:
        result = await db.execute(
            update(Generation)
            .where(
                Generation.id == generation_id,
                Generation.generation_status == GenerationStatus.PROCESSING,
                Generation.worker_run_id == worker_run_id,
                Generation.lease_token == lease_token,
                Generation.lease_expires_at > func.now(),
            )
            .values(
                heartbeat_at=func.now(),
                lease_expires_at=lease_expires_at_expression(),
            )
            .returning(Generation.id)
        )
        renewed = result.scalar_one_or_none() is not None
        if renewed:
            await db.commit()
            return True

        row_result = await db.execute(
            select(
                Generation.generation_status,
                Generation.worker_run_id,
                Generation.lease_token,
                Generation.lease_expires_at,
                func.now().label("database_now"),
            ).where(Generation.id == generation_id)
        )
        row = row_result.one_or_none()
        await db.commit()
        logger.warning(
            "Lease renewal rejected for generation %s: exists=%s status=%s "
            "run_matches=%s token_matches=%s lease_active=%s",
            generation_id,
            row is not None,
            getattr(row, "generation_status", None),
            row is not None and row.worker_run_id == worker_run_id,
            row is not None and row.lease_token == lease_token,
            row is not None
            and row.lease_expires_at is not None
            and row.lease_expires_at > row.database_now,
        )
        return False


async def complete_generation(
    generation_id: str,
    lease_token: str,
    storage_key: str,
) -> bool:
    async with session_factory() as db:
        result = await db.execute(
            update(Generation)
            .where(
                Generation.id == generation_id,
                Generation.generation_status == GenerationStatus.PROCESSING,
                Generation.lease_token == lease_token,
                Generation.lease_expires_at > func.now(),
            )
            .values(
                s3_object_key=storage_key,
                generation_status=GenerationStatus.COMPLETED,
                lease_token=None,
                lease_expires_at=None,
            )
            .returning(Generation.id)
        )
        completed = result.scalar_one_or_none() is not None
        if completed:
            await db.commit()
        return completed


async def fail_generation_for_run(
    generation_id: str,
    worker_run_id: str,
) -> bool:
    async with session_factory() as db:
        result = await db.execute(
            update(Generation)
            .where(
                Generation.id == generation_id,
                Generation.generation_status == GenerationStatus.PROCESSING,
                Generation.worker_run_id == worker_run_id,
            )
            .values(
                generation_status=GenerationStatus.FAILED,
                lease_token=None,
                lease_expires_at=None,
            )
        )
        await db.commit()
        return result.rowcount == 1
