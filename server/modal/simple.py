"""Modal-hosted Chatterbox Turbo and Multilingual inference endpoints.

Deploy from this directory with ``modal deploy simple.py``. The two models
have independent containers so loading one does not consume the other model's
GPU memory.
"""

import modal


app = modal.App("voice-lab-chatterbox")

MODEL_CACHE_PATH = "/cache/huggingface"
model_cache = modal.Volume.from_name("voice-lab-chatterbox-cache", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .uv_pip_install(
        "chatterbox-tts==0.1.7",
        "fastapi[standard]>=0.115,<1.0",
        # NumPy 2 changes scalar promotion used by Chatterbox 0.1.7's
        # loudness normalization and can turn reference audio into float64.
        "numpy>=1.26,<2.0",
        "setuptools<81",
    )
    .env({"HF_HOME": MODEL_CACHE_PATH})
)

chatterbox_secret = modal.Secret.from_name("chatterbox-api-key")


def _make_web_app(model, model_kind: str):
    """Build the authenticated HTTP app inside the Modal container."""
    import base64
    import io
    import os
    import wave

    import numpy as np
    import torch
    from fastapi import FastAPI, Header, HTTPException
    from fastapi.responses import Response
    from pydantic import BaseModel, Field

    class GenerateRequest(BaseModel):
        text: str = Field(min_length=1, max_length=2000)
        language: str = "en"
        voice_reference_base64: str
        metadata: dict = Field(default_factory=dict)

    web_app = FastAPI(title=f"Voice Lab {model_kind} inference")

    @web_app.post("/generate", response_class=Response)
    def generate(
        request: GenerateRequest,
        x_api_key: str | None = Header(default=None),
    ):
        expected_key = os.environ.get("CHATTERBOX_API_KEY")
        if not expected_key or x_api_key != expected_key:
            raise HTTPException(status_code=401, detail="Invalid API key")

        try:
            reference_bytes = base64.b64decode(
                request.voice_reference_base64, validate=True
            )
            if not reference_bytes:
                raise ValueError("Reference audio is empty")

            with io.BytesIO(reference_bytes) as reference_file:
                # Chatterbox expects a file path for its reference prompt.
                import tempfile

                with tempfile.NamedTemporaryFile(suffix=".wav") as prompt_file:
                    prompt_file.write(reference_file.getvalue())
                    prompt_file.flush()
                    kwargs = dict(request.metadata)
                    kwargs["audio_prompt_path"] = prompt_file.name
                    if model_kind == "multilingual":
                        kwargs["language_id"] = request.language
                    else:
                        kwargs.pop("language_id", None)

                    waveform = model.generate(request.text, **kwargs)

            samples = waveform.detach().to(device="cpu", dtype=torch.float32).squeeze()
            if samples.ndim != 1:
                raise ValueError("Chatterbox returned an unsupported audio shape")
            pcm_frames = (np.clip(samples.numpy(), -1.0, 1.0) * 32767).astype("<i2").tobytes()
            output = io.BytesIO()
            with wave.open(output, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(model.sr)
                wav_file.writeframes(pcm_frames)
            return Response(
                content=output.getvalue(),
                media_type="audio/wav",
                headers={"x-audio-sample-rate": str(model.sr)},
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail="Chatterbox generation failed") from exc

    return web_app


@app.cls(
    image=image,
    gpu="A10G",
    scaledown_window=300,
    secrets=[chatterbox_secret],
    volumes={MODEL_CACHE_PATH: model_cache},
    max_containers=3,
)
@modal.concurrent(max_inputs=1)
class ChatterboxTurbo:
    @modal.enter()
    def load_model(self):
        from chatterbox.tts_turbo import ChatterboxTurboTTS

        self.model = ChatterboxTurboTTS.from_pretrained(device="cuda")
        model_cache.commit()

    @modal.asgi_app()
    def serve(self):
        return _make_web_app(self.model, "turbo")


@app.cls(
    image=image,
    gpu="A10G",
    scaledown_window=300,
    secrets=[chatterbox_secret],
    volumes={MODEL_CACHE_PATH: model_cache},
    max_containers=3,
)
@modal.concurrent(max_inputs=1)
class ChatterboxMultilingual:
    @modal.enter()
    def load_model(self):
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        self.model = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
        model_cache.commit()

    @modal.asgi_app()
    def serve(self):
        return _make_web_app(self.model, "multilingual")
