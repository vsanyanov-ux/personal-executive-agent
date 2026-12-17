import os
from pathlib import Path
from core.config import (
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    WHISPER_MODEL,
    PROXY_URL,
)
from core.logger import logger

# Lazy load faster_whisper to save memory on startup
_local_whisper_model = None

def get_local_whisper_model():
    global _local_whisper_model
    if _local_whisper_model is None:
        from faster_whisper import WhisperModel
        logger.info("Initializing local Faster-Whisper model ('base' on CPU, int8)...")
        # 'base' model is ~140MB, highly accurate for Russian voice messages and takes 2-3 sec on 4 vCPUs
        _local_whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
        logger.info("Faster-Whisper model initialized successfully!")
    return _local_whisper_model

async def transcribe_voice(file_path: Path | str, language: str = "ru") -> str:
    """
    Transcribes an audio file into text.
    1. If OPENAI_API_KEY is configured -> calls OpenAI Whisper API.
    2. Fallback -> uses local Faster-Whisper on CPU (100% offline, free, reliable in Russia).
    """
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"Audio file not found: {file_path}")

    # Mode 1: OpenAI Whisper API
    if OPENAI_API_KEY and OPENAI_API_KEY.startswith("sk-"):
        try:
            from openai import AsyncOpenAI
            import httpx
            http_client = httpx.AsyncClient(proxy=PROXY_URL, timeout=60.0) if PROXY_URL else None
            client = AsyncOpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL, http_client=http_client, timeout=60.0)
            logger.info(f"Transcribing via OpenAI Whisper API ({WHISPER_MODEL})...")
            with open(file_path, "rb") as audio_file:
                transcription = await client.audio.transcriptions.create(
                    model=WHISPER_MODEL,
                    file=audio_file,
                    language=language
                )
            logger.info("OpenAI transcription completed successfully.")
            return transcription.text.strip()
        except Exception as e:
            logger.warning(f"OpenAI Whisper API failed ({e}). Falling back to local Faster-Whisper...")

    # Mode 2: Local Faster-Whisper (Autonomous & Free)
    logger.info(f"Transcribing locally with Faster-Whisper: {file_path.name}")
    model = get_local_whisper_model()
    segments, info = model.transcribe(str(file_path), language=language, beam_size=3)
    text = " ".join(seg.text for seg in segments).strip()
    logger.info(f"Local transcription finished: {len(text)} characters.")
    return text
