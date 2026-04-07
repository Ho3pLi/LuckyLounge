from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

from config import load_settings
from lucky_lounge.database import Database
from lucky_lounge.emoji import CardEmojiManager
from lucky_lounge.i18n import LuckyLoungeTranslator, translate
from lucky_lounge.services.economy import EconomyService
from lucky_lounge.ui import error_embed


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


class LuckyLoungeBot(commands.Bot):
    def __init__(self) -> None:
        self.settings = load_settings()

        intents = discord.Intents.default()

        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
            help_command=None,
        )

        self.database = Database(self.settings.database_path)
        self.economy = EconomyService(self.database, self.settings)
        self.card_emojis = CardEmojiManager(self)

    async def setup_hook(self) -> None:
        self.database.initialize()
        await self.tree.set_translator(LuckyLoungeTranslator())
        await self.add_cog(EconomyCog(self))
        await self.add_cog(GamesCog(self))
        await self.tree.sync()

    async def on_ready(self) -> None:
        if self.user is None:
            return
        logging.info("Connected as %s (%s)", self.user, self.user.id)

    async def on_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        locale = interaction.locale
        if isinstance(error, app_commands.CommandOnCooldown):
            message = translate(locale, "error.cooldown", retry_after=f"{error.retry_after:.1f}")
        else:
            logging.exception("Unhandled app command error", exc_info=error)
            message = translate(locale, "error.unexpected")

        embed = error_embed(message, user=interaction.user)
        embed.title = translate(locale, "embed.error_title")

        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)


async def main() -> None:
    bot = LuckyLoungeBot()
    async with bot:
        await bot.start(bot.settings.discord_token)


from lucky_lounge.cogs.economy import EconomyCog  # noqa: E402
from lucky_lounge.cogs.games import GamesCog  # noqa: E402


if __name__ == "__main__":
    asyncio.run(main())
