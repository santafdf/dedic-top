import yaml
from dataclasses import dataclass
from typing import List, Optional, Dict, Any


@dataclass
class RolesConfig:
	unverified_role_id: int
	denied_role_id: int
	male_role_id: int
	female_role_id: int


@dataclass
class AudioPrompts:
	welcome: str
	ask_age: str


@dataclass
class AudioFiles:
	welcome: str
	ask_age: str


@dataclass
class AudioConfig:
	use_tts: bool
	tts_voice: str
	prompts: AudioPrompts
	audio_files: AudioFiles


@dataclass
class TimeoutsConfig:
	dm_response: int
	connect_voice: int


@dataclass
class AppConfig:
	guild_id: int
	waiting_voice_id: int
	verification_room_ids: List[int]
	final_category_id: Optional[int]
	final_voice_ids: List[int]
	roles: RolesConfig
	audio: AudioConfig
	timeouts: TimeoutsConfig


class ConfigLoader:
	@staticmethod
	def load_config(path: str) -> AppConfig:
		with open(path, 'r', encoding='utf-8') as f:
			raw: Dict[str, Any] = yaml.safe_load(f)

		roles = RolesConfig(**raw["roles"])
		prompts = AudioPrompts(**raw["audio"]["prompts"]) 
		audio_files = AudioFiles(**raw["audio"]["audio_files"]) 
		audio = AudioConfig(
			use_tts=raw["audio"]["use_tts"],
			tts_voice=raw["audio"]["tts_voice"],
			prompts=prompts,
			audio_files=audio_files,
		)
		timeouts = TimeoutsConfig(**raw["timeouts"]) 

		return AppConfig(
			guild_id=int(raw["guild_id"]),
			waiting_voice_id=int(raw["waiting_voice_id"]),
			verification_room_ids=[int(x) for x in raw["verification_room_ids"]],
			final_category_id=int(raw["final_category_id"]) if raw.get("final_category_id") else None,
			final_voice_ids=[int(x) for x in raw.get("final_voice_ids", [])],
			roles=roles,
			audio=audio,
			timeouts=timeouts,
		)