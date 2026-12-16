"""Remote Chatterbox Turbo provider (inference runs on Modal)."""

from app.providers.chatterbox.remote import ModalChatterboxProvider


class ChatterboxTurboTTSProvider(ModalChatterboxProvider):
    def __init__(self) -> None:
        super().__init__(model="turbo")
