"""HTTP adapters for the Chatterbox models hosted on Modal."""

import base64
import asyncio
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import TTSProviderError, UnsupportedLanguageError
from app.providers.base import AudioResult, TTSCapabilities, TTSProvider


MULTILINGUAL_LANGUAGES = (
    "ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "hi", "it",
    "ja", "ko", "ms", "nl", "no", "pl", "pt", "ru", "sv", "sw", "tr", "zh",
)


class ModalChatterboxProvider(TTSProvider):
    def __init__(self, *, model: str) -> None:
        self.model = model
        if model == "turbo":
            self.url = settings.modal_chatterbox_turbo_url
            self.languages = ("en",)
        else:
            self.url = settings.modal_chatterbox_multilingual_url
            self.languages = MULTILINGUAL_LANGUAGES

        if not self.url or not settings.modal_chatterbox_api_key:
            raise TTSProviderError(
                "Modal Chatterbox is not configured. Set its endpoint URL and API key."
            )

        self.client = httpx.AsyncClient(timeout=httpx.Timeout(145.0))

    def capabilities(self) -> TTSCapabilities:
        return TTSCapabilities(
            supports_voice_cloning=True,
            supports_predefined_voices=False,
            supported_languages=self.languages,
            predefined_voices=(),
        )

    async def generate(
        self,
        text: str,
        voice_reference: str | None = None,
        language: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AudioResult:
        language = (language or "en").lower()
        if language not in self.languages:
            raise UnsupportedLanguageError(
                f"Chatterbox {self.model} does not support language {language}."
            )
        if not voice_reference:
            raise TTSProviderError("Chatterbox requires reference audio for voice cloning.")

        try:
            reference_bytes = await asyncio.to_thread(Path(voice_reference).read_bytes)
            response = await self.client.post(
                self.url,
                headers={"x-api-key": settings.modal_chatterbox_api_key},
                json={
                    "text": text,
                    "language": language,
                    "voice_reference_base64": base64.b64encode(reference_bytes).decode("ascii"),
                    "metadata": metadata or {},
                },
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            # Avoid reflecting service internals to the client; keep details in
            # the server log via the chained exception.
            raise TTSProviderError(
                f"Modal Chatterbox request failed with HTTP {exc.response.status_code}."
            ) from exc
        except (httpx.HTTPError, OSError) as exc:
            raise TTSProviderError("Could not reach the Modal Chatterbox service.") from exc

        if not response.content:
            raise TTSProviderError("Modal Chatterbox returned empty audio.")
        try:
            sample_rate = int(response.headers.get("x-audio-sample-rate", "24000"))
        except ValueError as exc:
            raise TTSProviderError("Modal Chatterbox returned an invalid sample rate.") from exc
        return AudioResult(data=response.content, sample_rate=sample_rate, format="wav")

    async def aclose(self) -> None:
        await self.client.aclose()
