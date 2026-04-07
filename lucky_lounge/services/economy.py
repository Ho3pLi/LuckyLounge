from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from config import Settings
from lucky_lounge.database import Database
from lucky_lounge.errors import UserInputError


DAILY_COOLDOWN = timedelta(hours=24)
COINFLIP_SIDES = {"heads": "heads", "tails": "tails"}
SLOT_SYMBOLS = ("cherry", "grape", "bell", "seven")
SLOT_WEIGHTS = (40, 30, 20, 10)
SLOT_PAYOUTS = {
    ("seven", "seven", "seven"): 10,
    ("bell", "bell", "bell"): 5,
    ("grape", "grape", "grape"): 4,
    ("cherry", "cherry", "cherry"): 3,
}


@dataclass(frozen=True)
class Wallet:
    user_id: int
    discord_id: int
    username: str
    balance: int
    last_daily_claim_at: datetime | None


@dataclass(frozen=True)
class DailyClaimResult:
    wallet: Wallet
    reward: int
    next_claim_at: datetime


@dataclass(frozen=True)
class CoinflipResult:
    wallet: Wallet
    wager: int
    player_choice: str
    outcome: str
    won: bool
    payout: int


@dataclass(frozen=True)
class SlotsResult:
    wallet: Wallet
    wager: int
    symbols: tuple[str, str, str]
    won: bool
    payout: int
    multiplier: float


@dataclass(frozen=True)
class LeaderboardEntry:
    rank: int
    discord_id: int
    username: str
    balance: int


@dataclass(frozen=True)
class ProfileStats:
    wallet: Wallet
    leaderboard_rank: int
    games_played: int
    wins: int
    losses: int
    total_wagered: int
    total_payout: int
    net_profit: int
    best_payout: int
    favorite_game: str | None


class EconomyService:
    def __init__(self, database: Database, settings: Settings) -> None:
        self.database = database
        self.settings = settings

    def ensure_wallet(self, discord_id: int, username: str) -> Wallet:
        with self.database.connect() as connection:
            user_row = connection.execute(
                """
                SELECT users.id, users.discord_id, users.username, users.last_daily_claim_at, wallets.balance
                FROM users
                JOIN wallets ON wallets.user_id = users.id
                WHERE users.discord_id = ?
                """,
                (discord_id,),
            ).fetchone()

            if user_row is None:
                user_id = self._create_user(connection, discord_id, username)
                balance = self.settings.starting_balance
                self._insert_transaction(
                    connection,
                    user_id=user_id,
                    entry_type="system",
                    amount=balance,
                    balance_after=balance,
                    reason="starting_balance",
                )
                connection.commit()
                return Wallet(
                    user_id=user_id,
                    discord_id=discord_id,
                    username=username,
                    balance=balance,
                    last_daily_claim_at=None,
                )

            if user_row["username"] != username:
                connection.execute(
                    "UPDATE users SET username = ? WHERE id = ?",
                    (username, user_row["id"]),
                )
                connection.commit()

            return self._wallet_from_row(user_row)

    def get_wallet(self, discord_id: int, username: str) -> Wallet:
        return self.ensure_wallet(discord_id, username)

    def get_leaderboard(self, limit: int = 10) -> list[LeaderboardEntry]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT users.discord_id, users.username, wallets.balance
                FROM users
                JOIN wallets ON wallets.user_id = users.id
                ORDER BY wallets.balance DESC, users.username COLLATE NOCASE ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            LeaderboardEntry(
                rank=index,
                discord_id=row["discord_id"],
                username=row["username"],
                balance=row["balance"],
            )
            for index, row in enumerate(rows, start=1)
        ]

    def get_profile(self, discord_id: int, username: str) -> ProfileStats:
        wallet = self.ensure_wallet(discord_id, username)

        with self.database.connect() as connection:
            stats_row = connection.execute(
                """
                SELECT
                    COUNT(*) AS games_played,
                    COALESCE(SUM(CASE WHEN payout > 0 THEN 1 ELSE 0 END), 0) AS wins,
                    COALESCE(SUM(CASE WHEN payout = 0 THEN 1 ELSE 0 END), 0) AS losses,
                    COALESCE(SUM(wager), 0) AS total_wagered,
                    COALESCE(SUM(payout), 0) AS total_payout,
                    COALESCE(MAX(payout), 0) AS best_payout
                FROM bets
                WHERE user_id = ?
                """,
                (wallet.user_id,),
            ).fetchone()

            favorite_row = connection.execute(
                """
                SELECT game, COUNT(*) AS plays
                FROM bets
                WHERE user_id = ?
                GROUP BY game
                ORDER BY plays DESC, game ASC
                LIMIT 1
                """,
                (wallet.user_id,),
            ).fetchone()

            rank_row = connection.execute(
                """
                SELECT COUNT(*) + 1 AS leaderboard_rank
                FROM wallets
                WHERE balance > ?
                """,
                (wallet.balance,),
            ).fetchone()

        total_wagered = int(stats_row["total_wagered"])
        total_payout = int(stats_row["total_payout"])

        return ProfileStats(
            wallet=wallet,
            leaderboard_rank=int(rank_row["leaderboard_rank"]),
            games_played=int(stats_row["games_played"]),
            wins=int(stats_row["wins"]),
            losses=int(stats_row["losses"]),
            total_wagered=total_wagered,
            total_payout=total_payout,
            net_profit=total_payout - total_wagered,
            best_payout=int(stats_row["best_payout"]),
            favorite_game=favorite_row["game"] if favorite_row else None,
        )

    def claim_daily(self, discord_id: int, username: str) -> DailyClaimResult:
        with self.database.connect() as connection:
            wallet = self._get_wallet_for_update(connection, discord_id, username)
            now = datetime.now(UTC)
            if wallet.last_daily_claim_at is not None:
                next_claim_at = wallet.last_daily_claim_at + DAILY_COOLDOWN
                if now < next_claim_at:
                    raise ValueError(next_claim_at.isoformat())
            else:
                next_claim_at = now + DAILY_COOLDOWN

            new_balance = wallet.balance + self.settings.daily_reward
            connection.execute(
                """
                UPDATE users
                SET username = ?, last_daily_claim_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (username, wallet.user_id),
            )
            connection.execute(
                """
                UPDATE wallets
                SET balance = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (new_balance, wallet.user_id),
            )
            self._insert_transaction(
                connection,
                user_id=wallet.user_id,
                entry_type="daily",
                amount=self.settings.daily_reward,
                balance_after=new_balance,
                reason="daily_reward",
            )
            connection.commit()

            return DailyClaimResult(
                wallet=Wallet(
                    user_id=wallet.user_id,
                    discord_id=wallet.discord_id,
                    username=username,
                    balance=new_balance,
                    last_daily_claim_at=now,
                ),
                reward=self.settings.daily_reward,
                next_claim_at=now + DAILY_COOLDOWN,
            )

    def play_coinflip(self, discord_id: int, username: str, choice: str, wager: int) -> CoinflipResult:
        normalized_choice = COINFLIP_SIDES.get(choice.lower())
        if normalized_choice is None:
            raise UserInputError("error.invalid_side")
        if wager <= 0:
            raise UserInputError("error.invalid_wager")

        with self.database.connect() as connection:
            wallet = self._get_wallet_for_update(connection, discord_id, username)
            if wallet.balance < wager:
                raise UserInputError("error.insufficient_credits")

            outcome = random.choice(("heads", "tails"))
            won = outcome == normalized_choice
            payout = int(wager * self.settings.coinflip_payout_multiplier) if won else 0
            delta = payout - wager
            new_balance = wallet.balance + delta

            connection.execute(
                """
                UPDATE users
                SET username = ?
                WHERE id = ?
                """,
                (username, wallet.user_id),
            )
            connection.execute(
                """
                UPDATE wallets
                SET balance = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (new_balance, wallet.user_id),
            )
            self._insert_transaction(
                connection,
                user_id=wallet.user_id,
                entry_type="coinflip_win" if won else "coinflip_loss",
                amount=delta,
                balance_after=new_balance,
                reason=f"coinflip:{normalized_choice}:{outcome}",
            )
            connection.execute(
                """
                INSERT INTO bets (user_id, game, wager, choice, outcome, payout)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (wallet.user_id, "coinflip", wager, normalized_choice, outcome, payout),
            )
            connection.commit()

            return CoinflipResult(
                wallet=Wallet(
                    user_id=wallet.user_id,
                    discord_id=wallet.discord_id,
                    username=username,
                    balance=new_balance,
                    last_daily_claim_at=wallet.last_daily_claim_at,
                ),
                wager=wager,
                player_choice=normalized_choice,
                outcome=outcome,
                won=won,
                payout=payout,
            )

    def play_slots(self, discord_id: int, username: str, wager: int) -> SlotsResult:
        if wager <= 0:
            raise UserInputError("error.invalid_wager")

        with self.database.connect() as connection:
            wallet = self._get_wallet_for_update(connection, discord_id, username)
            if wallet.balance < wager:
                raise UserInputError("error.insufficient_credits")

            symbols = tuple(random.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3))
            multiplier = self._slot_multiplier(symbols)
            payout = int(wager * multiplier)
            won = payout > 0
            delta = payout - wager
            new_balance = wallet.balance + delta

            connection.execute(
                """
                UPDATE users
                SET username = ?
                WHERE id = ?
                """,
                (username, wallet.user_id),
            )
            connection.execute(
                """
                UPDATE wallets
                SET balance = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (new_balance, wallet.user_id),
            )
            connection.execute(
                """
                INSERT INTO bets (user_id, game, wager, choice, outcome, payout)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (wallet.user_id, "slots", wager, "spin", ",".join(symbols), payout),
            )
            self._insert_transaction(
                connection,
                user_id=wallet.user_id,
                entry_type="slots_win" if won else "slots_loss",
                amount=delta,
                balance_after=new_balance,
                reason=f"slots:{','.join(symbols)}:{multiplier}",
            )
            connection.commit()

            return SlotsResult(
                wallet=Wallet(
                    user_id=wallet.user_id,
                    discord_id=wallet.discord_id,
                    username=username,
                    balance=new_balance,
                    last_daily_claim_at=wallet.last_daily_claim_at,
                ),
                wager=wager,
                symbols=symbols,
                won=won,
                payout=payout,
                multiplier=multiplier,
            )

    def _slot_multiplier(self, symbols: tuple[str, str, str]) -> float:
        if symbols in SLOT_PAYOUTS:
            return float(SLOT_PAYOUTS[symbols])

        first, second, third = symbols
        if first == second or second == third or first == third:
            return 1.5
        if "seven" in symbols:
            return 1.2
        return 0.0

    def _create_user(self, connection: sqlite3.Connection, discord_id: int, username: str) -> int:
        cursor = connection.execute(
            """
            INSERT INTO users (discord_id, username)
            VALUES (?, ?)
            """,
            (discord_id, username),
        )
        user_id = int(cursor.lastrowid)
        connection.execute(
            """
            INSERT INTO wallets (user_id, balance)
            VALUES (?, ?)
            """,
            (user_id, self.settings.starting_balance),
        )
        return user_id

    def _get_wallet_for_update(self, connection: sqlite3.Connection, discord_id: int, username: str) -> Wallet:
        connection.execute("BEGIN IMMEDIATE")
        wallet = connection.execute(
            """
            SELECT users.id, users.discord_id, users.username, users.last_daily_claim_at, wallets.balance
            FROM users
            JOIN wallets ON wallets.user_id = users.id
            WHERE users.discord_id = ?
            """,
            (discord_id,),
        ).fetchone()

        if wallet is None:
            user_id = self._create_user(connection, discord_id, username)
            balance = self.settings.starting_balance
            self._insert_transaction(
                connection,
                user_id=user_id,
                entry_type="system",
                amount=balance,
                balance_after=balance,
                reason="starting_balance",
            )
            wallet = connection.execute(
                """
                SELECT users.id, users.discord_id, users.username, users.last_daily_claim_at, wallets.balance
                FROM users
                JOIN wallets ON wallets.user_id = users.id
                WHERE users.id = ?
                """,
                (user_id,),
            ).fetchone()

        return self._wallet_from_row(wallet)

    def _insert_transaction(
        self,
        connection: sqlite3.Connection,
        *,
        user_id: int,
        entry_type: str,
        amount: int,
        balance_after: int,
        reason: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO transactions (user_id, type, amount, balance_after, reason)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, entry_type, amount, balance_after, reason),
        )

    def _wallet_from_row(self, row: sqlite3.Row) -> Wallet:
        last_daily_claim_at = row["last_daily_claim_at"]
        parsed_claim = None
        if last_daily_claim_at:
            parsed_claim = datetime.fromisoformat(last_daily_claim_at.replace(" ", "T")).replace(tzinfo=UTC)

        return Wallet(
            user_id=row["id"],
            discord_id=row["discord_id"],
            username=row["username"],
            balance=row["balance"],
            last_daily_claim_at=parsed_claim,
        )
