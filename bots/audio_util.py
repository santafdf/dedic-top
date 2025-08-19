import asyncio
import os
import tempfile
from typing import Optional

import edge_tts
import discord


async def tts_to_file(text: str, voice: str) -> str:
	communicate = edge_tts.Communicate(text=text, voice=voice)
	fd, path = tempfile.mkstemp(prefix="tts_", suffix=".mp3")
	os.close(fd)
	with open(path, "wb") as f:
		async for chunk in communicate.stream():
			if chunk["type"] == "audio":
				f.write(chunk["data"])
	return path


async def play_audio(vc: discord.VoiceClient, file_path: str) -> None:
	if not vc or not vc.is_connected():
		return
	while vc.is_playing():
		await asyncio.sleep(0.2)
	source = discord.FFmpegPCMAudio(file_path)
	vc.play(source)
	while vc.is_playing():
		await asyncio.sleep(0.5)


async def play_prompt(vc: discord.VoiceClient, *, text: Optional[str], file_override: Optional[str], voice: str) -> None:
	if file_override and os.path.isfile(file_override):
		await play_audio(vc, file_override)
		return
	if text:
		mp3_path = await tts_to_file(text, voice)
		try:
			await play_audio(vc, mp3_path)
		finally:
			try:
				os.remove(mp3_path)
			except OSError:
				pass