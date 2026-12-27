from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.encoders import jsonable_encoder
from sqlalchemy.dialects import postgresql

from app.models.generations import VisibilityStatus
from app.schema.generation import GenerationSearchItem
from app.services.generation_history import GenerationHistoryService


class FakeDatabase:
    def __init__(self, rows=()) -> None:
        self.statement = None
        self.rows = rows

    async def execute(self, statement):
        self.statement = statement
        return SimpleNamespace(
            mappings=lambda: SimpleNamespace(all=lambda: self.rows),
        )


@pytest.mark.asyncio
async def test_public_generation_search_selects_only_returned_fields() -> None:
    db = FakeDatabase()
    service = GenerationHistoryService(db, s3_client=object())  # type: ignore[arg-type]

    await service.search_for_public_generation("Egypt")

    compiled = db.statement.compile(dialect=postgresql.dialect())
    params = compiled.params.values()
    selected_columns = list(db.statement.selected_columns)

    assert VisibilityStatus.PUBLIC in params
    assert [column.key for column in selected_columns] == [
        "id",
        "text",
        "created_at",
        "provider",
        "text"
    ]


@pytest.mark.asyncio
async def test_public_generation_search_returns_serializable_items() -> None:
    record = {
        "id": "generation-1",
        "text": "Egypt is an ancient civilization",
        "created_at": datetime(2026, 11, 25, tzinfo=timezone.utc),
        "provider": "chatterbox",
    }
    service = GenerationHistoryService(
        FakeDatabase([record]), s3_client=object()  # type: ignore[arg-type]
    )

    results = await service.search_for_public_generation("Egypt")

    assert results == [record]
    assert GenerationSearchItem.model_validate(results[0])
    assert jsonable_encoder(results) == [
        {
            "id": "generation-1",
            "text": "Egypt is an ancient civilization",
            "created_at": "2026-11-25T00:00:00+00:00",
            "provider": "chatterbox",
        }
    ]


def test_generation_history_last_activity_uses_latest_timestamp() -> None:
    created_at = datetime(2026, 11, 25, tzinfo=timezone.utc)
    updated_at = datetime(2026, 11, 26, tzinfo=timezone.utc)
    execution_started_at = datetime(2026, 11, 27, tzinfo=timezone.utc)
    heartbeat_at = datetime(2026, 11, 28, tzinfo=timezone.utc)
    record = SimpleNamespace(
        id="generation-1",
        voice_id=None,
        voice_name="Test voice",
        text="Hello",
        s3_object_key=None,
        temperature=0.7,
        top_p=0.9,
        top_k=50,
        repetition_penalty=1.0,
        status=VisibilityStatus.PRIVATE,
        provider="chatterbox",
        created_at=created_at,
        updated_at=updated_at,
        execution_started_at=execution_started_at,
        heartbeat_at=heartbeat_at,
        generation_status=SimpleNamespace(value="processing"),
    )
    service = GenerationHistoryService(FakeDatabase(), s3_client=object())  # type: ignore[arg-type]

    result = service._serialize(record)

    assert result["last_activity"] == heartbeat_at
