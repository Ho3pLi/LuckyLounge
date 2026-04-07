from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from lucky_lounge.errors import UserInputError
from lucky_lounge.i18n import locale_key, translate
from lucky_lounge.ui import error_embed, success_embed


DISPLAY_SIDES = {
    "heads": "heads",
    "tails": "tails",
}

SLOT_SYMBOLS = {
    "cherry": "🍒",
    "grape": "🍇",
    "bell": "🔔",
    "seven": "7️⃣",
}


class GamesCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="coinflip", description=locale_key("Bet on a coin flip.", "cmd.coinflip.description"))
    @app_commands.describe(
        side=locale_key("Choose heads or tails", "cmd.coinflip.param.side"),
        wager=locale_key("Number of credits to wager", "cmd.coinflip.param.wager"),
    )
    @app_commands.choices(
        side=[
            app_commands.Choice(name=locale_key("Heads", "choice.heads"), value="heads"),
            app_commands.Choice(name=locale_key("Tails", "choice.tails"), value="tails"),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0)
    async def coinflip(
        self,
        interaction: discord.Interaction,
        side: str,
        wager: int,
    ) -> None:
        user = interaction.user
        locale = interaction.locale
        try:
            result = self.bot.economy.play_coinflip(
                user.id,
                user.display_name,
                side,
                wager,
            )
        except UserInputError as exc:
            embed = error_embed(translate(locale, exc.key, **exc.kwargs), user=user)
            embed.title = translate(locale, "embed.error_title")
            await interaction.response.send_message(
                embed=embed,
                ephemeral=True,
            )
            return

        title = translate(locale, "coinflip.title_win") if result.won else translate(locale, "coinflip.title_loss")
        description = translate(
            locale,
            "coinflip.description",
            outcome=translate(locale, f"coinflip.{DISPLAY_SIDES[result.outcome]}"),
        )
        embed = success_embed(title, description, user=user)
        embed.color = discord.Color.from_rgb(46, 204, 113) if result.won else discord.Color.from_rgb(230, 126, 34)
        embed.add_field(
            name=translate(locale, "coinflip.choice"),
            value=f"`{translate(locale, f'coinflip.{side}')}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "coinflip.wager"),
            value=f"`{translate(locale, 'common.credits', amount=result.wager)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "coinflip.outcome"),
            value=f"`{translate(locale, f'coinflip.{DISPLAY_SIDES[result.outcome]}')}`",
            inline=True,
        )

        if result.won:
            embed.add_field(
                name=translate(locale, "coinflip.payout"),
                value=f"`{translate(locale, 'common.credits', amount=result.payout)}`",
                inline=True,
            )
            embed.add_field(
                name=translate(locale, "coinflip.current_balance"),
                value=f"`{translate(locale, 'common.credits', amount=result.wallet.balance)}`",
                inline=True,
            )
            await interaction.response.send_message(embed=embed)
            return

        embed.add_field(
            name=translate(locale, "coinflip.loss"),
            value=f"`{translate(locale, 'common.credits', amount=result.wager)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "coinflip.current_balance"),
            value=f"`{translate(locale, 'common.credits', amount=result.wallet.balance)}`",
            inline=True,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="slots", description=locale_key("Spin the slot machine.", "cmd.slots.description"))
    @app_commands.describe(wager=locale_key("Number of credits to wager", "cmd.slots.param.wager"))
    @app_commands.checks.cooldown(1, 3.0)
    async def slots(self, interaction: discord.Interaction, wager: int) -> None:
        user = interaction.user
        locale = interaction.locale
        try:
            result = self.bot.economy.play_slots(
                user.id,
                user.display_name,
                wager,
            )
        except UserInputError as exc:
            embed = error_embed(translate(locale, exc.key, **exc.kwargs), user=user)
            embed.title = translate(locale, "embed.error_title")
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        title = translate(locale, "slots.title_win") if result.won else translate(locale, "slots.title_loss")
        rendered_symbols = " ".join(SLOT_SYMBOLS[symbol] for symbol in result.symbols)
        embed = success_embed(
            title,
            translate(locale, "slots.description", symbols=rendered_symbols),
            user=user,
        )
        embed.color = discord.Color.from_rgb(46, 204, 113) if result.won else discord.Color.from_rgb(192, 57, 43)
        embed.add_field(name=translate(locale, "slots.reels"), value=rendered_symbols, inline=False)
        embed.add_field(
            name=translate(locale, "slots.wager"),
            value=f"`{translate(locale, 'common.credits', amount=result.wager)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "slots.multiplier"),
            value=f"`x{result.multiplier:g}`",
            inline=True,
        )
        if result.won:
            embed.add_field(
                name=translate(locale, "slots.payout"),
                value=f"`{translate(locale, 'common.credits', amount=result.payout)}`",
                inline=True,
            )
        else:
            embed.add_field(
                name=translate(locale, "slots.loss"),
                value=f"`{translate(locale, 'common.credits', amount=result.wager)}`",
                inline=True,
            )
        embed.add_field(
            name=translate(locale, "slots.current_balance"),
            value=f"`{translate(locale, 'common.credits', amount=result.wallet.balance)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "slots.payout_table"),
            value=translate(locale, "slots.payout_table_value"),
            inline=False,
        )
        await interaction.response.send_message(embed=embed)
