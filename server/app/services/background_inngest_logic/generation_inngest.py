import asyncio
import logging
from typing import Any

import inngest
from sqlalchemy import or_, select, update

from app.core.config import settings
from app.core.database import session_factory
from app.core.dependencies import get_tts_provider
from app.core.exceptions import GenerationNotFoundError
from app.core.storage import create_s3_client
from app.inngest.client import inngest_client
from app.models.generations import Generation
from app.schema.visibility import GenerationStatus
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


@inngest_client.create_function(
    fn_id="generation-audio-generation",
    trigger=inngest.TriggerEvent(event="generation/queued"),
    concurrency=[
        inngest.Concurrency(limit=1, key="event.data.concurrency_group")
    ],
    retries=_GENERATION_RETRIES
)
async def generate_generation_audio(ctx: inngest.Context) -> dict[str, Any]:
    generation_id = str(ctx.event.data["generation_id"])
    language = str(ctx.event.data["language"])
    metadata = dict(ctx.event.data.get("metadata") or {})

    async def claim_generation() -> dict[str, Any]:
        async with session_factory() as db:
            result = await db.execute(
                update(Generation)
                .where(
                    Generation.id == generation_id,
                    or_(
                        Generation.generation_status == GenerationStatus.QUEUED,
                        (
                            (Generation.generation_status == GenerationStatus.PROCESSING)
                            & (Generation.worker_run_id == ctx.run_id)
                        ),
                    ),
                )
                .values(
                    generation_status=GenerationStatus.PROCESSING,
                    worker_run_id=ctx.run_id,
                )
                .returning(Generation)
                .execution_options(populate_existing=True)
            )
            generation = result.scalar_one_or_none()
            if generation is None:
                exists = await db.scalar(
                    select(Generation.id).where(Generation.id == generation_id)
                )
                if exists is None:
                    raise GenerationNotFoundError(
                        f"Generation not found: {generation_id}"
                    )
                return {"claimed": False}
            await db.commit()
            return {
                "claimed": True,
                "id": generation.id,
                "text": generation.text,
                "user_id": generation.user_id,
                "voice_id": generation.voice_id,
                "voice_name": generation.voice_name,
                "provider": generation.provider,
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
            f"generations/{generation['user_id']}/{generation['id']}."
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

    async def mark_generation_completed(storage_key: str) -> dict[str, str]:
        async with session_factory() as db:
            result = await db.execute(
                select(Generation).where(Generation.id == generation_id)
            )
            generation = result.scalar_one_or_none()
            if generation is None:
                raise GenerationNotFoundError(
                    f"Generation not found: {generation_id}"
                )
            generation.s3_object_key = storage_key
            generation.generation_status = GenerationStatus.COMPLETED
            await db.commit()
        return {"generation_id": generation_id, "status": "completed"}

    try:
        generation_data = await ctx.step.run("claim-generation", claim_generation)
        if not generation_data["claimed"]:
            logger.info(
                "Skipping duplicate or terminal generation event %s",
                generation_id,
            )
            return {"generation_id": generation_id, "status": "skipped"}
        storage_key = await ctx.step.run(
            "generate-audio", generate_and_store_audio, generation_data
        )
        return await ctx.step.run(
            "mark-generation-completed", mark_generation_completed, storage_key
        )
    except Exception:
        # Inngest numbers attempts from zero, so the configured retry count
        # is also the final attempt number.
        if ctx.attempt >= _GENERATION_RETRIES:
            async with session_factory() as db:
                result = await db.execute(
                    select(Generation).where(Generation.id == generation_id)
                )
                generation = result.scalar_one_or_none()
                if generation is not None:
                    generation.generation_status = GenerationStatus.FAILED
                    await db.commit()
        logger.exception("Audio generation failed for generation %s", generation_id)
        raise


functions = [generate_generation_audio]
