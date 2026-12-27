
from datetime import datetime, timezone
import logging
from typing import Any

import inngest
from sqlalchemy import select

from app.core.database import session_factory
from app.inngest.client import inngest_client
from app.models.generations import Generation
from app.models.outbox_event import OutboxEvent
from app.schema.visibility import GenerationStatus

logger = logging.getLogger(__name__)
_GENERATION_EVENT_NAME = "generation/queued"


async def repair_missing_queued_generation_events() -> tuple[int, int]:
    unrecoverable_ids: list[str] = []
    repaired_count = 0

    async with session_factory() as db:
        event_exists = (
            select(OutboxEvent.id)
            .where(
                OutboxEvent.event_name == _GENERATION_EVENT_NAME,
                OutboxEvent.payload["generation_id"].as_string() == Generation.id,
            )
            .exists()
        )
        result = await db.execute(
            select(Generation)
            .where(
                Generation.generation_status == GenerationStatus.QUEUED,
                Generation.dispatch_payload.is_not(None),
                ~event_exists,
            )
            .with_for_update(skip_locked=True)
        )
        generations = result.scalars().all()

        for generation in generations:
            payload = generation.dispatch_payload
            if (
                not isinstance(payload, dict)
                or payload.get("generation_id") != generation.id
                or not isinstance(payload.get("provider"), str)
                or not isinstance(payload.get("concurrency_group"), str)
                or not isinstance(payload.get("language"), str)
                or not isinstance(payload.get("metadata"), dict)
            ):
                unrecoverable_ids.append(generation.id)
                continue

            db.add(
                OutboxEvent(
                    event_name=_GENERATION_EVENT_NAME,
                    payload=dict(payload),
                    status="pending",
                )
            )
            repaired_count += 1

        result = await db.execute(
            select(Generation.id).where(
                Generation.generation_status == GenerationStatus.QUEUED,
                Generation.dispatch_payload.is_(None),
                ~event_exists,
            )
        )
        unrecoverable_ids.extend(result.scalars().all())
        await db.commit()

    if unrecoverable_ids:
        logger.error(
            "Queued generations are missing a usable generation outbox payload",
            extra={
                "count": len(unrecoverable_ids),
                "generation_ids": unrecoverable_ids[:20],
            },
        )

    return repaired_count, len(unrecoverable_ids)


@inngest_client.create_function(
    fn_id="reconcile-queued-generations",
    trigger=[
        inngest.TriggerEvent(event="outbox/available"),
        inngest.TriggerCron(cron="0 */6 * * *"),
    ],
    retries=3,
)
async def reconcile_queued_generations(
    ctx: inngest.Context,
) -> dict[str, int]:
    repaired_count, unrecoverable_count = (
        await repair_missing_queued_generation_events()
    )

    async with session_factory() as db:
        result = await db.execute(
            select(OutboxEvent).where(OutboxEvent.status == "pending")
        )
        pending_events: list[tuple[str, str, dict[str, Any]]] = [
            (event.id, event.event_name, dict(event.payload))
            for event in result.scalars().all()
        ]

    published_count = 0
    for event_id, event_name, payload in pending_events:
        await inngest_client.send(
            inngest.Event(name=event_name, data=payload)
        )

        async with session_factory() as db:
            event = await db.get(OutboxEvent, event_id)
            if event is None:
                raise RuntimeError(f"Outbox event disappeared: {event_id}")
            if event.status == "pending":
                event.status = "published"
                event.published_at = datetime.now(timezone.utc)
                await db.commit()
                published_count += 1

    return {
        "repaired": repaired_count,
        "unrecoverable": unrecoverable_count,
        "published": published_count,
    }