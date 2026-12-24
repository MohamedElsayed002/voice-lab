from types import SimpleNamespace

import torch

from app.providers.chatterbox import turbo_provider


def test_provider_uses_float32_mel_filters(
    monkeypatch,
) -> None:
    tokenizer = SimpleNamespace(
        _mel_filters=torch.ones((2, 2), dtype=torch.float64),
    )
    model = SimpleNamespace(s3gen=SimpleNamespace(tokenizer=tokenizer))

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch, "set_num_threads", lambda _: None)
    monkeypatch.setattr(
        turbo_provider.ChatterboxTurboTTS,
        "from_pretrained",
        staticmethod(lambda *, device: model),
    )

    turbo_provider.ChatterboxTurboTTSProvider()

    assert tokenizer._mel_filters.dtype == torch.float32


def test_provider_restores_float32_mel_filters_before_generation(
    monkeypatch,
) -> None:
    tokenizer = SimpleNamespace(
        _mel_filters=torch.ones((2, 2), dtype=torch.float32),
    )

    class FakeModel:
        sr = 24_000
        s3gen = SimpleNamespace(tokenizer=tokenizer)

        def generate(self, text: str, **kwargs: object) -> torch.Tensor:
            assert tokenizer._mel_filters.dtype == torch.float32
            return torch.tensor([[0.0, 0.5]], dtype=torch.float32)

    model = FakeModel()
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch, "set_num_threads", lambda _: None)
    monkeypatch.setattr(
        turbo_provider.ChatterboxTurboTTS,
        "from_pretrained",
        staticmethod(lambda *, device: model),
    )

    provider = turbo_provider.ChatterboxTurboTTSProvider()
    tokenizer._mel_filters = tokenizer._mel_filters.to(dtype=torch.float64)

    provider._generate_sync("Hello", None, "en")

    assert tokenizer._mel_filters.dtype == torch.float32
