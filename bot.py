from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

from config import load_settings
from lucky_lounge.database import Database
from lucky_lounge.services.economy import EconomyService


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

    async def setup_hook(self) -> None:
        self.database.initialize()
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
        if isinstance(error, app_commands.CommandOnCooldown):
            message = f"Comando in cooldown. Riprova tra {error.retry_after:.1f} secondi."
        else:
            logging.exception("Unhandled app command error", exc_info=error)
            message = "Si e' verificato un errore durante l'esecuzione del comando."

        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)


async def main() -> None:
    bot = LuckyLoungeBot()
    async with bot:
        await bot.start(bot.settings.discord_token)


from lucky_lounge.cogs.economy import EconomyCog  # noqa: E402
from lucky_lounge.cogs.games import GamesCog  # noqa: E402


if __name__ == "__main__":
    asyncio.run(main())
