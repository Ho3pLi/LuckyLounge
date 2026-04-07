from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from config import Settings
from lucky_lounge.database import Database


DAILY_COOLDOWN = timedelta(hours=24)
COINFLIP_SIDES = {"testa": "heads", "croce": "tails", "heads": "heads", "tails": "tails"}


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
            raise ValueError("Scegli `testa` oppure `croce`.")
        if wager <= 0:
            raise ValueError("La puntata deve essere maggiore di zero.")

        with self.database.connect() as connection:
            wallet = self._get_wallet_for_update(connection, discord_id, username)
            if wallet.balance < wager:
                raise ValueError("Non hai abbastanza crediti per questa puntata.")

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
