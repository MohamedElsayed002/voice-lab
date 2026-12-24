from types import SimpleNamespace

import pytest

from app.services.background_inngest_logic import generation_inngest


class FakeStep:
    def __init__(self) -> None:
        self.name: str | None = None
        self.args = ()

    async def run(self, name, function, *args):
        self.name = name
        self.args = args
        return await function(*args)


@pytest.mark.asyncio
async def test_failure_handler_fails_generation_using_original_run_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded: list[tuple[str, str]] = []

    async def fail_generation_for_run(
        generation_id: str,
        worker_run_id: str,
    ) -> bool:
        recorded.append((generation_id, worker_run_id))
        return True

    monkeypatch.setattr(
        generation_inngest,
        "fail_generation_for_run",
        fail_generation_for_run,
    )
    step = FakeStep()
    ctx = SimpleNamespace(
        event=SimpleNamespace(
            data={
                "run_id": "failed-run",
                "event": {
                    "data": {
                        "generation_id": "generation-1",
                    }
                },
            }
        ),
        step=step,
    )

    await generation_inngest.handle_generation_failure(ctx)

    assert step.name == "mark-generation-failed"
    assert step.args == ("generation-1", "failed-run")
    assert recorded == [("generation-1", "failed-run")]


@pytest.mark.asyncio
async def test_failure_handler_rejects_malformed_failure_event() -> None:
    ctx = SimpleNamespace(
        event=SimpleNamespace(data={"run_id": "failed-run"}),
        step=FakeStep(),
    )

    with pytest.raises(ValueError, match="original event"):
        await generation_inngest.handle_generation_failure(ctx)
