import asyncio
import io
import logging
import os
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, List

import discord
from discord.ext import commands

from utils.audio import TextToSpeech, ensure_ffmpeg
from utils.recorder import record_member_speech_once
from utils.speech import recognize_speech_ru
from utils.ui import GenderView


logger = logging.getLogger(__name__)


@dataclass
class VerificationTask:
    member_id: int
    channel_id: int


class VerifierBot:
    def __init__(
        self,
        token: str,
        guild_id: int,
        slot_channel_ids: List[int],
        post_verify_category_id: int,
        roles: Dict[str, int],
        audio_cfg: Dict,
    ) -> None:
        self.token = token
        self.guild_id = guild_id
        self.slot_channel_ids = slot_channel_ids
        self.post_verify_category_id = post_verify_category_id
        self.roles = roles
        self.audio_cfg = audio_cfg or {}

        intents = discord.Intents.default()
        intents.guilds = True
        intents.members = True
        intents.voice_states = True
        intents.messages = True
        intents.dm_messages = True

        self.bot = commands.Bot(command_prefix="?", intents=intents)

        self.tasks_queue: asyncio.Queue[VerificationTask] = asyncio.Queue()
        self._available: asyncio.Event = asyncio.Event()
        self._available.set()

        self.tts = TextToSpeech(language=self.audio_cfg.get("language", "ru"))

        @self.bot.event
        async def on_ready():
            logger.info(f"Verifier logged in as {self.bot.user}")
            ensure_ffmpeg()
            self.bot.loop.create_task(self.worker_loop())

    @property
    def is_available(self) -> bool:
        return self._available.is_set() and self.tasks_queue.empty()

    async def start_bot(self) -> None:
        await self.bot.start(self.token)

    async def enqueue_verification(self, member_id: int, channel_id: int) -> None:
        await self.tasks_queue.put(VerificationTask(member_id=member_id, channel_id=channel_id))

    async def worker_loop(self) -> None:
        while True:
            task: VerificationTask = await self.tasks_queue.get()
            try:
                self._available.clear()
                await self.process_task(task)
            except Exception:
                logger.exception("Verification task failed")
            finally:
                self._available.set()

    async def process_task(self, task: VerificationTask) -> None:
        guild = self.bot.get_guild(self.guild_id) or await self.bot.fetch_guild(self.guild_id)
        member = guild.get_member(task.member_id) or await guild.fetch_member(task.member_id)

        # connect to user's channel
        channel = guild.get_channel(task.channel_id) or await self.bot.fetch_channel(task.channel_id)
        if not isinstance(channel, discord.VoiceChannel):
            logger.error("Target channel is not a voice channel")
            return

        # If there is a previous connection, disconnect/move
        if guild.voice_client and guild.voice_client.is_connected():
            await guild.voice_client.move_to(channel)
        else:
            await channel.connect(reconnect=True)

        voice_client: discord.VoiceClient = guild.voice_client  # type: ignore

        # STEP 1: greet and ask name
        await self.play_prompt(voice_client, "step1_welcome.mp3", fallback_text="Добро пожаловать на верификацию на сервере Mandes! Как я могу к вам обращаться?")

        name_audio = await record_member_speech_once(self.bot, member, max_seconds=int(self.audio_cfg.get("record_seconds_name", 5)))
        user_name_text = await recognize_speech_ru(name_audio)
        cleaned_name = user_name_text or ""

        # STEP 2: ask age (optionally prepend name)
        ask_age_text = f"{cleaned_name} хорошо, сколько вам лет?" if cleaned_name else "Хорошо, сколько вам лет?"
        await self.play_prompt(voice_client, "step2_ask_age.mp3", fallback_text=ask_age_text)

        age_audio = await record_member_speech_once(self.bot, member, max_seconds=int(self.audio_cfg.get("record_seconds_age", 4)))
        age_text = await recognize_speech_ru(age_audio)

        member_roles_to_add: List[int] = []
        member_roles_to_remove: List[int] = []

        # Determine age and roles
        age_value: Optional[int] = None
        if age_text:
            digits = "".join([c for c in age_text if c.isdigit()])
            if digits:
                try:
                    age_value = int(digits)
                except ValueError:
                    age_value = None

        pre_role_id = self.roles.get("pre_verification")
        if pre_role_id:
            member_roles_to_remove.append(pre_role_id)

        if age_value is not None and age_value < 13:
            underage_role_id = self.roles.get("underage")
            if underage_role_id:
                member_roles_to_add.append(underage_role_id)

        # Apply role changes
        if member_roles_to_add or member_roles_to_remove:
            roles_add = [discord.Object(id=r) for r in member_roles_to_add]
            roles_remove = [discord.Object(id=r) for r in member_roles_to_remove]
            try:
                if roles_remove:
                    await member.remove_roles(*roles_remove, reason="Verification update: remove pre-verification role")
                if roles_add:
                    await member.add_roles(*roles_add, reason="Verification update: underage")
            except discord.Forbidden:
                logger.warning("Insufficient permissions to edit roles for %s", member)

        # STEP 3: ask gender via DM select
        await self.play_prompt(voice_client, "step3_gender_dm.mp3", fallback_text="Какой у вас гендер? Выберите в личных сообщениях со мной.")
        try:
            dm = await member.create_dm()
            view = GenderView(male_role_id=self.roles.get("male", 0), female_role_id=self.roles.get("female", 0))
            await dm.send(
                content="Выберите ваш гендер:",
                view=view,
            )
            await view.wait()
            if view.selected_role_id:
                try:
                    await member.add_roles(discord.Object(id=view.selected_role_id), reason="Gender selection")
                except discord.Forbidden:
                    logger.warning("Cannot add gender role to %s", member)
        except discord.Forbidden:
            logger.warning("Cannot DM member %s", member)

        # STEP 4: move to any voice in category after verification
        await self.move_member_to_post_category(member)

        # disconnect self if channel empty
        try:
            if voice_client and voice_client.is_connected():
                await voice_client.disconnect(force=False)
        except Exception:
            pass

    async def play_prompt(self, voice_client: discord.VoiceClient, filename: str, fallback_text: str) -> None:
        prompts_dir = self.audio_cfg.get("prompts_dir", "assets/prompts")
        file_path = os.path.join(prompts_dir, filename)
        if os.path.isfile(file_path):
            source = discord.FFmpegPCMAudio(executable="ffmpeg", source=file_path)
        else:
            # generate on-the-fly via gTTS
            audio_bytes = await self.tts.synthesize_tts_bytes(fallback_text)
            tmp_path = os.path.join("/tmp", f"tts_{abs(hash(fallback_text))}.mp3")
            with open(tmp_path, "wb") as f:
                f.write(audio_bytes)
            source = discord.FFmpegPCMAudio(executable="ffmpeg", source=tmp_path)

        voice_client.play(source)
        while voice_client.is_playing():
            await asyncio.sleep(0.1)

    async def move_member_to_post_category(self, member: discord.Member) -> None:
        if not self.post_verify_category_id:
            return
        category = member.guild.get_channel(self.post_verify_category_id) or await self.bot.fetch_channel(self.post_verify_category_id)
        if not isinstance(category, discord.CategoryChannel):
            return
        # find any connectable voice channel under the category with lowest members
        candidate: Optional[discord.VoiceChannel] = None
        for ch in category.channels:
            if isinstance(ch, discord.VoiceChannel):
                if candidate is None or len(ch.members) < len(candidate.members):
                    candidate = ch
        if candidate:
            try:
                await member.move_to(candidate)
            except discord.Forbidden:
                logger.warning("Cannot move member %s to post category channel", member)

