import asyncio
import logging
from typing import List, Optional

import discord
from discord.ext import commands


logger = logging.getLogger(__name__)


class CoordinatorBot:
    def __init__(
        self,
        token: str,
        guild_id: int,
        sentinel_channel_id: int,
        slot_channel_ids: List[int],
        verifier_bots: List["VerifierBot"],
    ) -> None:
        self.token = token
        self.guild_id = guild_id
        self.sentinel_channel_id = sentinel_channel_id
        self.slot_channel_ids = slot_channel_ids
        self.verifier_bots = verifier_bots

        intents = discord.Intents.default()
        intents.guilds = True
        intents.members = True
        intents.voice_states = True

        self.bot = commands.Bot(command_prefix="!", intents=intents)

        @self.bot.event
        async def on_ready():
            logger.info(f"Coordinator logged in as {self.bot.user}")
            await self.ensure_sentinel_presence()

        @self.bot.event
        async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
            try:
                await self.handle_voice_state_update(member, before, after)
            except Exception:
                logger.exception("on_voice_state_update error")

    async def start_bot(self) -> None:
        await self.bot.start(self.token)

    async def ensure_sentinel_presence(self) -> None:
        guild = self.bot.get_guild(self.guild_id)
        if guild is None:
            guild = await self.bot.fetch_guild(self.guild_id)

        voice_channel = guild.get_channel(self.sentinel_channel_id) or await self.bot.fetch_channel(self.sentinel_channel_id)
        if not isinstance(voice_channel, discord.VoiceChannel):
            logger.error("Sentinel channel is not a voice channel")
            return

        if guild.voice_client and guild.voice_client.is_connected():
            if guild.voice_client.channel and guild.voice_client.channel.id != self.sentinel_channel_id:
                await guild.voice_client.move_to(voice_channel)
            return

        await voice_channel.connect(reconnect=True)
        logger.info(f"Coordinator connected to sentinel voice {voice_channel.name}")

    async def handle_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        # Only react to joins into sentinel channel
        if after and after.channel and after.channel.id == self.sentinel_channel_id and not member.bot:
            logger.info(f"Member {member} joined sentinel channel; assigning slot")
            slot_channel = await self.pick_first_free_slot(member.guild)
            if slot_channel is None:
                logger.warning("No free verification slot channels available")
                return

            await member.move_to(slot_channel)
            logger.info(f"Moved {member} to slot {slot_channel.name}")

            # assign a free verifier bot
            verifier = self.pick_free_verifier()
            if verifier:
                await verifier.enqueue_verification(member.id, slot_channel.id)
            else:
                logger.warning("No free verifier bots available right now")

    async def pick_first_free_slot(self, guild: discord.Guild) -> Optional[discord.VoiceChannel]:
        # In order 1..9 find empty channel
        for chan_id in self.slot_channel_ids:
            channel = guild.get_channel(chan_id)
            if isinstance(channel, discord.VoiceChannel) and len(channel.members) == 0:
                return channel
        return None

    def pick_free_verifier(self) -> Optional["VerifierBot"]:
        # Naive: first verifier which reports free
        for v in self.verifier_bots:
            if v.is_available:
                return v
        return None

