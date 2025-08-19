import asyncio
import logging
import os
import shutil
from typing import Optional

from gtts import gTTS


logger = logging.getLogger(__name__)


def ensure_ffmpeg() -> None:
    path = shutil.which("ffmpeg")
    if not path:
        logger.warning("ffmpeg not found in PATH. Please install ffmpeg for audio playback.")


class TextToSpeech:
    def __init__(self, language: str = "ru") -> None:
        self.language = language

    async def synthesize_tts_bytes(self, text: str) -> bytes:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._synthesize_blocking, text)

    def _synthesize_blocking(self, text: str) -> bytes:
        tts = gTTS(text=text, lang=self.language)
        tmp_path = os.path.join("/tmp", f"gtts_{abs(hash(text))}.mp3")
        tts.save(tmp_path)
        with open(tmp_path, "rb") as f:
            return f.read()

