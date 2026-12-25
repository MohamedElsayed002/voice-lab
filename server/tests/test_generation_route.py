import pytest

from app.main import create_generation
from app.routes import generation as generation_routes
from app.schema.generation import GenerationRequest


class FakeGenerationService:
    def __init__(self) -> None:
        self.user_id: str | None = None

    async def create_generation(
        self,
        request: GenerationRequest,
        user_id: str,
    ):
        self.user_id = user_id
        return type("GenerationRecord", (), {"id": "generation-1", "status": "completed"})()


@pytest.mark.asyncio
async def test_generation_route_passes_authenticated_user_id() -> None:
    service = FakeGenerationService()

    response = await create_generation(
        GenerationRequest(text="Hello", voice_id="voice-1"),
        service,  # type: ignore[arg-type]
        {"id": "user-1"},
    )

    assert service.user_id == "user-1"
    assert response.id == "generation-1"


@pytest.mark.asyncio
async def test_search_generation_passes_query_limit_and_database(monkeypatch) -> None:
    db = object()
    expected = [{"id": "generation-1"}]
    calls = {}

    class FakeGenerationHistoryService:
        def __init__(self, session) -> None:
            calls["db"] = session

        async def search_for_public_generation(self, search_term: str, limit: int):
            calls["search_term"] = search_term
            calls["limit"] = limit
            return expected

    monkeypatch.setattr(
        generation_routes, "GenerationHistoryService", FakeGenerationHistoryService
    )

    result = await generation_routes.search_generation(q="hello", limit=5, db=db)

    assert result is expected
    assert calls == {"db": db, "search_term": "hello", "limit": 5}


def test_search_route_is_registered_before_generation_id_route() -> None:
    paths = [route.path for route in generation_routes.router.routes]

    assert paths.index("/generation/search") < paths.index("/generation/{generation_id}")
