from __future__ import annotations

from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands


DISPLAY_SIDES = {
    "heads": "testa",
    "tails": "croce",
}


class GamesCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="coinflip", description="Scommetti su testa o croce.")
    @app_commands.describe(side="Scegli testa o croce", wager="Numero di crediti da puntare")
    @app_commands.checks.cooldown(1, 3.0)
    async def coinflip(
        self,
        interaction: discord.Interaction,
        side: Literal["testa", "croce"],
        wager: int,
    ) -> None:
        user = interaction.user
        try:
            result = self.bot.economy.play_coinflip(
                user.id,
                user.display_name,
                side,
                wager,
            )
        except ValueError as exc:
            await interaction.response.send_message(f"{user.mention}, {exc}", ephemeral=True)
            return

        if result.won:
            await interaction.response.send_message(
                f"{user.mention}, e' uscito **{DISPLAY_SIDES[result.outcome]}**. "
                f"Hai vinto **{result.payout}** crediti. Saldo: **{result.wallet.balance}**."
            )
            return

        await interaction.response.send_message(
            f"{user.mention}, e' uscito **{DISPLAY_SIDES[result.outcome]}**. "
            f"Hai perso **{result.wager}** crediti. Saldo: **{result.wallet.balance}**."
        )
