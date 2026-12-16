

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    GenerationNotFoundError,
    ProviderError,
    InvalidRequestError
)

from app.core.storage.local_storage import StorageBackend
from app.models.generations import Generation 
from app.schema.generation import GenerationRequest
from app.services.voices_services import VoiceService
from app.providers.base import AudioResult, TTSProvider
from app.schema.visibility import VisibilityStatus

from typing import Any
from app.core.storage import create_s3_client
import asyncio
from app.core.config import settings
from botocore.exceptions import BotoCoreError, ClientError
from app.exceptions.handlers import ServiceUnavailableException

from collections.abc import Callable
import io
import logging
import wave

import inngest

from app.inngest.client import inngest_client


_GENERATION_CHUNK_SIZE = 100
logger = logging.getLogger(__name__)


def _split_text(text: str, max_length: int = _GENERATION_CHUNK_SIZE) -> list[str]:
    """Split text into bounded chunks, preferring whitespace boundaries."""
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
    """Join PCM frames from WAV segments with matching audio parameters."""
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

class GenerationService:
    def __init__(
            self,
            db: AsyncSession,
            voice_db: AsyncSession,
            provider_factory: Callable[[str | None], TTSProvider],
            storage: StorageBackend,
            voice_service: VoiceService,
            s3_client: Any | None = None
    ):
        self.db = db 
        self.voice_db = voice_db
        self.provider_factory = provider_factory
        self.storage = storage
        self.voice_service = voice_service
        self.s3_client = s3_client or create_s3_client()

    async def create_generation(
        self,
        request: GenerationRequest,
        user_id: str,
    ):
        self._validate(request)
        provider = self.provider_factory(request.provider.strip().lower())
        capabilities = provider.capabilities()

        if not capabilities.supports_voice_cloning and not capabilities.supports_predefined_voices:
            raise InvalidRequestError(
                "This provider does not support voice references or preset voices."
            )

        if capabilities.supports_voice_cloning:
            if not request.voice_id:
                raise InvalidRequestError("Custom voice must be selected")

        if request.language.lower() not in capabilities.supported_languages:
            raise InvalidRequestError(f"Unsupported language: {request.language}")

        if not user_id:
            raise InvalidRequestError("An authenticated user is required.")

        if capabilities.supports_voice_cloning:
            voice, reference_audio = await self.voice_service.get_voice_reference_audio(
                self.voice_db,
                request.voice_id,
                user_id,
            )
            generation_voice_id = request.voice_id
            voice_name = voice.name if hasattr(voice, "name") else voice["name"]
            provider_voice = None
        else:
            if request.voice_id not in capabilities.predefined_voices:
                raise InvalidRequestError("Unsupported OpenAI voice.")
            reference_audio = None
            generation_voice_id = None
            voice_name = request.voice_id
            provider_voice = request.voice_id

        # Voice lookup is complete. Release its read connection while the
        # model runs, which can take several minutes.
        if self.voice_db is not None:
            await self.voice_db.commit()

        record = Generation(
            user_id=user_id,
            voice_id=generation_voice_id,
            text=request.text,
            voice_name=voice_name,
            s3_object_key="",
            temperature=request.metadata.get("temperature", 0.8),
            top_p=request.metadata.get("top_p", 0.95),
            top_k=request.metadata.get("top_k", 1000),
            repetition_penalty=request.metadata.get("repetition_penalty", 1.2),
            status=VisibilityStatus.PRIVATE,
            provider=request.provider.strip().lower()
        )

        self.db.add(record)
        await self.db.commit()
        await self.db.refresh(record)
        generation_id = record.id
        # Do not hold a database connection during slow model inference.
        # The session can check out a fresh connection when saving the key.
        await self.db.commit()

        try:
            chunks = _split_text(request.text)
            audio_segments = []
            if reference_audio is None:
                for chunk in chunks:
                    segment = await provider.generate(
                        text=chunk,
                        voice_reference=provider_voice,
                        language=request.language,
                        metadata=request.metadata
                    )
                    audio_segments.append(segment)
            else:
                with TemporaryDirectory(prefix="voice-reference-") as temp_dir:
                    reference_path = Path(temp_dir) / "reference.wav"
                    reference_path.write_bytes(reference_audio)
                    for chunk in chunks:
                        segment = await provider.generate(
                            text=chunk,
                            voice_reference=str(reference_path),
                            language=request.language,
                            metadata=request.metadata
                        )
                        audio_segments.append(segment)

            if any(segment.format.lower() != "wav" for segment in audio_segments):
                raise ProviderError("Chunked generation currently requires WAV output.")
            first_segment = audio_segments[0]
            result = AudioResult(
                data=_combine_wav_segments([segment.data for segment in audio_segments]),
                sample_rate=first_segment.sample_rate,
                format="wav",
            )
            storage_key = f"generations/{user_id}/{generation_id}.{result.format}"
            # self.storage.save_bytes(storage_key, result.data, content_type=f"audio/{result.format}")

            content_types = {
                "wav": "audio/wav",
                "mp3": "audio/mpeg",
                "ogg": "audio/ogg"
            }

            content_type = content_types.get(result.format.lower())

            if content_type is None:
                raise InvalidRequestError("Unsupported audio format")

            await asyncio.to_thread(
                self.s3_client.put_object,
                Bucket=settings.BUCKET_NAME,
                Key=storage_key,
                Body=result.data,
                ContentType=content_type
            )



            # `status` is the public/private visibility enum, not generation
            # progress. A stored object key indicates that audio is available.
            record.s3_object_key = storage_key
            await self.db.commit()

            await inngest_client.send(
                    inngest.Event(
                        name="generation/completed",
                        data={"generation_id": str(generation_id)},
                    )
                )
            
        except ProviderError as exc:
            await self.db.rollback()
            raise
        except (BotoCoreError, ClientError) as error:
            await self.db.rollback()
            raise ServiceUnavailableException("Voice storage is temporarily unavailable ") from error
        except Exception:
            await self.db.rollback()
            raise

        return self._serialize_audio(record)


    async def get_generation(self, generation_id: str) -> Generation:
        record = await self.db.get(Generation, generation_id)

        if record is None:
            raise GenerationRequest(f"No generation with id {generation_id}")

        return record

    async def get_audio_bytes(self, generation_id: str) -> bytes:
        record = await self.get_generation(generation_id)

        if not record.s3_object_key:
            raise GenerationNotFoundError(f"Generation '{generation_id}' has no audio available")
        return self.storage.load_bytes(record.s3_object_key)

    
    @staticmethod
    def _validate(request: GenerationRequest) -> None:
        if not request.text.strip():
            raise InvalidRequestError("text must not be empty")

        if len(request.text) > 2000:
            raise InvalidRequestError(
                f"text exceeds max length of 2000 characters"
            )

    def _serialize_audio(self, voice):
        return {
            "audio_url": self.s3_client.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.BUCKET_NAME, "Key": voice.s3_object_key},
                ExpiresIn=60*60,
            ),
        }
