from types import SimpleNamespace
from typing import Any

import pytest

from app.services.background_inngest_logic import dispatcher_queued_generaiton


class FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self.rows = rows

    def scalars(self) -> "FakeResult":
        return self

    def all(self) -> list[Any]:
        return self.rows


class FakeSession:
    def __init__(self, results: list[list[Any]]) -> None:
        self.results = iter(results)
        self.added: list[Any] = []
        self.commits = 0

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *_: Any) -> None:
        pass

    async def execute(self, _: Any) -> FakeResult:
        return FakeResult(next(self.results))

    def add(self, value: Any) -> None:
        self.added.append(value)

    async def commit(self) -> None:
        self.commits += 1


@pytest.mark.asyncio
async def test_repairs_queued_generation_from_persisted_dispatch_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "generation_id": "generation-1",
        "provider": "chatterbox",
        "concurrency_group": "chatterbox",
        "language": "en",
        "metadata": {},
    }
    generation = SimpleNamespace(
        id="generation-1",
        dispatch_payload=payload,
    )
    session = FakeSession([[generation], []])
    monkeypatch.setattr(
        dispatcher_queued_generaiton,
        "session_factory",
        lambda: session,
    )

    repaired_count, unrecoverable_count = (
        await dispatcher_queued_generaiton.repair_missing_queued_generation_events()
    )

    assert (repaired_count, unrecoverable_count) == (1, 0)
    assert len(session.added) == 1
    assert session.added[0].event_name == "generation/queued"
    assert session.added[0].payload == payload
    assert session.added[0].status == "pending"
    assert session.commits == 1


@pytest.mark.asyncio
async def test_reports_queued_generation_without_recoverable_payload(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    session = FakeSession([[], ["legacy-generation"]])
    monkeypatch.setattr(
        dispatcher_queued_generaiton,
        "session_factory",
        lambda: session,
    )

    repaired_count, unrecoverable_count = (
        await dispatcher_queued_generaiton.repair_missing_queued_generation_events()
    )

    assert (repaired_count, unrecoverable_count) == (0, 1)
    assert session.added == []
    assert any(
        getattr(record, "generation_ids", []) == ["legacy-generation"]
        for record in caplog.records
    )
