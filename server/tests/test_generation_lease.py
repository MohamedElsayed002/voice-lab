import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import OperationalError

from app.repositories import generation_lease
from app.services.background_inngest_logic import heartbeat


class FakeSession:
    def __init__(self, rowcount: int, scalar_value=None) -> None:
        self.rowcount = rowcount
        self.scalar_value = scalar_value
        self.statement = None
        self.statements = []
        self.committed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        pass

    async def execute(self, statement):
        self.statement = statement
        self.statements.append(statement)
        return FakeResult(self.rowcount, self.scalar_value)

    async def commit(self) -> None:
        self.committed = True


class FakeResult:
    def __init__(self, rowcount: int, scalar_value) -> None:
        self.rowcount = rowcount
        self.scalar_value = scalar_value

    def scalar_one_or_none(self):
        return self.scalar_value

    def one_or_none(self):
        return self.scalar_value


@pytest.mark.asyncio
async def test_renew_lease_only_updates_current_unexpired_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = FakeSession(rowcount=1, scalar_value="generation-1")
    monkeypatch.setattr(generation_lease, "session_factory", lambda: session)

    renewed = await generation_lease.renew_lease(
        "generation-1",
        "run-1",
        "lease-token",
    )

    assert renewed
    assert session.committed
    sql = str(session.statements[0].compile(dialect=postgresql.dialect()))
    assert "generations.lease_token =" in sql
    assert "generations.worker_run_id =" in sql
    assert "generations.lease_expires_at > now()" in sql
    assert "generations.generation_status =" in sql


@pytest.mark.asyncio
async def test_claim_generation_assigns_a_fresh_fenced_lease(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    generation = SimpleNamespace(
        id="generation-1",
        text="hello",
        user_id="user-1",
        voice_id=None,
        voice_name="voice",
        provider="mock",
        lease_token="new-token",
        attempt_number=2,
        lease_expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
        execution_started_at=datetime.now(timezone.utc),
    )
    session = FakeSession(rowcount=1, scalar_value=generation)
    monkeypatch.setattr(generation_lease, "session_factory", lambda: session)
    monkeypatch.setattr(generation_lease, "uuid4", lambda: "new-token")

    claimed = await generation_lease.claim_generation("generation-1", "run-1")

    assert claimed is not None
    assert claimed.lease_token == "new-token"
    assert claimed.attempt_number == 2
    assert claimed.execution_started_at == generation.execution_started_at
    assert session.committed
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "generations.generation_status =" in sql
    assert "generations.worker_run_id =" in sql
    assert "generations.lease_expires_at <= now()" in sql
    assert "lease_token=" in sql
    assert "attempt_number=" in sql
    assert "coalesce(generations.execution_started_at, now())" in sql
    assert "INTERVAL '120 seconds'" in sql


@pytest.mark.asyncio
async def test_renew_lease_returns_false_when_no_row_is_updated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = FakeSession(rowcount=0)
    monkeypatch.setattr(generation_lease, "session_factory", lambda: session)

    assert not await generation_lease.renew_lease(
        "generation-1",
        "run-1",
        "stale-token",
    )
    sql = str(session.statements[0].compile(dialect=postgresql.dialect()))
    assert "generations.lease_token =" in sql


@pytest.mark.asyncio
async def test_completion_rejects_stale_lease_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = FakeSession(rowcount=0)
    monkeypatch.setattr(generation_lease, "session_factory", lambda: session)

    completed = await generation_lease.complete_generation(
        "generation-1",
        "stale-token",
        "audio.wav",
    )

    assert not completed
    assert not session.committed
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "generations.generation_status =" in sql
    assert "generations.lease_token =" in sql
    assert "generations.lease_expires_at > now()" in sql


@pytest.mark.asyncio
async def test_failure_handler_can_fail_an_expired_lease_for_its_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = FakeSession(rowcount=0)
    monkeypatch.setattr(generation_lease, "session_factory", lambda: session)

    failed = await generation_lease.fail_generation_for_run(
        "generation-1",
        "failed-run",
    )

    assert not failed
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "generations.worker_run_id =" in sql
    assert "generations.generation_status =" in sql
    assert "generations.lease_expires_at > now()" not in sql


@pytest.mark.asyncio
async def test_renew_lease_retries_transient_database_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0
    delays: list[float] = []

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OperationalError("renew", {}, OSError("temporary failure"))
        return True

    async def sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)
    monkeypatch.setattr(heartbeat.asyncio, "sleep", sleep)
    loop = asyncio.get_running_loop()

    deadline = await heartbeat._renew_lease_with_retry(
        "generation-1",
        "run-1",
        "lease-token",
        loop.time() + 60,
    )

    assert attempts == 2
    assert delays == [1]
    assert deadline > loop.time()


@pytest.mark.asyncio
async def test_renew_lease_retries_a_timed_out_connection_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            await asyncio.Event().wait()
        return True

    async def sleep(_delay: float) -> None:
        pass

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)
    monkeypatch.setattr(heartbeat, "MAX_RENEWAL_RETRIES", 1)
    monkeypatch.setattr(heartbeat, "MAX_RENEWAL_CALL_SECONDS", 0.01)
    monkeypatch.setattr(heartbeat.asyncio, "sleep", sleep)
    loop = asyncio.get_running_loop()

    await heartbeat._renew_lease_with_retry(
        "generation-1",
        "run-1",
        "lease-token",
        loop.time() + 30,
    )

    assert attempts == 2


@pytest.mark.asyncio
async def test_renew_lease_stops_retrying_after_lease_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        nonlocal attempts
        attempts += 1
        raise OperationalError("renew", {}, OSError("temporary failure"))

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)
    loop = asyncio.get_running_loop()

    with pytest.raises(heartbeat.LeaseRenewalError):
        await heartbeat._renew_lease_with_retry(
            "generation-1",
            "run-1",
            "lease-token",
            loop.time() - 1,
        )

    assert attempts == 1


@pytest.mark.asyncio
async def test_heartbeat_loss_cancels_audio_operation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0
    operation_started = asyncio.Event()

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        nonlocal attempts
        attempts += 1
        return attempts == 1

    async def operation() -> None:
        operation_started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)
    monkeypatch.setattr(heartbeat, "HEARTBEAT_INTERVAL_SECONDS", 0.01)

    with pytest.raises(heartbeat.LeaseLostError):
        await heartbeat.run_with_heartbeat(
            generation_id="generation-1",
            worker_run_id="run-1",
            lease_token="lease-token",
            lease_expires_at=(
                datetime.now(timezone.utc) + timedelta(minutes=2)
            ).isoformat(),
            execution_started_at=datetime.now(timezone.utc).isoformat(),
            max_execution_seconds=30,
            operation=operation,
        )

    assert operation_started.is_set()
    assert attempts == 2


@pytest.mark.asyncio
async def test_stale_lease_prevents_operation_from_starting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operation_started = False

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        return False

    async def operation() -> None:
        nonlocal operation_started
        operation_started = True

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)

    with pytest.raises(heartbeat.LeaseLostError):
        await heartbeat.run_with_heartbeat(
            generation_id="generation-1",
            worker_run_id="run-1",
            lease_token="stale-token",
            lease_expires_at=(
                datetime.now(timezone.utc) + timedelta(minutes=2)
            ).isoformat(),
            execution_started_at=datetime.now(timezone.utc).isoformat(),
            max_execution_seconds=30,
            operation=operation,
        )

    assert not operation_started


@pytest.mark.asyncio
async def test_execution_deadline_cancels_a_stuck_operation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operation_started = asyncio.Event()
    operation_cancelled = asyncio.Event()

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        return True

    async def operation() -> None:
        operation_started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            operation_cancelled.set()
            raise

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)

    with pytest.raises(TimeoutError, match="maximum execution time"):
        await heartbeat.run_with_heartbeat(
            generation_id="generation-1",
            worker_run_id="run-1",
            lease_token="lease-token",
            lease_expires_at=(
                datetime.now(timezone.utc) + timedelta(minutes=2)
            ).isoformat(),
            execution_started_at=datetime.now(timezone.utc).isoformat(),
            max_execution_seconds=0.01,
            operation=operation,
        )

    assert operation_started.is_set()
    assert operation_cancelled.is_set()


@pytest.mark.asyncio
async def test_expired_total_deadline_does_not_start_a_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operation_started = False

    async def renew_lease(
        _generation_id: str,
        _worker_run_id: str,
        _lease_token: str,
    ) -> bool:
        return True

    async def operation() -> None:
        nonlocal operation_started
        operation_started = True

    monkeypatch.setattr(heartbeat, "renew_lease", renew_lease)

    with pytest.raises(TimeoutError, match="maximum execution time"):
        await heartbeat.run_with_heartbeat(
            generation_id="generation-1",
            worker_run_id="run-1",
            lease_token="lease-token",
            lease_expires_at=(
                datetime.now(timezone.utc) + timedelta(minutes=2)
            ).isoformat(),
            execution_started_at=(
                datetime.now(timezone.utc) - timedelta(seconds=30)
            ).isoformat(),
            max_execution_seconds=10,
            operation=operation,
        )

    assert not operation_started
