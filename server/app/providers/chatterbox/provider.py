"""Remote Chatterbox Multilingual provider (inference runs on Modal)."""

from app.providers.chatterbox.remote import ModalChatterboxProvider


class ChatterboxTTSProvider(ModalChatterboxProvider):
    def __init__(self) -> None:
        super().__init__(model="multilingual")
