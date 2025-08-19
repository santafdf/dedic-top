import argparse
import asyncio
import os
import random
from typing import Optional, Set

import discord
from discord.ui import View, Select

from .config_loader import ConfigLoader, AppConfig
from .audio_util import play_prompt


def get_token(name: Optional[str]) -> str:
	# Try specific name env then fall back
	candidates = []
	if name:
		candidates.append(f"{name}_TOKEN")
		# common naming
		if name.upper() == name:
			candidates.append(name)
	candidates += [
		"VERIFIER_TOKEN_1",
		"VERIFIER_TOKEN_2",
		"VERIFIER_TOKEN_3",
		"BOT_TOKEN",
	]
	for key in candidates:
		val = os.getenv(key)
		if val:
			return val
	raise RuntimeError("Set one of VERIFIER_TOKEN_{1,2,3} or BOT_TOKEN (or pass --name to map NAME_TOKEN)")


class GenderSelect(View):
	def __init__(self):
		super().__init__(timeout=180)
		self.result: Optional[str] = None
		self._done = asyncio.get_event_loop().create_future()

		select = Select(placeholder="Выберите гендер", min_values=1, max_values=1, options=[
			discord.SelectOption(label="Мужской", value="male"),
			discord.SelectOption(label="Женский", value="female"),
		])

		async def on_select(interaction: discord.Interaction):
			self.result = select.values[0]
			if not self._done.done():
				self._done.set_result(self.result)
			await interaction.response.defer()

		select.callback = on_select
		self.add_item(select)

	async def wait_result(self) -> Optional[str]:
		try:
			return await asyncio.wait_for(self._done, timeout=self.timeout)
		except asyncio.TimeoutError:
			return None


class VerifierBot(discord.Client):
	def __init__(self, cfg: AppConfig):
		intents = discord.Intents.default()
		intents.guilds = True
		intents.members = True
		intents.voice_states = True
		intents.messages = True
		intents.dm_messages = True
		intents.message_content = True
		super().__init__(intents=intents)
		self.cfg = cfg
		self._processing: Set[int] = set()

	async def on_ready(self):
		pass

	async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
		if member.bot:
			return
		if after.channel and after.channel.id in self.cfg.verification_room_ids:
			# Skip if a bot is already there
			if any(m.bot for m in after.channel.members if isinstance(m, discord.Member)):
				return
			# Avoid double-processing same user
			if member.id in self._processing:
				return
			self._processing.add(member.id)
			asyncio.create_task(self.handle_session(member, after.channel))

	async def handle_session(self, member: discord.Member, channel: discord.VoiceChannel):
		vc: Optional[discord.VoiceClient] = None
		try:
			# Try to connect
			try:
				vc = await channel.connect(reconnect=True)
			except discord.ClientException:
				# Already connected somewhere? move.
				current_vc = discord.utils.get(self.voice_clients, guild=channel.guild)
				if current_vc:
					await current_vc.move_to(channel)
					vc = current_vc
				else:
					raise

			# 1) Welcome prompt in voice + ask name in DM
			await play_prompt(vc, text=self.cfg.audio.prompts.welcome if self.cfg.audio.use_tts else None,
							file_override=self.cfg.audio.audio_files.welcome or None,
							voice=self.cfg.audio.tts_voice)
			dm = await member.create_dm()
			await dm.send("Добро пожаловать на верификацию Mandes! Как к вам обращаться? Напишите имя одним сообщением.")
			name = await self.wait_for_dm_text(member, timeout=self.cfg.timeouts.dm_response)
			if not name:
				await dm.send("Время ожидания истекло. Повторите попытку позднее.")
				return

			# 2) Ask age in voice + DM
			ask_age_text = self.cfg.audio.prompts.ask_age.format(name=name)
			await play_prompt(vc, text=ask_age_text if self.cfg.audio.use_tts else None,
							file_override=self.cfg.audio.audio_files.ask_age or None,
							voice=self.cfg.audio.tts_voice)
			await dm.send(f"{name}, сколько вам полных лет?")
			age = await self.wait_for_age(member, timeout=self.cfg.timeouts.dm_response)
			if age is None:
				await dm.send("Не удалось распознать возраст. Повторите попытку позже.")
				return

			# 3) Roles per age
			await self.apply_age_roles(member, age)

			# 4) Gender selection via Select in DM
			view = GenderSelect()
			await dm.send("Выберите ваш гендер:", view=view)
			gender = await view.wait_result()
			if not gender:
				await dm.send("Таймаут выбора гендера.")
			else:
				await self.apply_gender_role(member, gender)

			# 5) Move to final voice
			await self.move_to_final(member)

		finally:
			self._processing.discard(member.id)
			if vc and vc.is_connected():
				try:
					await vc.disconnect(force=True)
				except Exception:
					pass

	async def wait_for_dm_text(self, member: discord.Member, timeout: int) -> Optional[str]:
		def check(m: discord.Message):
			return m.author.id == member.id and isinstance(m.channel, discord.DMChannel)
		try:
			msg = await self.wait_for('message', check=check, timeout=timeout)
			content = msg.content.strip()
			return content[:64] if content else None
		except asyncio.TimeoutError:
			return None

	async def wait_for_age(self, member: discord.Member, timeout: int) -> Optional[int]:
		def check(m: discord.Message):
			return m.author.id == member.id and isinstance(m.channel, discord.DMChannel)
		try:
			msg = await self.wait_for('message', check=check, timeout=timeout)
			for token in msg.content.replace(" ", "").split("/"):
				if token.isdigit():
					age_val = int(token)
					if 1 <= age_val <= 120:
						return age_val
			return None
		except asyncio.TimeoutError:
			return None

	async def apply_age_roles(self, member: discord.Member, age: int) -> None:
		guild = member.guild
		roles = self.cfg.roles
		unverified = guild.get_role(roles.unverified_role_id)
		denied = guild.get_role(roles.denied_role_id)
		try:
			if unverified:
				await member.remove_roles(unverified, reason="Verification flow")
			if age < 13 and denied:
				await member.add_roles(denied, reason="Underage")
			elif age >= 13 and denied in member.roles:
				await member.remove_roles(denied, reason="Verified age")
		except discord.Forbidden:
			pass

	async def apply_gender_role(self, member: discord.Member, gender: str) -> None:
		guild = member.guild
		roles = self.cfg.roles
		male = guild.get_role(roles.male_role_id)
		female = guild.get_role(roles.female_role_id)
		to_add = male if gender == "male" else female
		try:
			if to_add:
				await member.add_roles(to_add, reason="Gender selection")
		except discord.Forbidden:
			pass

	async def move_to_final(self, member: discord.Member) -> None:
		# choose first available or random if empty list
		guild = member.guild
		candidate_ids = list(self.cfg.final_voice_ids)
		if not candidate_ids and self.cfg.final_category_id:
			category = guild.get_channel(self.cfg.final_category_id)
			if isinstance(category, discord.CategoryChannel):
				candidate_ids = [ch.id for ch in category.voice_channels]
		channel = None
		for ch_id in candidate_ids:
			ch = guild.get_channel(ch_id)
			if isinstance(ch, discord.VoiceChannel):
				channel = ch
				break
		if not channel:
			return
		try:
			await member.move_to(channel)
		except Exception:
			pass


def main():
	parser = argparse.ArgumentParser()
	parser.add_argument("--config", required=True)
	parser.add_argument("--name", required=False)
	args = parser.parse_args()
	cfg = ConfigLoader.load_config(args.config)
	bot = VerifierBot(cfg)
	bot.run(get_token(args.name))


if __name__ == "__main__":
	main()