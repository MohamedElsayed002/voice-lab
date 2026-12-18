from app.providers.base import AudioResult, TTSProvider


class PresetVoiceGenerationService:
    """Generate one complete request using a provider's selected preset voice."""

    async def generate(
        self,
        *,
        provider: TTSProvider,
        text: str,
        voice_id: str,
        language: str,
        metadata: dict,
    ) -> AudioResult:
        return await provider.generate(
            text=text,
            voice_reference=voice_id,
            language=language,
            metadata=metadata,
        )
