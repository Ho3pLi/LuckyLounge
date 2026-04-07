from __future__ import annotations

from io import BytesIO
from pathlib import Path

import discord
from PIL import Image, ImageDraw, ImageFont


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

CARD_SIZE = (150, 218)
CARD_GAP = 26
PADDING_X = 34
PADDING_Y = 28
ROW_GAP = 68
BACKGROUND = (9, 71, 54, 255)
PANEL = (255, 255, 255, 20)
TEXT_MAIN = (246, 243, 236, 255)
TEXT_MUTED = (211, 222, 215, 255)
CARD_BACK = (103, 58, 183, 255)
CARD_BACK_BORDER = (235, 225, 255, 255)


def render_blackjack_file(
    *,
    player_cards: tuple[str, ...],
    dealer_cards: tuple[str, ...],
    hide_dealer_hole: bool,
    player_total: int,
    dealer_total_display: str,
) -> discord.File:
    font_title = _load_font(24, bold=True)
    font_value = _load_font(18, bold=False)

    max_cards = max(len(player_cards), len(dealer_cards))
    width = max(700, PADDING_X * 2 + CARD_SIZE[0] * max_cards + CARD_GAP * max(0, max_cards - 1))
    height = PADDING_Y * 2 + 32 + CARD_SIZE[1] * 2 + ROW_GAP + 40

    canvas = Image.new("RGBA", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((18, 18, width - 18, height - 18), radius=28, fill=PANEL)

    dealer_top = PADDING_Y + 34
    player_top = dealer_top + CARD_SIZE[1] + ROW_GAP
    left = PADDING_X

    draw.text((left, dealer_top - 30), f"Dealer · {dealer_total_display}", fill=TEXT_MAIN, font=font_title)
    draw.text((left, player_top - 30), f"Player · {player_total}", fill=TEXT_MAIN, font=font_title)

    _paste_hand(
        canvas,
        dealer_cards,
        x=left,
        y=dealer_top,
        hide_hole=hide_dealer_hole,
    )
    _paste_hand(
        canvas,
        player_cards,
        x=left,
        y=player_top,
        hide_hole=False,
    )

    output = BytesIO()
    canvas.save(output, format="PNG")
    output.seek(0)
    return discord.File(output, filename="blackjack_table.png")


def _paste_hand(
    canvas: Image.Image,
    cards: tuple[str, ...],
    *,
    x: int,
    y: int,
    hide_hole: bool,
) -> None:
    for index, card in enumerate(cards):
        card_x = x + index * (CARD_SIZE[0] + CARD_GAP)
        if hide_hole and index == 1:
            card_image = _render_card_back()
        else:
            card_image = _load_card(card)
        canvas.alpha_composite(card_image, (card_x, y))


def _load_card(card: str) -> Image.Image:
    rank = card[:-1]
    suit = card[-1]
    filename = f"{RANK_TO_FILENAME[rank]}_of_{SUIT_TO_FILENAME[suit]}.png"
    image = Image.open(ASSETS_DIR / filename).convert("RGBA")
    return image.resize(CARD_SIZE, Image.Resampling.LANCZOS)


def _render_card_back() -> Image.Image:
    image = Image.new("RGBA", CARD_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, CARD_SIZE[0] - 1, CARD_SIZE[1] - 1), radius=18, fill=CARD_BACK, outline=CARD_BACK_BORDER, width=4)
    draw.rounded_rectangle((18, 18, CARD_SIZE[0] - 19, CARD_SIZE[1] - 19), radius=14, outline=CARD_BACK_BORDER, width=3)
    draw.line((34, 36, CARD_SIZE[0] - 34, CARD_SIZE[1] - 36), fill=CARD_BACK_BORDER, width=3)
    draw.line((34, CARD_SIZE[1] - 36, CARD_SIZE[0] - 34, 36), fill=CARD_BACK_BORDER, width=3)
    font = _load_font(22, bold=True)
    bbox = draw.textbbox((0, 0), "LL", font=font)
    text_x = (CARD_SIZE[0] - (bbox[2] - bbox[0])) // 2
    text_y = (CARD_SIZE[1] - (bbox[3] - bbox[1])) // 2
    draw.text((text_x, text_y), "LL", fill=CARD_BACK_BORDER, font=font)
    return image


def _load_font(size: int, *, bold: bool) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()
