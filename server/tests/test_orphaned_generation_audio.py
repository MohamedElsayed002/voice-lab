from datetime import datetime, timedelta, timezone

import pytest

from app.services.background_inngest_logic import orphaned_generation_audio


class FakeResult:
    def __init__(self, rows: list[str]) -> None:
        self.rows = rows

    def scalars(self):
        return self

    def all(self) -> list[str]:
        return self.rows


class FakeSession:
    def __init__(self, referenced_keys: list[str]) -> None:
        self.referenced_keys = referenced_keys

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        pass

    async def execute(self, _statement):
        return FakeResult(self.referenced_keys)


class FakeS3Client:
    def __init__(self, objects: list[dict[str, object]]) -> None:
        self.objects = objects
        self.deleted_keys: list[str] = []

    def list_objects_v2(self, **_kwargs):
        return {"Contents": self.objects, "IsTruncated": False}

    def delete_object(self, *, Key: str, **_kwargs) -> None:
        self.deleted_keys.append(Key)


@pytest.mark.asyncio
async def test_cleanup_deletes_only_old_unreferenced_attempt_objects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime.now(timezone.utc)
    orphaned_key = "generations/user-1/generation-1/attempt-1.wav"
    referenced_key = "generations/user-1/generation-2/attempt-1.wav"
    recent_key = "generations/user-1/generation-3/attempt-1.wav"
    unrelated_key = "generations/user-1/generation-4/source.wav"
    s3_client = FakeS3Client(
        [
            {"Key": orphaned_key, "LastModified": now - timedelta(days=2)},
            {"Key": referenced_key, "LastModified": now - timedelta(days=2)},
            {"Key": recent_key, "LastModified": now},
            {"Key": unrelated_key, "LastModified": now - timedelta(days=2)},
        ]
    )

    monkeypatch.setattr(
        orphaned_generation_audio,
        "create_s3_client",
        lambda: s3_client,
    )
    monkeypatch.setattr(
        orphaned_generation_audio,
        "session_factory",
        lambda: FakeSession([referenced_key]),
    )

    deleted_count = (
        await orphaned_generation_audio.cleanup_orphaned_generation_audio_objects()
    )

    assert deleted_count == 1
    assert s3_client.deleted_keys == [orphaned_key]
