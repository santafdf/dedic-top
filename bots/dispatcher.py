import argparse
import asyncio
import os
from typing import Optional

import discord

from .config_loader import ConfigLoader, AppConfig


def get_token() -> str:
	# Dispatcher token from env
	token = os.getenv("DISPATCHER_TOKEN") or os.getenv("BOT_TOKEN")
	if not token:
		raise RuntimeError("DISPATCHER_TOKEN (or BOT_TOKEN) is not set")
	return token


class DispatcherBot(discord.Client):
	def __init__(self, cfg: AppConfig):
		intents = discord.Intents.default()
		intents.guilds = True
		intents.members = True
		intents.voice_states = True
		super().__init__(intents=intents)
		self.cfg = cfg
		self._connect_lock = asyncio.Lock()

	async def on_ready(self):
		await self.ensure_connected_to_waiting()

	async def ensure_connected_to_waiting(self):
		async with self._connect_lock:
			guild = self.get_guild(self.cfg.guild_id)
			if not guild:
				return
			waiting_channel = guild.get_channel(self.cfg.waiting_voice_id)
			if not isinstance(waiting_channel, discord.VoiceChannel):
				return
			vc: Optional[discord.VoiceClient] = discord.utils.get(self.voice_clients, guild=guild)
			if vc and vc.is_connected():
				if vc.channel and vc.channel.id != waiting_channel.id:
					await vc.move_to(waiting_channel)
				return
			try:
				await waiting_channel.connect(reconnect=True)
			except discord.ClientException:
				pass

	async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
		if member.bot:
			return
		# Reconnect if kicked
		await self.ensure_connected_to_waiting()
		if after.channel and after.channel.id == self.cfg.waiting_voice_id:
			await self.move_to_first_free_room(member)

	async def move_to_first_free_room(self, member: discord.Member):
		guild = member.guild
		for ch_id in self.cfg.verification_room_ids:
			channel = guild.get_channel(ch_id)
			if not isinstance(channel, discord.VoiceChannel):
				continue
			if len(channel.members) == 0:
				try:
					await member.move_to(channel)
					return
				except discord.Forbidden:
					continue
				except discord.HTTPException:
					continue
		# Fallback: move to the first even if occupied
		first = guild.get_channel(self.cfg.verification_room_ids[0])
		if isinstance(first, discord.VoiceChannel):
			try:
				await member.move_to(first)
			except Exception:
				pass


def main():
	parser = argparse.ArgumentParser()
	parser.add_argument("--config", required=True)
	args = parser.parse_args()
	cfg = ConfigLoader.load_config(args.config)
	bot = DispatcherBot(cfg)
	bot.run(get_token())


if __name__ == "__main__":
	main()