import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.exceptions import TTSProviderError
from app.providers.elevenlabs import provider as elevenlabs_provider
from app.providers.elevenlabs.provider import ElevenLabsTTSProvider


class HangingAudioStream:
    def __aiter__(self) -> "HangingAudioStream":
        return self

    async def __anext__(self) -> bytes:
        await asyncio.Event().wait()
        raise StopAsyncIteration


@pytest.mark.asyncio
async def test_elevenlabs_provider_times_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(elevenlabs_provider, "TTS_PROVIDER_TIMEOUT_SECONDS", 0.01)
    client: Any = SimpleNamespace(
        text_to_speech=SimpleNamespace(
            convert=lambda **kwargs: HangingAudioStream()
        )
    )
    provider = ElevenLabsTTSProvider(client=client)

    with pytest.raises(TTSProviderError, match="timed out"):
        await provider.generate("Hello there.", voice_reference="voice-1")
