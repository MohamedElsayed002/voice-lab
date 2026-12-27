from typing import Any

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import create_s3_client
from app.models.generations import Generation, VisibilityStatus
from app.exceptions.handlers import NotFoundException

class GenerationHistoryService:
    def __init__(self, db: AsyncSession, s3_client: Any | None = None) -> None:
        self.db = db
        self.s3_client = s3_client or create_s3_client()


    # Using Fuzzy search / Full text search and GIN index
    async def search_for_public_generation(
        self,
        search_term: str,
        limit: int = 10,
    ) -> list[dict[str, Any]]:

        search_term = search_term.strip()

        if not search_term:
            return []

        search_document = func.to_tsvector(
            "simple",
            func.coalesce(Generation.text, "") + " "
        )

        ts_query = func.websearch_to_tsquery(
            "simple",
            search_term
        )

        # Full text matching
        full_text_matching = search_document.op("@@")(
            ts_query
        )

        # Trigram fuzzy matching
        fuzzy_match = Generation.text.op("%>")(
            search_term
        )

        # Combine the two search techniques
        search_condition = or_(
            full_text_matching,
            fuzzy_match
        )

        # Calculate relevance
        full_text_rank = func.ts_rank_cd(
            search_document,
            ts_query
        )

        fuzzy_rank = func.similarity(
            Generation.text,
            search_term
        )

        relevance_score = (
            full_text_rank + fuzzy_rank
        )

        statement  = (
            select(
                Generation.id,
                Generation.text,
                Generation.created_at,
                Generation.provider,
                Generation.text
            )
            .where(
                Generation.status == VisibilityStatus.PUBLIC,
                # Generation.self.generation_status == GenerationStatus
                # Generation.s3_object_key.is_not(None),
                search_condition
            )
            .order_by(
                relevance_score.desc()
            )
            .limit(limit)
        )

        result = await self.db.execute(statement)
        return [dict(record) for record in result.mappings().all()]

    async def generation_status(
            self,
            generation_id: str,
            user_id: str
    ):

        result = await self.db.execute(
            select(Generation).where(Generation.id == generation_id, Generation.user_id == user_id)
        )

        data = result.scalar_one_or_none()

        if data is None:
            raise NotFoundException("Generation", generation_id)

        return {
            "generation_status": data.generation_status.value,
            "audio_url": self._audio_url(data),
        }

    async def get_user_generation_history(self, user_id: str) -> list[dict[str, Any]]:
        result = await self.db.execute(
            select(Generation).where(Generation.user_id == user_id).order_by(Generation.created_at.desc()).limit(10)
        )
        return [self._serialize(record) for record in result.scalars().all()]

    def _serialize(self, record: Generation) -> dict[str, Any]:
        last_activity = max(
            timestamp
            for timestamp in (
                record.created_at,
                record.updated_at,
                record.heartbeat_at,
                record.execution_started_at,
            )
            if timestamp is not None
        )

        return {
            "id": record.id,
            "voice_id": record.voice_id,
            "voice_name": record.voice_name,
            "text": record.text,
            "audio_url": self._audio_url(record),
            "temperature": record.temperature,
            "top_p": record.top_p,
            "top_k": record.top_k,
            "repetition_penalty": record.repetition_penalty,
            "status": record.status,
            "provider": record.provider,
            "created_at": record.created_at,
            "generation_status": record.generation_status.value,
            "last_activity": last_activity,
        }

    def _audio_url(self, record: Generation) -> str | None:
        if not record.s3_object_key:
            return None
        return self.s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.BUCKET_NAME, "Key": record.s3_object_key},
            ExpiresIn=60 * 60,
        )
