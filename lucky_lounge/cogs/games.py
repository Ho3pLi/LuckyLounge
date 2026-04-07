from __future__ import annotations

from discord.ext import commands


DISPLAY_SIDES = {
    "heads": "testa",
    "tails": "croce",
}


class GamesCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="coinflip", aliases=["cf"])
    @commands.cooldown(1, 3, commands.BucketType.user)
    async def coinflip(self, ctx: commands.Context, side: str, wager: int) -> None:
        try:
            result = self.bot.economy.play_coinflip(
                ctx.author.id,
                ctx.author.display_name,
                side,
                wager,
            )
        except ValueError as exc:
            await ctx.send(f"{ctx.author.mention}, {exc}")
            return

        if result.won:
            await ctx.send(
                f"{ctx.author.mention}, e' uscito **{DISPLAY_SIDES[result.outcome]}**. "
                f"Hai vinto **{result.payout}** crediti. Saldo: **{result.wallet.balance}**."
            )
            return

        await ctx.send(
            f"{ctx.author.mention}, e' uscito **{DISPLAY_SIDES[result.outcome]}**. "
            f"Hai perso **{result.wager}** crediti. Saldo: **{result.wallet.balance}**."
        )
