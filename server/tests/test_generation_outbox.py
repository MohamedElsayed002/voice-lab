from types import SimpleNamespace
from typing import Any

import pytest

from app.models.generations import Generation
from app.models.outbox_event import OutboxEvent
from app.schema.generation import GenerationRequest
import app.services.generation as generation_module
from app.services.generation import GenerationService


class FakeDatabase:
    def __init__(self, *, fail_on_idempotency_flush: bool = False) -> None:
        self.added: list[Any] = []
        self.commits = 0
        self.rollbacks = 0
        self.commit_snapshots: list[dict[str, Any]] = []
        self.fail_on_idempotency_flush = fail_on_idempotency_flush

    def add(self, record: Any) -> None:
        self.added.append(record)

    async def flush(self) -> None:
        for record in self.added:
            if isinstance(record, Generation) and record.id is None:
                record.id = "generation-1"

        if self.fail_on_idempotency_flush and any(
            getattr(record, "is_idempotency_record", False)
            for record in self.added
        ):
            raise RuntimeError("idempotency insert failed")

    async def commit(self) -> None:
        self.commits += 1
        self.commit_snapshots.append(
            {
                "generation_ids": [
                    record.id
                    for record in self.added
                    if isinstance(record, Generation)
                ],
                "outbox_statuses": [
                    (record.status, record.published_at)
                    for record in self.added
                    if isinstance(record, OutboxEvent)
                ],
                "idempotency_status_codes": [
                    record.response_status_code
                    for record in self.added
                    if getattr(record, "is_idempotency_record", False)
                ],
            }
        )

    async def rollback(self) -> None:
        self.rollbacks += 1

    async def get(self, *_: Any) -> None:
        return None

    async def execute(self, *_: Any) -> SimpleNamespace:
        outbox_event = next(
            (
                record
                for record in self.added
                if isinstance(record, OutboxEvent) and record.status == "pending"
            ),
            None,
        )
        return SimpleNamespace(scalar_one_or_none=lambda: outbox_event)


class FakeIdempotencyRepository:
    def __init__(self, session: FakeDatabase) -> None:
        self.session = session
        self.record: SimpleNamespace | None = None

    async def delete_expired(self, **_: Any) -> None:
        pass

    async def get_by_key(self, key: str, user_id: str) -> SimpleNamespace | None:
        if (
            self.record is not None
            and self.record.key == key
            and self.record.user_id == user_id
        ):
            return self.record
        return None

    async def create_lock(self, **values: Any) -> SimpleNamespace:
        self.record = SimpleNamespace(
            **values,
            is_idempotency_record=True,
            response_body=None,
            response_status_code=None,
        )
        self.session.add(self.record)
        await self.session.flush()
        return self.record

    async def complete(
        self, record: SimpleNamespace, response_body: str, status_code: int
    ) -> None:
        record.response_body = response_body
        record.response_status_code = status_code
        await self.session.flush()


class FakeVoiceService:
    async def get_voice(self, *_: Any) -> dict[str, str]:
        return {"name": "Test voice"}


class FakeVoiceDatabase:
    async def commit(self) -> None:
        pass


class FakeAuditService:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def create_audit_log(self, **event: Any) -> None:
        self.events.append(event)


class FakeInngestClient:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.events: list[Any] = []

    async def send(self, event: Any) -> None:
        self.events.append(event)
        if self.error is not None:
            raise self.error


def make_service(db: FakeDatabase) -> GenerationService:
    return GenerationService(
        db=db,
        voice_db=FakeVoiceDatabase(),
        provider_factory=lambda _: None,  # Chatterbox does not need a request provider.
        storage=None,
        voice_service=FakeVoiceService(),
        idem_repo=FakeIdempotencyRepository(db),
    )


def install_service_fakes(
    monkeypatch: pytest.MonkeyPatch,
    dispatch_error: Exception | None = None,
) -> tuple[FakeAuditService, FakeInngestClient]:
    audit = FakeAuditService()
    inngest_client = FakeInngestClient(dispatch_error)
    monkeypatch.setattr(generation_module, "audit_service", audit)
    monkeypatch.setattr(generation_module, "inngest_client", inngest_client)
    return audit, inngest_client


@pytest.mark.asyncio
async def test_generation_and_outbox_are_committed_before_dispatch_wakeup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit, inngest_client = install_service_fakes(monkeypatch)
    db = FakeDatabase()
    service = make_service(db)

    response, status_code = await service.create_generation(
        GenerationRequest(
            text="Hello",
            voice_id="voice-1",
            provider="chatterbox-turbo",
        ),
        user_id="user-1",
        idem_key="key-1",
    )

    generation = next(
        record for record in db.added if isinstance(record, Generation)
    )
    outbox_event = next(
        record for record in db.added if isinstance(record, OutboxEvent)
    )
    idempotency_record = next(
        record
        for record in db.added
        if getattr(record, "is_idempotency_record", False)
    )

    assert status_code == 202
    assert response["generation_id"] == generation.id
    assert outbox_event.event_name == "generation/queued"
    assert outbox_event.payload["generation_id"] == generation.id
    assert generation.dispatch_payload == outbox_event.payload
    assert outbox_event.payload["concurrency_group"] == "chatterbox"
    assert outbox_event.status == "pending"
    assert outbox_event.published_at is None
    assert idempotency_record.response_status_code == 202
    assert db.commit_snapshots[0] == {
        "generation_ids": ["generation-1"],
        "outbox_statuses": [("pending", None)],
        "idempotency_status_codes": [202],
    }
    assert len(inngest_client.events) == 1
    assert inngest_client.events[0].name == "outbox/available"
    assert inngest_client.events[0].data == {"generation_id": generation.id}
    assert {entry["event"] for entry in audit.events} == {"GENERATION_QUEUED"}
    assert db.commits == 1
    assert db.rollbacks == 0


@pytest.mark.asyncio
async def test_idempotency_failure_rolls_back_generation_and_outbox(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_service_fakes(monkeypatch)
    db = FakeDatabase(fail_on_idempotency_flush=True)
    service = make_service(db)

    with pytest.raises(RuntimeError, match="idempotency insert failed"):
        await service.create_generation(
            GenerationRequest(
                text="Hello",
                voice_id="voice-1",
                provider="chatterbox-turbo",
            ),
            user_id="user-1",
            idem_key="key-1",
        )

    assert any(isinstance(record, Generation) for record in db.added)
    assert any(isinstance(record, OutboxEvent) for record in db.added)
    assert db.commits == 0
    assert db.rollbacks == 1


@pytest.mark.asyncio
async def test_dispatch_failure_keeps_outbox_pending_for_future_dispatcher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit, inngest_client = install_service_fakes(
        monkeypatch,
        dispatch_error=RuntimeError("temporary dispatch failure"),
    )
    db = FakeDatabase()
    service = make_service(db)

    with pytest.raises(RuntimeError, match="temporary dispatch failure"):
        await service.create_generation(
            GenerationRequest(
                text="Hello",
                voice_id="voice-1",
                provider="chatterbox-turbo",
            ),
            user_id="user-1",
            idem_key="key-1",
        )

    outbox_event = next(
        record for record in db.added if isinstance(record, OutboxEvent)
    )
    assert len(inngest_client.events) == 1
    assert outbox_event.status == "pending"
    assert outbox_event.published_at is None
    assert db.commits == 1
    assert db.rollbacks == 0
    assert any(
        entry["event"] == "GENERATION_OUTBOX_WAKEUP_FAILED"
        for entry in audit.events
    )


@pytest.mark.asyncio
async def test_retry_dispatches_pending_event_with_same_idempotency_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, inngest_client = install_service_fakes(
        monkeypatch,
        dispatch_error=RuntimeError("temporary dispatch failure"),
    )
    db = FakeDatabase()
    service = make_service(db)
    request = GenerationRequest(
        text="Hello",
        voice_id="voice-1",
        provider="chatterbox-turbo",
    )

    with pytest.raises(RuntimeError, match="temporary dispatch failure"):
        await service.create_generation(
            request,
            user_id="user-1",
            idem_key="key-1",
        )

    inngest_client.error = None
    response, status_code = await service.create_generation(
        request,
        user_id="user-1",
        idem_key="key-1",
    )

    outbox_event = next(
        record for record in db.added if isinstance(record, OutboxEvent)
    )
    assert status_code == 202
    assert response["generation_id"] == "generation-1"
    assert len(inngest_client.events) == 2
    assert all(event.name == "outbox/available" for event in inngest_client.events)
    assert outbox_event.status == "pending"
    assert db.commits == 2
