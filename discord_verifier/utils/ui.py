import logging
from typing import Optional

import discord


logger = logging.getLogger(__name__)


class GenderSelect(discord.ui.Select):
    def __init__(self, male_role_id: int, female_role_id: int):
        self.male_role_id = male_role_id
        self.female_role_id = female_role_id
        options = [
            discord.SelectOption(label="Мужской", value=str(male_role_id), emoji="♂️"),
            discord.SelectOption(label="Женский", value=str(female_role_id), emoji="♀️"),
        ]
        super().__init__(placeholder="Выберите гендер", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        view: GenderView = self.view  # type: ignore
        val = self.values[0]
        try:
            view.selected_role_id = int(val)
            await interaction.response.send_message("Спасибо! Роль будет выдана.", ephemeral=True)
            view.stop()
        except Exception:
            logger.exception("GenderSelect callback failed")


class GenderView(discord.ui.View):
    def __init__(self, male_role_id: int, female_role_id: int, timeout: float = 120.0):
        super().__init__(timeout=timeout)
        self.selected_role_id: Optional[int] = None
        self.add_item(GenderSelect(male_role_id, female_role_id))

