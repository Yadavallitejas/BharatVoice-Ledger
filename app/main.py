"""FastAPI application entry point for BharatVoice Ledger."""

import os
import logging
import math
import sys
import wave
import ipaddress
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def _multilingual_model_name(name: str) -> str:
    """Map English-only Whisper variants to their multilingual counterparts."""
    model_name = name.strip() or "small"
    if model_name.lower().endswith(".en"):
        # Whisper's .en variants are English-only. Keep user configuration
        # usable, but select its multilingual counterpart instead.
        model_name = model_name[:-3]
    return model_name


MODEL_NAME = _multilingual_model_name(os.getenv("WHISPER_MODEL", "small"))
INDICCONFORMER_MODEL_NAME = "ai4bharat/indicconformer_stt_te_hybrid_ctc_rnnt_large"
DEFAULT_INDICCONFORMER_CHECKPOINT = (
    BASE_DIR.parent / "models" / "indicconformer_stt_te_hybrid_rnnt_large.nemo"
)
INDICCONFORMER_CHECKPOINT = Path(
    os.getenv("INDICCONFORMER_CHECKPOINT", str(DEFAULT_INDICCONFORMER_CHECKPOINT))
)
# Earlier setup instructions mistakenly included `_ctc_` in the downloaded
# checkpoint filename. Recognize that setting and use the real model-card name.
if not INDICCONFORMER_CHECKPOINT.is_file() and INDICCONFORMER_CHECKPOINT.name == "indicconformer_stt_te_hybrid_ctc_rnnt_large.nemo":
    legacy_dir = INDICCONFORMER_CHECKPOINT.parent
    actual_name = "indicconformer_stt_te_hybrid_rnnt_large.nemo"
    if (legacy_dir / actual_name).is_file():
        INDICCONFORMER_CHECKPOINT = legacy_dir / actual_name
ASR_COMPARE_ENABLED = os.getenv("ASR_COMPARE_ENABLED", "false").lower() in {"1", "true", "yes", "on"}
MAX_AUDIO_BYTES = 25 * 1024 * 1024
SUPPORTED_AUDIO_SUFFIXES = {
    "audio/webm": ".webm", "video/webm": ".webm", "audio/ogg": ".ogg",
    "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mpeg": ".mp3",
    "audio/mp4": ".mp4", "audio/aac": ".aac", "audio/flac": ".flac",
}

app = FastAPI(
    title="BharatVoice Ledger",
    description="Local voice-first shopkeeper ledger MVP.",
    version="0.2.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
logger = logging.getLogger("uvicorn.error")


def _comparison_is_allowed(request: Request) -> bool:
    """Allow developer comparison on loopback, or explicitly enable it remotely."""
    if ASR_COMPARE_ENABLED:
        return True
    client_host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(client_host).is_loopback
    except ValueError:
        return False


@lru_cache(maxsize=1)
def _get_model():
    """Load the multilingual CPU model on the first transcription request."""
    from faster_whisper import WhisperModel

    return WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "app": "BharatVoice Ledger"}


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    """Serve the BharatVoice Ledger home screen."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/dev/asr-compare", include_in_schema=False)
def asr_compare_page(request: Request) -> FileResponse:
    """Serve the developer-only side-by-side ASR comparison screen."""
    if not _comparison_is_allowed(request):
        raise HTTPException(status_code=404, detail="ASR comparison is available on localhost or when ASR_COMPARE_ENABLED=true.")
    return FileResponse(STATIC_DIR / "asr-compare.html")


async def _read_audio_upload(request: Request) -> tuple[bytes, str, str]:
    media_type = request.headers.get("content-type", "").lower().split(";", 1)[0].strip()
    suffix = SUPPORTED_AUDIO_SUFFIXES.get(media_type)
    if not suffix:
        raise HTTPException(
            status_code=415,
            detail={"code": "unsupported_format", "message": "Unsupported recording format. Use WebM, Ogg, WAV, MP3, MP4, AAC, or FLAC audio."},
        )

    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > MAX_AUDIO_BYTES:
            raise HTTPException(
                status_code=413,
                detail={"code": "audio_too_large", "message": "Recording is too large. Keep audio under 25 MB."},
            )
    content = bytes(chunks)
    if not content:
        raise HTTPException(
            status_code=422,
            detail={"code": "no_audio", "message": "No audio was received. Record a short clip or choose an audio file."},
        )
    return content, media_type, suffix


@app.post("/api/transcribe")
async def transcribe_audio(request: Request) -> dict[str, str]:
    """Transcribe an uploaded audio recording with the local Whisper model."""
    requested_language = request.query_params.get("language", "auto").lower()
    if requested_language not in {"auto", "te"}:
        raise HTTPException(
            status_code=422,
            detail={"code": "unsupported_language", "message": "Choose automatic detection or Telugu."},
        )
    content, media_type, suffix = await _read_audio_upload(request)
    # faster-whisper accepts file paths. Use a temporary file with an extension
    # matching the browser's container so ffmpeg can identify it reliably.
    import tempfile

    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp_audio:
            temp_audio.write(content)
            temp_path = temp_audio.name

        try:
            model = _get_model()
        except ModuleNotFoundError as exc:
            if exc.name == "faster_whisper":
                raise HTTPException(
                    status_code=503,
                    detail={"code": "dependency_missing", "message": "Local speech recognition is not installed. From the project folder, run: .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt, then restart the app."},
                ) from exc
            raise HTTPException(
                status_code=503,
                detail={"code": "model_download_failed", "message": "A speech recognition dependency is missing. Reinstall requirements with .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt, then restart the app."},
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail={"code": "model_download_failed", "message": "The speech model could not be downloaded or loaded. Check your internet connection, then try again."},
            ) from exc

        try:
            transcription_options = {"task": "transcribe", "beam_size": 1}
            if requested_language == "te":
                transcription_options["language"] = "te"
            segments, info = model.transcribe(temp_path, **transcription_options)
            transcript = " ".join(segment.text.strip() for segment in segments).strip()
        except Exception as exc:
            logger.exception("Local audio transcription failed (content_type=%s, bytes=%d)", media_type, len(content))
            raise HTTPException(
                status_code=422,
                detail={"code": "transcription_failed", "message": "The server could not decode this recording. Check the server console for the underlying error, then try a 3–5 second recording or enter the transcript manually."},
            ) from exc

        return {"transcript": transcript, "language": info.language}
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


@lru_cache(maxsize=1)
def _get_indicconformer_model():
    """Restore the gated AI4Bharat checkpoint from a developer-provided local file."""
    if not INDICCONFORMER_CHECKPOINT.is_file():
        raise FileNotFoundError(
            f"IndicConformer checkpoint not found at {INDICCONFORMER_CHECKPOINT}. "
            "Download the .nemo file after accepting access on the official Hugging Face model page, "
            "then set INDICCONFORMER_CHECKPOINT to its path."
        )

    import torch
    import nemo.collections.asr as nemo_asr

    model = nemo_asr.models.ASRModel.restore_from(
        restore_path=str(INDICCONFORMER_CHECKPOINT),
        map_location=torch.device("cpu"),
    )
    model.cur_decoder = "ctc"
    model.freeze()
    model.eval()
    model.to(torch.device("cpu"))
    return model


def _convert_to_indicconformer_wav(input_path: str, output_path: str) -> dict[str, int | float]:
    """Decode browser audio and write full-length 16 kHz mono PCM WAV for NeMo."""
    import av
    import numpy as np

    with av.open(input_path, mode="r") as source:
        if not source.streams.audio:
            raise ValueError("The uploaded file contains no audio stream.")
        stream = source.streams.audio[0]
        input_rate = int(stream.codec_context.sample_rate or stream.rate or 0)
        input_channels = int(stream.codec_context.channels or 1)
        if input_rate <= 0:
            raise ValueError("Could not determine the uploaded audio sample rate.")

        output_resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        total_samples = 0
        with wave.open(output_path, "wb") as output_wav:
            output_wav.setnchannels(1)
            output_wav.setsampwidth(2)
            output_wav.setframerate(16000)

            def write_frames(frames) -> None:
                nonlocal total_samples
                for converted in frames:
                    pcm = converted.to_ndarray().tobytes()
                    output_wav.writeframesraw(pcm)
                    total_samples += len(pcm) // 2

            for audio_frame in source.decode(stream):
                write_frames(output_resampler.resample(audio_frame))
            write_frames(output_resampler.resample(None))

    with wave.open(output_path, "rb") as converted_wav:
        pcm_samples = np.frombuffer(converted_wav.readframes(converted_wav.getnframes()), dtype="<i2")
        if pcm_samples.size == 0:
            raise ValueError("The uploaded file decoded to no audio samples.")
        if sys.byteorder == "big":
            pcm_samples = pcm_samples.byteswap()
        peak = int(np.max(np.abs(pcm_samples.astype(np.int32))))
        rms = float(np.sqrt(np.mean(np.square(pcm_samples.astype(np.float64)))))

    return {
        "input_sample_rate_hz": input_rate,
        "input_channels": input_channels,
        "output_sample_rate_hz": 16000,
        "output_channels": 1,
        "duration_seconds": round(total_samples / 16000, 3),
        "peak_percent": round(100 * peak / 32768, 1),
        "rms_percent": round(100 * rms / 32768, 1),
    }


def _result_error(model_name: str, exc: Exception) -> dict[str, str | None]:
    logger.exception("ASR comparison model failed to load or transcribe: %s", model_name)
    return {
        "model": model_name,
        "language": "—",
        "transcript": "",
        "error": f"{type(exc).__name__}: {exc}",
    }


@app.post("/api/asr/compare")
async def compare_asr_models(request: Request) -> dict[str, object]:
    """Run both local recognizers against the same uploaded audio bytes."""
    if not _comparison_is_allowed(request):
        raise HTTPException(status_code=404, detail="ASR comparison is available on localhost or when ASR_COMPARE_ENABLED=true.")

    requested_language = request.query_params.get("language", "auto").lower()
    if requested_language not in {"auto", "te", "en"}:
        raise HTTPException(
            status_code=422,
            detail={"code": "unsupported_language", "message": "Choose automatic detection, Telugu, or English."},
        )
    content, media_type, suffix = await _read_audio_upload(request)
    import tempfile

    input_path: str | None = None
    wav_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as source_audio:
            source_audio.write(content)
            input_path = source_audio.name
        wav_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        wav_path = wav_file.name
        wav_file.close()

        pipeline_info: dict[str, int | float] | None = None
        try:
            pipeline_info = _convert_to_indicconformer_wav(input_path, wav_path)
        except Exception as exc:
            indic_result = _result_error(INDICCONFORMER_MODEL_NAME, exc)
        else:
            try:
                indic_model = _get_indicconformer_model()
                indic_model.cur_decoder = "ctc"
                indic_output = indic_model.transcribe(
                    [wav_path], batch_size=1, logprobs=False, language_id="te"
                )
                indic_text = indic_output[0] if indic_output else ""
                if isinstance(indic_text, (tuple, list)):
                    indic_text = indic_text[0] if indic_text else ""
                if hasattr(indic_text, "text"):
                    indic_text = indic_text.text
                indic_result = {
                    "model": INDICCONFORMER_MODEL_NAME,
                    "language": "te (Telugu target; model does not detect language)",
                    "transcript": str(indic_text).strip(),
                    "error": "",
                }
            except Exception as exc:
                indic_result = _result_error(INDICCONFORMER_MODEL_NAME, exc)

        try:
            whisper_model = _get_model()
            whisper_options = {"task": "transcribe", "beam_size": 1}
            if requested_language in {"te", "en"}:
                whisper_options["language"] = requested_language
            whisper_segments, whisper_info = whisper_model.transcribe(input_path, **whisper_options)
            whisper_text = " ".join(segment.text.strip() for segment in whisper_segments).strip()
            whisper_result = {
                "model": MODEL_NAME,
                "language": whisper_info.language,
                "transcript": whisper_text,
                "error": "",
            }
        except Exception as exc:
            whisper_result = _result_error(MODEL_NAME, exc)

        return {
            "audio": {
                "mime_type": media_type,
                "bytes": len(content),
                "indicconformer_conversion": pipeline_info,
            },
            "whisper": whisper_result,
            "indicconformer": indic_result,
        }
    finally:
        for temp_path in (input_path, wav_path):
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)
