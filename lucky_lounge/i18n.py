from __future__ import annotations

from typing import Any

import discord
from discord import app_commands


TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "embed.error_title": "Action failed",
        "error.cooldown": "Command is on cooldown. Try again in {retry_after} seconds.",
        "error.unexpected": "An error occurred while running this command.",
        "error.invalid_side": "Choose `heads` or `tails`.",
        "error.invalid_wager": "Your wager must be greater than zero.",
        "error.insufficient_credits": "You do not have enough credits for that wager.",
        "cmd.balance.description": "Show your current credit balance.",
        "cmd.daily.description": "Claim your daily bonus.",
        "cmd.help.description": "Show the available commands.",
        "cmd.coinflip.description": "Bet on a coin flip.",
        "cmd.coinflip.param.side": "Choose heads or tails",
        "cmd.coinflip.param.wager": "Number of credits to wager",
        "cmd.slots.description": "Spin the slot machine.",
        "cmd.slots.param.wager": "Number of credits to wager",
        "choice.heads": "Heads",
        "choice.tails": "Tails",
        "balance.title": "Balance",
        "balance.description": "You currently have **{balance}** credits available.",
        "balance.wallet": "Wallet",
        "balance.daily_reward": "Daily Reward",
        "common.credits": "{amount} credits",
        "daily.unavailable_title": "Daily unavailable",
        "daily.unavailable_description": "You already claimed your daily reward. Try again in **{hours}h {minutes}m**.",
        "daily.reward": "Reward",
        "daily.claimed_title": "Daily claimed",
        "daily.claimed_description": "You received **{reward}** credits.",
        "daily.new_balance": "New balance",
        "daily.next_claim": "Next claim",
        "help.title": "Available commands",
        "help.description": "These are the main Lucky Lounge commands.",
        "help.balance": "Show your current balance.",
        "help.daily": "Claim your daily reward.",
        "help.coinflip": "Bet on `heads` or `tails` with a wager amount.",
        "help.slots": "Spin the slot machine with a wager amount.",
        "coinflip.title_win": "Coinflip won",
        "coinflip.title_loss": "Coinflip lost",
        "coinflip.description": "The coin landed on **{outcome}**.",
        "coinflip.choice": "Your choice",
        "coinflip.wager": "Wager",
        "coinflip.outcome": "Outcome",
        "coinflip.payout": "Payout",
        "coinflip.loss": "Loss",
        "coinflip.current_balance": "Current balance",
        "coinflip.heads": "heads",
        "coinflip.tails": "tails",
        "slots.title_win": "Slots won",
        "slots.title_loss": "Slots lost",
        "slots.description": "The reels stopped with **{symbols}**.",
        "slots.reels": "Reels",
        "slots.wager": "Wager",
        "slots.payout": "Payout",
        "slots.loss": "Loss",
        "slots.multiplier": "Multiplier",
        "slots.current_balance": "Current balance",
        "slots.payout_table": "Payout Table",
        "slots.payout_table_value": "777 = x10\nBell Bell Bell = x5\nGrape Grape Grape = x4\nCherry Cherry Cherry = x3\nAny pair = x1.5\nAny seven = x1.2",
    },
    "it": {
        "embed.error_title": "Operazione non riuscita",
        "error.cooldown": "Il comando è in cooldown. Riprova tra {retry_after} secondi.",
        "error.unexpected": "Si è verificato un errore durante l'esecuzione del comando.",
        "error.invalid_side": "Scegli `testa` oppure `croce`.",
        "error.invalid_wager": "La puntata deve essere maggiore di zero.",
        "error.insufficient_credits": "Non hai abbastanza crediti per questa puntata.",
        "cmd.balance.description": "Mostra il tuo saldo crediti attuale.",
        "cmd.daily.description": "Riscatta il tuo bonus giornaliero.",
        "cmd.help.description": "Mostra i comandi disponibili.",
        "cmd.coinflip.description": "Scommetti sul lancio di una moneta.",
        "cmd.coinflip.param.side": "Scegli testa o croce",
        "cmd.coinflip.param.wager": "Numero di crediti da puntare",
        "cmd.slots.description": "Gira la slot machine.",
        "cmd.slots.param.wager": "Numero di crediti da puntare",
        "choice.heads": "Testa",
        "choice.tails": "Croce",
        "balance.title": "Saldo",
        "balance.description": "Hai attualmente **{balance}** crediti disponibili.",
        "balance.wallet": "Portafoglio",
        "balance.daily_reward": "Ricompensa giornaliera",
        "common.credits": "{amount} crediti",
        "daily.unavailable_title": "Daily non disponibile",
        "daily.unavailable_description": "Hai già riscattato il bonus giornaliero. Riprova tra **{hours}h {minutes}m**.",
        "daily.reward": "Ricompensa",
        "daily.claimed_title": "Daily riscattato",
        "daily.claimed_description": "Hai ricevuto **{reward}** crediti.",
        "daily.new_balance": "Nuovo saldo",
        "daily.next_claim": "Prossimo riscatto",
        "help.title": "Comandi disponibili",
        "help.description": "Questi sono i principali comandi di Lucky Lounge.",
        "help.balance": "Mostra il tuo saldo attuale.",
        "help.daily": "Riscatta il tuo bonus giornaliero.",
        "help.coinflip": "Scommetti su `testa` o `croce` indicando una puntata.",
        "help.slots": "Gira la slot machine indicando una puntata.",
        "coinflip.title_win": "Coinflip vinto",
        "coinflip.title_loss": "Coinflip perso",
        "coinflip.description": "La moneta è atterrata su **{outcome}**.",
        "coinflip.choice": "La tua scelta",
        "coinflip.wager": "Puntata",
        "coinflip.outcome": "Esito",
        "coinflip.payout": "Vincita",
        "coinflip.loss": "Perdita",
        "coinflip.current_balance": "Saldo attuale",
        "coinflip.heads": "testa",
        "coinflip.tails": "croce",
        "slots.title_win": "Slots vinte",
        "slots.title_loss": "Slots perse",
        "slots.description": "I rulli si sono fermati su **{symbols}**.",
        "slots.reels": "Rulli",
        "slots.wager": "Puntata",
        "slots.payout": "Vincita",
        "slots.loss": "Perdita",
        "slots.multiplier": "Moltiplicatore",
        "slots.current_balance": "Saldo attuale",
        "slots.payout_table": "Tabella premi",
        "slots.payout_table_value": "777 = x10\nCampana Campana Campana = x5\nUva Uva Uva = x4\nCiliegia Ciliegia Ciliegia = x3\nQualsiasi coppia = x1.5\nQualsiasi sette = x1.2",
    },
}


def locale_code(locale: discord.Locale | str | None) -> str:
    if locale is None:
        return "en"
    return "it" if str(locale).lower().startswith("it") else "en"


def translate(locale: discord.Locale | str | None, key: str, **kwargs: Any) -> str:
    language = locale_code(locale)
    template = TRANSLATIONS.get(language, {}).get(key) or TRANSLATIONS["en"].get(key, key)
    return template.format(**kwargs)


def locale_key(default: str, key: str) -> app_commands.locale_str:
    return app_commands.locale_str(default, key=key)


class LuckyLoungeTranslator(app_commands.Translator):
    async def translate(
        self,
        string: app_commands.locale_str,
        locale: discord.Locale,
        context: app_commands.TranslationContextTypes,
    ) -> str | None:
        key = string.extras.get("key")
        if key is None:
            return None
        return translate(locale, key)
