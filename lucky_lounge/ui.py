from __future__ import annotations

import discord


BRAND_COLOR = discord.Color.from_rgb(212, 175, 55)
SUCCESS_COLOR = discord.Color.from_rgb(46, 204, 113)
ERROR_COLOR = discord.Color.from_rgb(231, 76, 60)
INFO_COLOR = discord.Color.from_rgb(52, 152, 219)


def base_embed(
    *,
    title: str,
    description: str | None = None,
    color: discord.Color = BRAND_COLOR,
    user: discord.abc.User | None = None,
) -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_footer(text="Lucky Lounge")
    if user is not None:
        embed.set_author(name=user.display_name, icon_url=user.display_avatar.url)
    return embed


def error_embed(message: str, *, user: discord.abc.User | None = None) -> discord.Embed:
    return base_embed(
        title="Action failed",
        description=message,
        color=ERROR_COLOR,
        user=user,
    )


def success_embed(
    title: str,
    description: str | None = None,
    *,
    user: discord.abc.User | None = None,
) -> discord.Embed:
    return base_embed(title=title, description=description, color=SUCCESS_COLOR, user=user)


def info_embed(
    title: str,
    description: str | None = None,
    *,
    user: discord.abc.User | None = None,
) -> discord.Embed:
    return base_embed(title=title, description=description, color=INFO_COLOR, user=user)
