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
