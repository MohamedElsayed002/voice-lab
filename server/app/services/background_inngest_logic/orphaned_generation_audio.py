import asyncio
import logging
from datetime import datetime, timedelta, timezone

import inngest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import session_factory
from app.core.storage import create_s3_client
from app.inngest.client import inngest_client
from app.models.generations import Generation

logger = logging.getLogger(__name__)

ORPHAN_AUDIO_GRACE_PERIOD = timedelta(hours=24)
_GENERATION_AUDIO_PREFIX = "generations/"


def _is_generation_attempt_key(key: str) -> bool:
    parts = key.split("/")
    if len(parts) != 4 or parts[0] != "generations" or not parts[1] or not parts[2]:
        return False

    filename = parts[3]
    name, separator, extension = filename.partition(".")
    return (
        name.startswith("attempt-")
        and name[len("attempt-") :].isdigit()
        and bool(separator)
        and bool(extension)
    )


async def delete_generation_audio_object(storage_key: str) -> None:
    client = create_s3_client()
    await asyncio.to_thread(
        client.delete_object,
        Bucket=settings.BUCKET_NAME,
        Key=storage_key,
    )


async def cleanup_orphaned_generation_audio_objects() -> int:
    client = create_s3_client()
    cutoff = datetime.now(timezone.utc) - ORPHAN_AUDIO_GRACE_PERIOD
    continuation_token: str | None = None
    deleted_count = 0
    failed_deletions = 0

    while True:
        request: dict[str, str] = {
            "Bucket": settings.BUCKET_NAME,
            "Prefix": _GENERATION_AUDIO_PREFIX,
        }
        if continuation_token is not None:
            request["ContinuationToken"] = continuation_token

        page = await asyncio.to_thread(client.list_objects_v2, **request)
        old_attempt_keys = [
            item["Key"]
            for item in page.get("Contents", [])
            if _is_generation_attempt_key(item["Key"])
            and item["LastModified"] < cutoff
        ]

        referenced_keys: set[str] = set()
        for start in range(0, len(old_attempt_keys), 500):
            key_batch = old_attempt_keys[start : start + 500]
            async with session_factory() as db:
                result = await db.execute(
                    select(Generation.s3_object_key).where(
                        Generation.s3_object_key.in_(key_batch)
                    )
                )
                referenced_keys.update(result.scalars().all())

        for storage_key in old_attempt_keys:
            if storage_key in referenced_keys:
                continue
            try:
                await asyncio.to_thread(
                    client.delete_object,
                    Bucket=settings.BUCKET_NAME,
                    Key=storage_key,
                )
            except Exception:
                failed_deletions += 1
                logger.exception(
                    "Could not delete an unreferenced generation audio object"
                )
            else:
                deleted_count += 1

        if not page.get("IsTruncated", False):
            break
        continuation_token = page.get("NextContinuationToken")
        if not continuation_token:
            raise RuntimeError(
                "S3 returned a truncated generation listing without a continuation token"
            )

    if failed_deletions:
        raise RuntimeError(
            f"Could not delete {failed_deletions} unreferenced generation audio objects"
        )

    logger.info(
        "Deleted %d unreferenced generation audio objects older than %s",
        deleted_count,
        cutoff.isoformat(),
    )
    return deleted_count


@inngest_client.create_function(
    fn_id="generation-orphan-audio-cleanup",
    trigger=inngest.TriggerCron(cron="0 * * * *"),
    retries=3,
)
async def cleanup_orphaned_generation_audio(
    ctx: inngest.Context,
) -> dict[str, int]:
    deleted_count = await ctx.step.run(
        "cleanup-orphaned-generation-audio-objects",
        cleanup_orphaned_generation_audio_objects,
    )
    return {"deleted_objects": deleted_count}
