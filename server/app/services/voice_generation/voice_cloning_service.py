import logging
from tempfile import TemporaryDirectory
from pathlib import Path

from app.core.database import session_factory
from app.providers.base import AudioResult, TTSProvider
from app.services.voice_generation.audio_assembly import (
    assemble_audio_segments,
    get_duration,
)
from app.services.voice_generation.text_chunking import split_chatterbox_text
from app.services.voices_services import VoiceService

logger = logging.getLogger(__name__)

class VoiceCloningGenerationService:
    """
        Generate speech from a user's stored reference voice.
    """

    def __init__(self, voice_service: VoiceService) -> None:
        self.voice_service = voice_service

    async def generate(
        self,
        *,
        provider: TTSProvider,
        provider_name: str,
        text: str,
        voice_id: str,
        user_id: str,
        language: str,
        metadata: dict,
    ) -> AudioResult:
        async with session_factory() as voice_db: 
            _, reference_audio = await self.voice_service.get_voice_reference_audio(
                voice_db,
                voice_id,
                user_id,
            )

        with TemporaryDirectory(prefix="voice-reference-") as temp_dir:
            reference_path = Path(temp_dir) / "reference.wav"
            reference_path.write_bytes(reference_audio)
            if provider_name.startswith("chatterbox"):
                audio_duration = get_duration(reference_path)
                logger.info(
                    "Chatterbox reference voice duration: %.1f seconds",
                    audio_duration,
                )
            text_chunks = (
                split_chatterbox_text(text)
                if provider_name.startswith("chatterbox")
                else [text]
            )
            segments = [
                await provider.generate(
                    text=chunk,
                    voice_reference=str(reference_path),
                    language=language,
                    metadata=metadata,
                )
                for chunk in text_chunks
            ]
        return assemble_audio_segments(segments)
