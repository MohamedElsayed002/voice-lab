import asyncio

from elevenlabs import AsyncElevenLabs

from app.core.exceptions import TTSProviderError
from app.providers.base import (
    TTS_PROVIDER_TIMEOUT_SECONDS,
    AudioResult,
    TTSCapabilities,
    TTSProvider,
)


class ElevenLabsTTSProvider(TTSProvider):
    """ElevenLabs text-to-speech adapter."""

    def __init__(
        self,
        *,
        client: AsyncElevenLabs,
        model: str = "eleven_multilingual_v2",
        output_format: str = "mp3_44100_128",
    ) -> None:
        self.client = client
        self.model = model
        self.output_format = output_format

    def capabilities(self) -> TTSCapabilities:
        return TTSCapabilities(
            supports_voice_cloning=False,
            supports_predefined_voices=True,
            supported_languages=("en", "de", "ar"),
            predefined_voices=(),
        )

    async def generate(
        self,
        text: str,
        voice_reference: str | None = None,
        language: str | None = None,
        metadata: dict | None = None,
    ) -> AudioResult:
        if not voice_reference:
            raise TTSProviderError("An ElevenLabs voice ID is required.")
        try:
            async with asyncio.timeout(TTS_PROVIDER_TIMEOUT_SECONDS):
                chunks = self.client.text_to_speech.convert(
                    voice_id=voice_reference,
                    text=text,
                    model_id=self.model,
                    output_format=self.output_format,
                    language_code=language if language and language != "en" else None,
                )
                audio_chunks: list[bytes] = []
                async for chunk in chunks:
                    audio_chunks.append(chunk)
                audio = b"".join(audio_chunks)
        except TimeoutError as exc:
            raise TTSProviderError(
                "ElevenLabs speech generation timed out after "
                f"{TTS_PROVIDER_TIMEOUT_SECONDS:g} seconds."
            ) from exc
        except Exception as exc:
            error_body = getattr(exc, "body", None)
            details = error_body.get("detail") if isinstance(error_body, dict) else None
            error_code = details.get("code") if isinstance(details, dict) else None
            if error_code == "paid_plan_required":
                raise TTSProviderError(
                    "This ElevenLabs voice requires a paid plan for API use. "
                    "Choose a voice available to your plan or upgrade your ElevenLabs account."
                ) from exc
            raise TTSProviderError("ElevenLabs speech generation failed.") from exc

        if not audio:
            raise TTSProviderError("ElevenLabs returned an empty audio response.")
        return AudioResult(data=audio, sample_rate=44_100, format="mp3")

    async def aclose(self) -> None:
        await self.client.close()
