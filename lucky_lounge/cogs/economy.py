from __future__ import annotations

from datetime import UTC, datetime

import discord
from discord import app_commands
from discord.ext import commands

from lucky_lounge.i18n import locale_key, translate
from lucky_lounge.ui import info_embed, success_embed


class EconomyCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="balance", description=locale_key("Show your current credit balance.", "cmd.balance.description"))
    async def balance(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        wallet = self.bot.economy.get_wallet(user.id, user.display_name)
        embed = info_embed(
            translate(locale, "balance.title"),
            translate(locale, "balance.description", balance=wallet.balance),
            user=user,
        )
        embed.add_field(
            name=translate(locale, "balance.wallet"),
            value=f"`{translate(locale, 'common.credits', amount=wallet.balance)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "balance.daily_reward"),
            value=f"`{translate(locale, 'common.credits', amount=self.bot.settings.daily_reward)}`",
            inline=True,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="daily", description=locale_key("Claim your daily bonus.", "cmd.daily.description"))
    @app_commands.checks.cooldown(1, 5.0)
    async def daily(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        try:
            result = self.bot.economy.claim_daily(user.id, user.display_name)
        except ValueError as exc:
            next_claim_at = datetime.fromisoformat(str(exc))
            remaining = next_claim_at - datetime.now(UTC)
            total_seconds = max(int(remaining.total_seconds()), 0)
            hours, remainder = divmod(total_seconds, 3600)
            minutes, _ = divmod(remainder, 60)
            embed = info_embed(
                translate(locale, "daily.unavailable_title"),
                translate(locale, "daily.unavailable_description", hours=hours, minutes=minutes),
                user=user,
            )
            embed.add_field(
                name=translate(locale, "daily.reward"),
                value=f"`{translate(locale, 'common.credits', amount=self.bot.settings.daily_reward)}`",
                inline=True,
            )
            await interaction.response.send_message(
                embed=embed,
                ephemeral=True,
            )
            return

        embed = success_embed(
            translate(locale, "daily.claimed_title"),
            translate(locale, "daily.claimed_description", reward=result.reward),
            user=user,
        )
        embed.add_field(
            name=translate(locale, "daily.reward"),
            value=f"`{translate(locale, 'common.credits', amount=result.reward)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "daily.new_balance"),
            value=f"`{translate(locale, 'common.credits', amount=result.wallet.balance)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "daily.next_claim"),
            value=f"<t:{int(result.next_claim_at.timestamp())}:R>",
            inline=False,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(
        name="leaderboard",
        description=locale_key("Show the richest players.", "cmd.leaderboard.description"),
    )
    async def leaderboard(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        entries = self.bot.economy.get_leaderboard()

        embed = info_embed(
            translate(locale, "leaderboard.title"),
            translate(locale, "leaderboard.description"),
            user=user,
        )
        if not entries:
            embed.description = translate(locale, "leaderboard.empty")
            await interaction.response.send_message(embed=embed)
            return

        lines = [
            translate(
                locale,
                "leaderboard.entry",
                rank=entry.rank,
                username=entry.username,
                balance=translate(locale, "common.credits", amount=entry.balance),
            )
            for entry in entries
        ]
        embed.add_field(
            name=translate(locale, "leaderboard.field", count=len(entries)),
            value="\n".join(lines),
            inline=False,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="profile", description=locale_key("Show your player profile.", "cmd.profile.description"))
    async def profile(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        profile = self.bot.economy.get_profile(user.id, user.display_name)
        favorite_game = (
            translate(locale, f"game.{profile.favorite_game}")
            if profile.favorite_game is not None
            else translate(locale, "profile.no_favorite_game")
        )

        embed = info_embed(
            translate(locale, "profile.title"),
            translate(locale, "profile.description"),
            user=user,
        )
        embed.add_field(
            name=translate(locale, "profile.balance"),
            value=f"`{translate(locale, 'common.credits', amount=profile.wallet.balance)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.rank"),
            value=f"`#{profile.leaderboard_rank}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.games_played"),
            value=f"`{profile.games_played}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.record"),
            value=f"`{translate(locale, 'profile.record_value', wins=profile.wins, losses=profile.losses)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.total_wagered"),
            value=f"`{translate(locale, 'common.credits', amount=profile.total_wagered)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.total_payout"),
            value=f"`{translate(locale, 'common.credits', amount=profile.total_payout)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.net_profit"),
            value=f"`{translate(locale, 'common.credits', amount=profile.net_profit)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.best_payout"),
            value=f"`{translate(locale, 'common.credits', amount=profile.best_payout)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "profile.favorite_game"),
            value=f"`{favorite_game}`",
            inline=True,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="help", description=locale_key("Show the available commands.", "cmd.help.description"))
    async def help(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        embed = info_embed(
            translate(locale, "help.title"),
            translate(locale, "help.description"),
            user=user,
        )
        embed.add_field(name="/balance", value=translate(locale, "help.balance"), inline=False)
        embed.add_field(name="/daily", value=translate(locale, "help.daily"), inline=False)
        embed.add_field(
            name="/coinflip",
            value=translate(locale, "help.coinflip"),
            inline=False,
        )
        embed.add_field(
            name="/blackjack",
            value=translate(locale, "help.blackjack"),
            inline=False,
        )
        embed.add_field(
            name="/slots",
            value=translate(locale, "help.slots"),
            inline=False,
        )
        embed.add_field(
            name="/leaderboard",
            value=translate(locale, "help.leaderboard"),
            inline=False,
        )
        embed.add_field(
            name="/profile",
            value=translate(locale, "help.profile"),
            inline=False,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
