import io
import wave

from app.core.exceptions import ProviderError
from app.providers.base import AudioResult


def assemble_audio_segments(segments: list[AudioResult]) -> AudioResult:
    if not segments:
        raise ProviderError("The speech provider returned no audio segments.")

    audio_format = segments[0].format.lower()
    if any(segment.format.lower() != audio_format for segment in segments):
        raise ProviderError("Audio segments have incompatible formats.")

    if audio_format == "wav":
        data = _combine_wav_segments([segment.data for segment in segments])
    elif audio_format == "mp3" and len(segments) == 1:
        data = segments[0].data
    else:
        raise ProviderError(
            f"Cannot safely combine {len(segments)} segments in {audio_format} format."
        )

    return AudioResult(
        data=data,
        sample_rate=segments[0].sample_rate,
        format=audio_format,
    )


def audio_content_type(audio_format: str) -> str:
    content_types = {"wav": "audio/wav", "mp3": "audio/mpeg"}
    try:
        return content_types[audio_format.lower()]
    except KeyError as exc:
        raise ProviderError(f"Unsupported generated audio format: {audio_format}.") from exc


def _combine_wav_segments(segments: list[bytes]) -> bytes:
    if len(segments) == 1:
        return segments[0]

    frames: list[bytes] = []
    expected = None
    for segment in segments:
        with wave.open(io.BytesIO(segment), "rb") as wav_file:
            params = wav_file.getparams()
            if expected is None:
                expected = params
            elif (params.nchannels, params.sampwidth, params.framerate, params.comptype) != (
                expected.nchannels, expected.sampwidth, expected.framerate, expected.comptype
            ):
                raise ProviderError("Audio chunks have incompatible WAV formats.")
            frames.append(wav_file.readframes(wav_file.getnframes()))

    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setparams(expected)
        for segment_frames in frames:
            wav_file.writeframes(segment_frames)
    return output.getvalue()



def get_duration(path):

    p = str(path)
    import contextlib
    import wave 

    try:
        with contextlib.closing(wave.open(p,"rb")) as w:
            if w.getframerate():
                return round(w.getnframes() / w.getframerate(),1)
    except Exception:
        pass

    try:
        from scipy.io.wavfile import read as _wr

        sr, data = _wr(p)

        if sr:
            return round(len(data) / sr , 1)
    except Exception:
        pass

    try:
        import torchaudio

        wav_t, sr = torchaudio.load(p)
        if sr:
            return round(wav_t.shape[-1] / sr,1)
    except Exception:
        pass
    return 0.0