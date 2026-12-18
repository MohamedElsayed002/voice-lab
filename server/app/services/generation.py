

import hashlib
import json
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    GenerationNotFoundError,
    InvalidRequestError
)

from app.core.storage.local_storage import StorageBackend
from app.models.generations import Generation 
from app.schema.generation import GenerationRequest
from app.services.voices_services import VoiceService
from app.providers.base import TTSProvider
from app.schema.visibility import VisibilityStatus, GenerationStatus

from app.repositories.idempotency import IdempotencyRepository
from app.exceptions.handlers import ConflictException

from collections.abc import Callable
import logging

import inngest

from app.inngest.client import inngest_client


logger = logging.getLogger(__name__)

class GenerationService:
    def __init__(
            self,
            db: AsyncSession,
            voice_db: AsyncSession,
            provider_factory: Callable[[str | None], TTSProvider],
            storage: StorageBackend,
            voice_service: VoiceService,
            idem_repo: IdempotencyRepository
    ):
        self.db = db 
        self.voice_db = voice_db
        self.provider_factory = provider_factory
        self.storage = storage
        self.voice_service = voice_service
        self.idem_repo = idem_repo

    async def create_generation(
        self,
        request: GenerationRequest,
        user_id: str,
        idem_key: str
    ) -> tuple[dict, int]:
        
        self._validate(request)
        idem_key = idem_key.strip()

        if not idem_key:
            raise InvalidRequestError("Idempotency-Key must not be empty.")

        provider_name = request.provider.strip().lower()
        request_hash = self._request_hash(request, provider_name)
        request_path = "/generation"

        await self.idem_repo.delete_expired(key=idem_key, user_id=user_id)

        existing = await self.idem_repo.get_by_key(idem_key, user_id)
        
        if existing is not None:
            return await self._existing_generation_result(
                existing, request_path, request_hash
            )

        # Constructing a Chatterbox provider loads its model. Keep that work
        # out of the request path; the Inngest worker creates it when needed.
        if provider_name in {"chatterbox", "chatterbox-turbo"}:
            supports_voice_cloning = True
            predefined_voices: tuple[str, ...] = ()
            if provider_name == "chatterbox-turbo" and request.language.lower() != "en":
                raise InvalidRequestError(
                    "Chatterbox Turbo only supports English."
                )
        else:
            provider = self.provider_factory(provider_name)
            capabilities = provider.capabilities()
            supports_voice_cloning = capabilities.supports_voice_cloning
            predefined_voices = capabilities.predefined_voices

            if provider_name == "elevenlabs":
                if not request.voice_id or not request.voice_id.strip():
                    raise InvalidRequestError("An ElevenLabs voice ID is required.")
                request.voice_id = request.voice_id.strip()
                predefined_voices = (request.voice_id,)

            if not supports_voice_cloning and not capabilities.supports_predefined_voices:
                raise InvalidRequestError(
                    "This provider does not support voice references or preset voices."
                )

            if request.language.lower() not in capabilities.supported_languages:
                raise InvalidRequestError(f"Unsupported language: {request.language}")

        if supports_voice_cloning:
            if not request.voice_id:
                raise InvalidRequestError("Custom voice must be selected")

        if not user_id:
            raise InvalidRequestError("An authenticated user is required.")

        if supports_voice_cloning:
            voice = await self.voice_service.get_voice(
                self.voice_db,
                request.voice_id,
                user_id,
            )
            generation_voice_id = request.voice_id
            voice_name = voice["name"]
        else:
            if request.voice_id not in predefined_voices:
                raise InvalidRequestError("Unsupported preset voice.")
            generation_voice_id = None
            voice_name = request.voice_id

        # Release the read connection after voice validation; Inngest retrieves
        # the reference audio when it starts the queued job.
        if self.voice_db is not None:
            await self.voice_db.commit()

        record = Generation(
            user_id=user_id,
            voice_id=generation_voice_id,
            text=request.text,
            voice_name=voice_name,
            s3_object_key=None,
            temperature=request.metadata.get("temperature", 0.8),
            top_p=request.metadata.get("top_p", 0.95),
            top_k=request.metadata.get("top_k", 1000),
            repetition_penalty=request.metadata.get("repetition_penalty", 1.2),
            status=VisibilityStatus.PRIVATE,
            provider=provider_name,
            generation_status=GenerationStatus.QUEUED
        )

        self.db.add(record)
        await self.db.flush()
        generation_id = record.id

        try:
            idempotency_record = await self.idem_repo.create_lock(
                key=idem_key,
                user_id=user_id,
                request_path=request_path,
                request_hash=request_hash,
                generation_id=str(generation_id),
            )
            await self.db.commit()
        except IntegrityError:
            await self.db.rollback()
            existing = await self.idem_repo.get_by_key(idem_key, user_id)
            if existing is None:
                raise
            return await self._existing_generation_result(
                existing, request_path, request_hash
            )

        try:
            await inngest_client.send(
                inngest.Event(
                    name="generation/queued",
                    data={
                        "generation_id": str(generation_id),
                        "provider": provider_name,
                        "concurrency_group": (
                            "chatterbox"
                            if provider_name.startswith("chatterbox")
                            else provider_name
                        ),
                        "language": request.language,
                        "metadata": request.metadata,
                    },
                )
            )
        except Exception:
            record.generation_status = GenerationStatus.FAILED
            await self.db.commit()
            raise

        response_body = {
            "generation_id": str(generation_id),
            "generation_status": GenerationStatus.QUEUED.value,
            "message": "Audio generation queued.",
            "audio_url": None,
        }

        await self.idem_repo.complete(
            idempotency_record,
            response_body=json.dumps(response_body, separators=(",", ":")),
            status_code=202,
        )
        
        await self.db.commit()
        return response_body, 202

    async def _existing_generation_result(
        self,
        idempotency_record,
        request_path: str,
        request_hash: str,
    ) -> tuple[dict, int]:
        if (
            idempotency_record.request_path != request_path
            or idempotency_record.request_hash != request_hash
        ):
            raise ConflictException(
                "This Idempotency-Key was already used with a different request."
            )

        stored_response = idempotency_record.response_body
        if stored_response is not None:
            return (
                json.loads(stored_response),
                idempotency_record.response_status_code or 202,
            )

        if idempotency_record.generation_id is not None:
            generation = await self.db.get(
                Generation, idempotency_record.generation_id
            )
            if generation is not None:
                return (
                    {
                        "generation_id": generation.id,
                        "generation_status": generation.generation_status.value,
                        "message": "This request already has a generation.",
                        "audio_url": None,
                    },
                    202,
                )

        raise ConflictException(
            "This Idempotency-Key is currently being processed. Retry shortly."
        )

    @staticmethod
    def _request_hash(request: GenerationRequest, provider_name: str) -> str:
        payload = request.model_dump(mode="json")
        payload["provider"] = provider_name
        payload["language"] = request.language.strip().lower()
        canonical_payload = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()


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

