import asyncio
import logging
from collections.abc import Mapping
from typing import Any

import inngest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import session_factory
from app.core.dependencies import get_tts_provider
from app.core.exceptions import GenerationNotFoundError
from app.core.storage import create_s3_client
from app.inngest.client import inngest_client
from app.models.generations import Generation
from app.repositories.generation_lease import (
    claim_generation,
    complete_generation,
    fail_generation_for_run,
)
from app.schema.visibility import GenerationStatus
from app.services.background_inngest_logic.heartbeat import (
    LeaseLostError,
    run_with_heartbeat,
)
from app.services.background_inngest_logic.dispatcher_queued_generaiton import (
    reconcile_queued_generations,
)
from app.services.background_inngest_logic.orphaned_generation_audio import (
    cleanup_orphaned_generation_audio,
    delete_generation_audio_object,
)
from app.services.voice_generation.audio_assembly import audio_content_type
from app.services.voice_generation.preset_voice_service import (
    PresetVoiceGenerationService,
)
from app.services.voice_generation.voice_cloning_service import (
    VoiceCloningGenerationService,
)
from app.services.voices_services import VoiceService

logger = logging.getLogger(__name__)
_GENERATION_RETRIES = 3
MAX_GENERATION_EXECUTION_SECONDS = 30 * 60
_REMOTE_PROVIDER_CONCURRENCY = 5
_CHATTERBOX_CONCURRENCY = 1

_PROVIDER_SEMAPHORES = {
    "openai": asyncio.Semaphore(_REMOTE_PROVIDER_CONCURRENCY),
    "elevenlabs": asyncio.Semaphore(_REMOTE_PROVIDER_CONCURRENCY),
    "chatterbox": asyncio.Semaphore(_CHATTERBOX_CONCURRENCY),
}
_DEFAULT_PROVIDER_SEMAPHORE = asyncio.Semaphore(_REMOTE_PROVIDER_CONCURRENCY)


def _generation_semaphore(provider_name: str) -> asyncio.Semaphore:
    if provider_name.startswith("chatterbox"):
        return _PROVIDER_SEMAPHORES["chatterbox"]
    return _PROVIDER_SEMAPHORES.get(
        provider_name,
        _DEFAULT_PROVIDER_SEMAPHORE,
    )

async def handle_generation_failure(ctx: inngest.Context) -> None:
    failure_data = ctx.event.data
    original_event = failure_data.get("event")
    run_id = failure_data.get("run_id")
    if not isinstance(original_event, Mapping):
        raise ValueError("Inngest failure event is missing the original event")
    original_data = original_event.get("data")
    if not isinstance(original_data, Mapping):
        raise ValueError("Original generation event is missing its data")

    generation_id = original_data.get("generation_id")
    if not isinstance(generation_id, str) or not generation_id:
        raise ValueError("Original generation event is missing generation_id")
    if not isinstance(run_id, str) or not run_id:
        raise ValueError("Inngest failure event is missing run_id")

    failed = await ctx.step.run(
        "mark-generation-failed",
        fail_generation_for_run,
        generation_id,
        run_id,
    )
    if not failed:
        logger.info(
            "Not marking generation %s failed because run %s no longer owns it",
            generation_id,
            run_id,
        )


@inngest_client.create_function(
    fn_id="generation-audio-generation",
    trigger=inngest.TriggerEvent(event="generation/queued"),
    concurrency=[
        inngest.Concurrency(
            limit=_REMOTE_PROVIDER_CONCURRENCY,
            key="event.data.concurrency_group",
        )
    ],
    retries=_GENERATION_RETRIES,
    on_failure=handle_generation_failure,
)
async def generate_generation_audio(ctx: inngest.Context) -> dict[str, Any]:
    generation_id = str(ctx.event.data["generation_id"])
    language = str(ctx.event.data["language"])
    metadata = dict(ctx.event.data.get("metadata") or {})

    async def claim_generation_for_worker() -> dict[str, Any]:
        generation_claim = await claim_generation(generation_id, ctx.run_id)
        if generation_claim is None:
            async with session_factory() as db:
                exists = await db.scalar(
                    select(Generation.id).where(Generation.id == generation_id)
                )
            if exists is None:
                raise GenerationNotFoundError(
                    f"Generation not found: {generation_id}"
                )
            return {"claimed": False}
        return {
            "claimed": True,
            "id": generation_claim.id,
            "text": generation_claim.text,
            "user_id": generation_claim.user_id,
            "voice_id": generation_claim.voice_id,
            "voice_name": generation_claim.voice_name,
            "provider": generation_claim.provider,
            "lease_token": generation_claim.lease_token,
            "attempt_number": generation_claim.attempt_number,
            "lease_expires_at": generation_claim.lease_expires_at.isoformat(),
            "execution_started_at": (
                generation_claim.execution_started_at.isoformat()
            ),
        }

    async def generate_and_store_audio(generation: dict[str, Any]) -> str:
        # Chatterbox loads its model in the provider constructor. Run that
        # blocking initialization off the event loop so the Inngest HTTP handler
        # can keep responding while the model loads.
        provider = await asyncio.to_thread(
            get_tts_provider,
            generation["provider"],
        )
        if generation["voice_id"] is not None:
            audio_result = await VoiceCloningGenerationService(
                VoiceService()
            ).generate(
                provider=provider,
                provider_name=generation["provider"],
                text=generation["text"],
                voice_id=generation["voice_id"],
                user_id=generation["user_id"],
                language=language,
                metadata=metadata,
            )
        else:
            audio_result = await PresetVoiceGenerationService().generate(
                provider=provider,
                text=generation["text"],
                voice_id=generation["voice_name"],
                language=language,
                metadata=metadata,
            )
        storage_key = (
            f"generations/{generation['user_id']}/{generation['id']}/"
            f"attempt-{generation['attempt_number']}."
            f"{audio_result.format}"
        )
        await asyncio.to_thread(
            create_s3_client().put_object,
            Bucket=settings.BUCKET_NAME,
            Key=storage_key,
            Body=audio_result.data,
            ContentType=audio_content_type(audio_result.format),
        )
        return storage_key

    async def mark_generation_completed(
        storage_key: str,
        lease_token: str,
    ) -> dict[str, str]:
        completed = await complete_generation(
            generation_id,
            lease_token,
            storage_key,
        )
        if not completed:
            try:
                await delete_generation_audio_object(storage_key)
            except Exception as error:
                logger.exception(
                    "Immediate cleanup failed after generation lease loss; "
                    "the orphan cleanup job will retry"
                )
                raise LeaseLostError(
                    f"Worker no longer owns generation {generation_id}; "
                    "audio cleanup failed"
                ) from error
            raise LeaseLostError(
                f"Worker no longer owns generation {generation_id}"
            )
        return {"generation_id": generation_id, "status": "completed"}

    async def generate_and_complete(generation: dict[str, Any]) -> dict[str, str]:
        async with _generation_semaphore(generation["provider"]):
            storage_key = await ctx.step.run(
                f"generate-audio-{ctx.attempt}",
                generate_and_store_audio,
                generation,
            )
        return await ctx.step.run(
            f"mark-generation-completed-{ctx.attempt}",
            mark_generation_completed,
            storage_key,
            generation["lease_token"],
        )

    try:
        generation_data = await ctx.step.run(
            f"claim-generation-{ctx.attempt}",
            claim_generation_for_worker,
        )
        if not generation_data["claimed"]:
            logger.info(
                "Skipping duplicate or terminal generation event %s",
                generation_id,
            )
            return {"generation_id": generation_id, "status": "skipped"}
        lease_token = generation_data["lease_token"]
        return await run_with_heartbeat(
            generation_id=generation_id,
            worker_run_id=ctx.run_id,
            lease_token=lease_token,
            lease_expires_at=generation_data["lease_expires_at"],
            execution_started_at=generation_data["execution_started_at"],
            max_execution_seconds=MAX_GENERATION_EXECUTION_SECONDS,
            operation=lambda: generate_and_complete(generation_data),
        )
    except Exception:
        logger.exception("Audio generation failed for generation %s", generation_id)
        raise


functions = [
    generate_generation_audio,
    cleanup_orphaned_generation_audio,
    reconcile_queued_generations,
]
