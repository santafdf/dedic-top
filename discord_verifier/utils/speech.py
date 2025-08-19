import asyncio
import io
import logging
from typing import Optional

import speech_recognition as sr


logger = logging.getLogger(__name__)


async def recognize_speech_ru(wav_bytes: bytes) -> Optional[str]:
    if not wav_bytes:
        return None

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _recognize_blocking, wav_bytes)


def _recognize_blocking(wav_bytes: bytes) -> Optional[str]:
    recognizer = sr.Recognizer()
    with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
        audio_data = recognizer.record(source)
    try:
        text = recognizer.recognize_google(audio_data, language="ru-RU")
        return text
    except sr.UnknownValueError:
        return None
    except Exception:
        logger.exception("Speech recognition failed")
        return None

