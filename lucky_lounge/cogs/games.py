from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from lucky_lounge.errors import UserInputError
from lucky_lounge.i18n import locale_key, translate
from lucky_lounge.rendering import render_blackjack_file
from lucky_lounge.services.economy import BlackjackResult, BlackjackSession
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

CARD_SUITS = {
    "S": "♠",
    "H": "♥",
    "D": "♦",
    "C": "♣",
}


class BlackjackView(discord.ui.View):
    def __init__(self, cog: GamesCog, user_id: int, locale: discord.Locale | str | None) -> None:
        super().__init__(timeout=300)
        self.cog = cog
        self.user_id = user_id
        self.hit.label = translate(locale, "blackjack.hit")
        self.stand.label = translate(locale, "blackjack.stand")

    async def _reject_if_wrong_user(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.user_id:
            return False

        locale = interaction.locale
        embed = error_embed(translate(locale, "error.blackjack_not_yours"), user=interaction.user)
        embed.title = translate(locale, "embed.error_title")
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return True

    @discord.ui.button(style=discord.ButtonStyle.primary, custom_id="luckylounge:blackjack:hit")
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if await self._reject_if_wrong_user(interaction):
            return
        await self.cog.handle_blackjack_hit(interaction)

    @discord.ui.button(style=discord.ButtonStyle.secondary, custom_id="luckylounge:blackjack:stand")
    async def stand(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if await self._reject_if_wrong_user(interaction):
            return
        await self.cog.handle_blackjack_stand(interaction)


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

    @app_commands.command(name="blackjack", description=locale_key("Play a game of blackjack.", "cmd.blackjack.description"))
    @app_commands.describe(wager=locale_key("Number of credits to wager for a new hand", "cmd.blackjack.param.wager"))
    @app_commands.checks.cooldown(1, 2.0)
    async def blackjack(self, interaction: discord.Interaction, wager: int | None = None) -> None:
        user = interaction.user
        locale = interaction.locale

        if wager is None:
            session = self.bot.economy.get_blackjack_session(user.id, user.display_name)
            if session is None:
                await self._send_user_error(interaction, "error.blackjack_wager_required")
                return

            embed, image = await self._build_blackjack_session_embed(interaction, locale, user, session)
            await interaction.response.send_message(
                embed=embed,
                file=image,
                view=BlackjackView(self, user.id, locale),
            )
            return

        try:
            session, result = self.bot.economy.start_blackjack(user.id, user.display_name, wager)
        except UserInputError as exc:
            await self._send_user_error(interaction, exc.key, **exc.kwargs)
            return

        if result is not None:
            embed, image = await self._build_blackjack_result_embed(interaction, locale, user, result)
            await interaction.response.send_message(embed=embed, file=image)
            return

        assert session is not None
        embed, image = await self._build_blackjack_session_embed(interaction, locale, user, session)
        await interaction.response.send_message(
            embed=embed,
            file=image,
            view=BlackjackView(self, user.id, locale),
        )

    async def handle_blackjack_hit(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        try:
            session, result = self.bot.economy.hit_blackjack(user.id, user.display_name)
        except UserInputError as exc:
            embed = error_embed(translate(locale, exc.key, **exc.kwargs), user=user)
            embed.title = translate(locale, "embed.error_title")
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        if result is not None:
            embed, image = await self._build_blackjack_result_embed(interaction, locale, user, result)
            await interaction.response.edit_message(embed=embed, attachments=[image], view=None)
            return

        assert session is not None
        embed, image = await self._build_blackjack_session_embed(interaction, locale, user, session)
        await interaction.response.edit_message(
            embed=embed,
            attachments=[image],
            view=BlackjackView(self, user.id, locale),
        )

    async def handle_blackjack_stand(self, interaction: discord.Interaction) -> None:
        user = interaction.user
        locale = interaction.locale
        try:
            result = self.bot.economy.stand_blackjack(user.id, user.display_name)
        except UserInputError as exc:
            embed = error_embed(translate(locale, exc.key, **exc.kwargs), user=user)
            embed.title = translate(locale, "embed.error_title")
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        embed, image = await self._build_blackjack_result_embed(interaction, locale, user, result)
        await interaction.response.edit_message(embed=embed, attachments=[image], view=None)

    async def _send_user_error(self, interaction: discord.Interaction, key: str, **kwargs: object) -> None:
        locale = interaction.locale
        embed = error_embed(translate(locale, key, **kwargs), user=interaction.user)
        embed.title = translate(locale, "embed.error_title")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _build_blackjack_session_embed(
        self,
        interaction: discord.Interaction,
        locale: discord.Locale | str | None,
        user: discord.abc.User,
        session: BlackjackSession,
    ) -> tuple[discord.Embed, discord.File]:
        player_value = self.bot.economy.blackjack_hand_value(session.player_cards)
        embed = success_embed(
            translate(locale, "blackjack.title_active"),
            translate(locale, "blackjack.description_active"),
            user=user,
        )
        embed.color = discord.Color.from_rgb(241, 196, 15)
        embed.add_field(
            name=translate(locale, "blackjack.player_hand"),
            value=f"`{player_value}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "blackjack.dealer_hand"),
            value=f"`{self._card_value_label(session.dealer_cards[0])}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "blackjack.wager"),
            value=f"`{translate(locale, 'common.credits', amount=session.wager)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "blackjack.current_balance"),
            value=f"`{translate(locale, 'common.credits', amount=session.wallet.balance)}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "blackjack.actions"),
            value=translate(locale, "blackjack.actions_value"),
            inline=False,
        )
        image = render_blackjack_file(
            player_cards=session.player_cards,
            dealer_cards=session.dealer_cards,
            hide_dealer_hole=True,
            player_total=player_value,
            dealer_total_display=self._card_value_label(session.dealer_cards[0]),
        )
        embed.set_image(url="attachment://blackjack_table.png")
        return embed, image

    async def _build_blackjack_result_embed(
        self,
        interaction: discord.Interaction,
        locale: discord.Locale | str | None,
        user: discord.abc.User,
        result: BlackjackResult,
    ) -> tuple[discord.Embed, discord.File]:
        if result.outcome == "blackjack":
            title_key = "blackjack.title_blackjack"
            desc_key = "blackjack.description_blackjack"
            color = discord.Color.from_rgb(46, 204, 113)
        elif result.outcome in {"win"}:
            title_key = "blackjack.title_win"
            desc_key = "blackjack.description_win"
            color = discord.Color.from_rgb(46, 204, 113)
        elif result.outcome == "push":
            title_key = "blackjack.title_push"
            desc_key = "blackjack.description_push"
            color = discord.Color.from_rgb(52, 152, 219)
        else:
            title_key = "blackjack.title_loss"
            desc_key = "blackjack.description_loss"
            color = discord.Color.from_rgb(231, 76, 60)

        embed = success_embed(
            translate(locale, title_key),
            translate(locale, desc_key),
            user=user,
        )
        embed.color = color
        embed.add_field(
            name=translate(locale, "blackjack.player_hand"),
            value=f"`{result.player_total}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "blackjack.dealer_hand"),
            value=f"`{result.dealer_total}`",
            inline=True,
        )
        embed.add_field(
            name=translate(locale, "blackjack.wager"),
            value=f"`{translate(locale, 'common.credits', amount=result.wager)}`",
            inline=True,
        )
        if result.payout > 0:
            embed.add_field(
                name=translate(locale, "blackjack.payout"),
                value=f"`{translate(locale, 'common.credits', amount=result.payout)}`",
                inline=True,
            )
        else:
            embed.add_field(
                name=translate(locale, "blackjack.loss"),
                value=f"`{translate(locale, 'common.credits', amount=result.wager)}`",
                inline=True,
            )
        embed.add_field(
            name=translate(locale, "blackjack.current_balance"),
            value=f"`{translate(locale, 'common.credits', amount=result.wallet.balance)}`",
            inline=True,
        )
        image = render_blackjack_file(
            player_cards=result.player_cards,
            dealer_cards=result.dealer_cards,
            hide_dealer_hole=False,
            player_total=result.player_total,
            dealer_total_display=str(result.dealer_total),
        )
        embed.set_image(url="attachment://blackjack_table.png")
        return embed, image

    def _card_value_label(self, card: str) -> str:
        rank = card[:-1]
        if rank == "A":
            return "11/1"
        if rank in {"J", "Q", "K"}:
            return "10"
        return rank
