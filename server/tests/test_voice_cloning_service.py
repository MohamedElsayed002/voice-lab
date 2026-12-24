import logging
from contextlib import asynccontextmanager
from typing import Any

import pytest

from app.providers.base import AudioResult
from app.services.voice_generation.voice_cloning_service import (
    VoiceCloningGenerationService,
)


class FakeVoiceService:
    async def get_voice_reference_audio(
        self,
        db: Any,
        voice_id: str,
        user_id: str,
    ) -> tuple[None, bytes]:
        return None, b"reference audio"


class FakeTTSProvider:
    async def generate(
        self,
        text: str,
        voice_reference: str | None = None,
        language: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AudioResult:
        return AudioResult(data=b"generated audio", sample_rate=24_000, format="mp3")


@pytest.mark.asyncio
async def test_reference_duration_is_logged_only_for_chatterbox(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)

    @asynccontextmanager
    async def fake_session_factory():
        yield object()

    duration_paths = []

    def fake_get_duration(path) -> float:
        assert path.exists()
        duration_paths.append(path)
        return 2.5

    monkeypatch.setattr(
        "app.services.voice_generation.voice_cloning_service.session_factory",
        fake_session_factory,
    )
    monkeypatch.setattr(
        "app.services.voice_generation.voice_cloning_service.get_duration",
        fake_get_duration,
    )
    service = VoiceCloningGenerationService(FakeVoiceService())
    args = {
        "provider": FakeTTSProvider(),
        "text": "Hello",
        "voice_id": "voice-1",
        "user_id": "user-1",
        "language": "en",
        "metadata": {},
    }

    await service.generate(provider_name="chatterbox", **args)
    await service.generate(provider_name="openai", **args)

    assert len(duration_paths) == 1
    assert "Chatterbox reference voice duration: 2.5 seconds" in caplog.text
