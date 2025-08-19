import asyncio
import logging
import os
from typing import List, Optional, Dict

import yaml

from bots.coordinator import CoordinatorBot
from bots.verifier import VerifierBot


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("runner")


def load_config(path: str) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


async def run_all(config_path: str) -> None:
    config = load_config(config_path)

    coordinator_token: str = config["tokens"]["coordinator"]
    verifier_tokens: List[str] = config["tokens"].get("verifiers", [])

    guild_id: int = int(config.get("guild_id"))

    voice_cfg = config["voice"]
    sentinel_channel_id: int = int(voice_cfg["sentinel_channel_id"])  # where coordinator sits
    slot_channel_ids: List[int] = [int(x) for x in voice_cfg["slot_channel_ids"]]
    post_verify_category_id: int = int(voice_cfg["post_verify_category_id"]) if voice_cfg.get("post_verify_category_id") else 0

    roles_cfg = config["roles"]
    pre_verification_role_id: int = int(roles_cfg["pre_verification_role_id"]) if roles_cfg.get("pre_verification_role_id") else 0
    underage_role_id: int = int(roles_cfg["underage_role_id"]) if roles_cfg.get("underage_role_id") else 0
    male_role_id: int = int(roles_cfg["male_role_id"]) if roles_cfg.get("male_role_id") else 0
    female_role_id: int = int(roles_cfg["female_role_id"]) if roles_cfg.get("female_role_id") else 0

    audio_cfg = config.get("audio", {})

    verifier_bots: List[VerifierBot] = []
    for token in verifier_tokens:
        bot = VerifierBot(
            token=token,
            guild_id=guild_id,
            slot_channel_ids=slot_channel_ids,
            post_verify_category_id=post_verify_category_id,
            roles={
                "pre_verification": pre_verification_role_id,
                "underage": underage_role_id,
                "male": male_role_id,
                "female": female_role_id,
            },
            audio_cfg=audio_cfg,
        )
        verifier_bots.append(bot)

    coordinator = CoordinatorBot(
        token=coordinator_token,
        guild_id=guild_id,
        sentinel_channel_id=sentinel_channel_id,
        slot_channel_ids=slot_channel_ids,
        verifier_bots=verifier_bots,
    )

    await asyncio.gather(
        coordinator.start_bot(),
        *[v.start_bot() for v in verifier_bots],
    )


if __name__ == "__main__":
    cfg_path = os.environ.get("DISCORD_VERIFIER_CONFIG", "config.yaml")
    asyncio.run(run_all(cfg_path))

