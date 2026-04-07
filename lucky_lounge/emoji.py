from __future__ import annotations

from pathlib import Path

import discord


ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

RANK_TO_FILENAME = {
    "A": "ace",
    "K": "king",
    "Q": "queen",
    "J": "jack",
    "10": "10",
    "9": "9",
    "8": "8",
    "7": "7",
    "6": "6",
    "5": "5",
    "4": "4",
    "3": "3",
    "2": "2",
}

SUIT_TO_FILENAME = {
    "S": "spades",
    "H": "hearts",
    "D": "diamonds",
    "C": "clubs",
}


class CardEmojiManager:
    def __init__(self, client: discord.Client) -> None:
        self.client = client
        self._cache: dict[str, discord.Emoji | discord.PartialEmoji] = {}
        self._file_cache: dict[Path, bytes] = {}

    async def get_card_emoji(self, guild: discord.Guild | None, card: str) -> str | None:
        if guild is None:
            return None

        name = self._emoji_name(card)
        cached = self._cache.get(name)
        if cached is not None:
            return str(cached)

        emoji = self._find_emoji_in_guild(guild, name)
        if emoji is None:
            emoji = self._find_emoji_in_other_guilds(name)
        if emoji is None:
            emoji = await self._create_emoji(guild, card, name)
        if emoji is None:
            return None

        self._cache[name] = emoji
        return str(emoji)

    def _find_emoji_in_guild(self, guild: discord.Guild, name: str) -> discord.Emoji | None:
        exact = discord.utils.get(guild.emojis, name=name)
        if exact is not None:
            return exact
        return discord.utils.find(lambda emoji: emoji.name.lower() == name.lower(), guild.emojis)

    def _find_emoji_in_other_guilds(self, name: str) -> discord.Emoji | None:
        for other_guild in self.client.guilds:
            emoji = self._find_emoji_in_guild(other_guild, name)
            if emoji is not None and emoji.available:
                self._cache[name] = emoji
                return emoji
        return None

    async def _create_emoji(self, guild: discord.Guild, card: str, name: str) -> discord.Emoji | None:
        me = guild.me or guild.get_member(self.client.user.id if self.client.user else 0)
        if me is None or not me.guild_permissions.manage_emojis_and_stickers:
            return None

        try:
            await guild.fetch_emojis()
        except discord.HTTPException:
            return None

        if len([emoji for emoji in guild.emojis if not emoji.animated]) >= guild.emoji_limit:
            return None

        image_path = self._asset_path(card)
        if not image_path.exists():
            return None

        image_bytes = self._file_cache.get(image_path)
        if image_bytes is None:
            image_bytes = image_path.read_bytes()
            self._file_cache[image_path] = image_bytes

        try:
            emoji = await guild.create_custom_emoji(
                name=name,
                image=image_bytes,
                reason="Lucky Lounge blackjack card emoji",
            )
        except discord.HTTPException:
            return None

        self._cache[name] = emoji
        return emoji

    def _emoji_name(self, card: str) -> str:
        rank = card[:-1]
        suit = card[-1]
        rank_part = RANK_TO_FILENAME[rank]
        suit_part = SUIT_TO_FILENAME[suit]
        return f"ll_{rank_part}_{suit_part}"

    def _asset_path(self, card: str) -> Path:
        rank = card[:-1]
        suit = card[-1]
        rank_part = RANK_TO_FILENAME[rank]
        suit_part = SUIT_TO_FILENAME[suit]
        return ASSETS_DIR / f"{rank_part}_of_{suit_part}.png"
