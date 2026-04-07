from __future__ import annotations

from datetime import UTC, datetime

import discord
from discord import app_commands
from discord.ext import commands


class EconomyCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="balance", description="Mostra il tuo saldo di crediti.")
    async def balance(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        wallet = self.bot.economy.get_wallet(user.id, user.display_name)
        await interaction.response.send_message(
            f"{user.mention}, hai **{wallet.balance}** crediti."
        )

    @app_commands.command(name="daily", description="Riscatta il bonus giornaliero.")
    @app_commands.checks.cooldown(1, 5.0)
    async def daily(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        try:
            result = self.bot.economy.claim_daily(user.id, user.display_name)
        except ValueError as exc:
            next_claim_at = datetime.fromisoformat(str(exc))
            remaining = next_claim_at - datetime.now(UTC)
            total_seconds = max(int(remaining.total_seconds()), 0)
            hours, remainder = divmod(total_seconds, 3600)
            minutes, _ = divmod(remainder, 60)
            await interaction.response.send_message(
                f"{user.mention}, hai gia' preso il daily. Riprova tra **{hours}h {minutes}m**.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"{user.mention}, hai ricevuto **{result.reward}** crediti. "
            f"Saldo attuale: **{result.wallet.balance}**."
        )

    @app_commands.command(name="helpme", description="Mostra i comandi disponibili.")
    async def helpme(self, interaction: discord.Interaction) -> None:
        lines = [
            "**Lucky Lounge Commands**",
            "`/balance` Mostra il tuo saldo.",
            "`/daily` Riscatta il bonus giornaliero.",
            "`/coinflip scelta:<testa|croce> puntata:<numero>` Gioca a testa o croce.",
        ]
        await interaction.response.send_message("\n".join(lines), ephemeral=True)
