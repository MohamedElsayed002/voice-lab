import asyncio
import io
import logging
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import inngest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import session_factory
from app.core.dependencies import get_tts_provider
from app.core.exceptions import GenerationNotFoundError, ProviderError
from app.core.storage import create_s3_client
from app.inngest.client import inngest_client
from app.models.generations import Generation
from app.schema.visibility import GenerationStatus
from app.services.voices_services import VoiceService
from app.providers.base import AudioResult

logger = logging.getLogger(__name__)
_GENERATION_CHUNK_SIZE = 100
_GENERATION_RETRIES = 3


def _split_text(text: str, max_length: int = _GENERATION_CHUNK_SIZE) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_length, len(text))
        if end < len(text):
            boundary = max(
                (index for index in range(start, end) if text[index].isspace()),
                default=-1,
            )
            if boundary > start:
                end = boundary + 1
        chunks.append(text[start:end])
        start = end
    return chunks


def _combine_wav_segments(segments: list[bytes]) -> bytes:
    if len(segments) == 1:
        return segments[0]

    frames: list[bytes] = []
    expected = None
    for segment in segments:
        with wave.open(io.BytesIO(segment), "rb") as wav_file:
            params = wav_file.getparams()
            if expected is None:
                expected = params
            elif (params.nchannels, params.sampwidth, params.framerate, params.comptype) != (
                expected.nchannels, expected.sampwidth, expected.framerate, expected.comptype
            ):
                raise ProviderError("Audio chunks have incompatible WAV formats.")
            frames.append(wav_file.readframes(wav_file.getnframes()))

    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setparams(expected)
        for segment_frames in frames:
            wav_file.writeframes(segment_frames)
    return output.getvalue()


@inngest_client.create_function(
    fn_id="generation-audio-generation",
    trigger=inngest.TriggerEvent(event="generation/queued"),
    retries=_GENERATION_RETRIES
)
async def generate_generation_audio(ctx: inngest.Context) -> dict[str, Any]:
    generation_id = str(ctx.event.data["generation_id"])
    language = str(ctx.event.data["language"])
    metadata = dict(ctx.event.data.get("metadata") or {})

    async def get_generation() -> dict[str, Any]:
        async with session_factory() as db:
            result = await db.execute(
                select(Generation).where(Generation.id == generation_id)
            )
            generation = result.scalar_one_or_none()
            if generation is None:
                raise GenerationNotFoundError(
                    f"Generation not found: {generation_id}"
                )
            generation.generation_status = GenerationStatus.PROCESSING
            await db.commit()
            return {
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
        voice_id = generation["voice_id"]
        voice_reference: str = generation["voice_name"]

        if voice_id is not None:
            async with session_factory() as voice_db:
                _, reference_audio = await VoiceService().get_voice_reference_audio(
                    voice_db,
                    voice_id,
                    generation["user_id"],
                )
            with TemporaryDirectory(prefix="voice-reference-") as temp_dir:
                reference_path = Path(temp_dir) / "reference.wav"
                reference_path.write_bytes(reference_audio)
                audio_segments = [
                    await provider.generate(
                        text=chunk,
                        voice_reference=str(reference_path),
                        language=language,
                        metadata=metadata,
                    )
                    for chunk in _split_text(generation["text"])
                ]
        else:
            audio_segments = [
                await provider.generate(
                    text=chunk,
                    voice_reference=voice_reference,
                    language=language,
                    metadata=metadata,
                )
                for chunk in _split_text(generation["text"])
            ]

        if any(segment.format.lower() != "wav" for segment in audio_segments):
            raise ProviderError("Chunked generation currently requires WAV output.")

        first_segment = audio_segments[0]
        audio_result = AudioResult(
            data=_combine_wav_segments([segment.data for segment in audio_segments]),
            sample_rate=first_segment.sample_rate,
            format="wav",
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
            ContentType="audio/wav",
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

    generation_data: dict[str, Any] | None = None
    try:
        generation_data = await ctx.step.run("get-generation", get_generation)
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
