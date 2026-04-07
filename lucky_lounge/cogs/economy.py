from __future__ import annotations

from datetime import UTC, datetime

from discord.ext import commands


class EconomyCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="balance", aliases=["bal", "saldo"])
    async def balance(self, ctx: commands.Context) -> None:
        wallet = self.bot.economy.get_wallet(ctx.author.id, ctx.author.display_name)
        await ctx.send(f"{ctx.author.mention}, hai **{wallet.balance}** crediti.")

    @commands.command(name="daily")
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def daily(self, ctx: commands.Context) -> None:
        try:
            result = self.bot.economy.claim_daily(ctx.author.id, ctx.author.display_name)
        except ValueError as exc:
            next_claim_at = datetime.fromisoformat(str(exc))
            remaining = next_claim_at - datetime.now(UTC)
            total_seconds = max(int(remaining.total_seconds()), 0)
            hours, remainder = divmod(total_seconds, 3600)
            minutes, _ = divmod(remainder, 60)
            await ctx.send(
                f"{ctx.author.mention}, hai gia' preso il daily. Riprova tra **{hours}h {minutes}m**."
            )
            return

        await ctx.send(
            f"{ctx.author.mention}, hai ricevuto **{result.reward}** crediti. "
            f"Saldo attuale: **{result.wallet.balance}**."
        )

    @commands.command(name="helpme")
    async def helpme(self, ctx: commands.Context) -> None:
        prefix = self.bot.settings.command_prefix
        lines = [
            "**Lucky Lounge Commands**",
            f"`{prefix}balance` Mostra il tuo saldo.",
            f"`{prefix}daily` Riscatta il bonus giornaliero.",
            f"`{prefix}coinflip <testa|croce> <puntata>` Gioca a testa o croce.",
        ]
        await ctx.send("\n".join(lines))
