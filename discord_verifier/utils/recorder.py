import asyncio
import io
import logging
from typing import Optional

import discord
from discord.ext import commands


logger = logging.getLogger(__name__)


# Records up to max_seconds of the member's speech and returns WAV bytes using py-cord sinks API.


async def record_member_speech_once(bot: commands.Bot, member: discord.Member, max_seconds: int = 5) -> bytes:
    guild = member.guild
    voice_client: Optional[discord.VoiceClient] = guild.voice_client  # type: ignore
    if voice_client is None:
        logger.warning("No voice client to record from")
        return b""

    # Require start_recording/stop_recording API
    if not hasattr(voice_client, "start_recording"):
        logger.warning("Voice recording API not available in this py-cord build; returning empty audio")
        await asyncio.sleep(max_seconds)
        return b""

    # Create a WaveSink that collects per-user WAV
    sink = discord.sinks.WaveSink()

    finished_event = asyncio.Event()

    def finished_callback(s: discord.sinks.Sink, *args):  # type: ignore
        try:
            bot.loop.call_soon_threadsafe(finished_event.set)
        except Exception:
            pass

    try:
        voice_client.start_recording(sink, finished_callback)  # type: ignore[attr-defined]
    except Exception:
        logger.exception("start_recording() failed; returning empty audio")
        await asyncio.sleep(max_seconds)
        return b""

    # Wait up to max_seconds, then stop
    try:
        try:
            await asyncio.wait_for(finished_event.wait(), timeout=max_seconds)
        except asyncio.TimeoutError:
            pass
    finally:
        try:
            voice_client.stop_recording()  # type: ignore[attr-defined]
        except Exception:
            pass

    # Extract our member audio
    try:
        for user, data in getattr(sink, "audio_data", {}).items():
            if getattr(user, "id", None) == member.id:
                # data.file is BytesIO
                return data.file.getvalue()
    except Exception:
        logger.exception("Failed to extract recorded audio")

    return b""

