from __future__ import annotations

import asyncio
import logging

import discord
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
        intents.message_content = True

        super().__init__(
            command_prefix=self.settings.command_prefix,
            intents=intents,
            help_command=None,
        )

        self.database = Database(self.settings.database_path)
        self.economy = EconomyService(self.database, self.settings)

    async def setup_hook(self) -> None:
        self.database.initialize()
        await self.add_cog(EconomyCog(self))
        await self.add_cog(GamesCog(self))

    async def on_ready(self) -> None:
        if self.user is None:
            return
        logging.info("Connected as %s (%s)", self.user, self.user.id)


async def main() -> None:
    bot = LuckyLoungeBot()
    async with bot:
        await bot.start(bot.settings.discord_token)


from lucky_lounge.cogs.economy import EconomyCog  # noqa: E402
from lucky_lounge.cogs.games import GamesCog  # noqa: E402


if __name__ == "__main__":
    asyncio.run(main())
