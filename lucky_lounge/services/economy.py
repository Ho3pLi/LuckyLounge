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
CARD_RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
CARD_SUITS = ("S", "H", "D", "C")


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


@dataclass(frozen=True)
class BlackjackSession:
    wallet: Wallet
    wager: int
    player_cards: tuple[str, ...]
    dealer_cards: tuple[str, ...]
    deck: tuple[str, ...]


@dataclass(frozen=True)
class BlackjackResult:
    wallet: Wallet
    wager: int
    player_cards: tuple[str, ...]
    dealer_cards: tuple[str, ...]
    outcome: str
    payout: int
    player_total: int
    dealer_total: int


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

    def get_blackjack_session(self, discord_id: int, username: str) -> BlackjackSession | None:
        wallet = self.ensure_wallet(discord_id, username)
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT wager, player_cards, dealer_cards, deck
                FROM blackjack_sessions
                WHERE user_id = ?
                """,
                (wallet.user_id,),
            ).fetchone()

        if row is None:
            return None

        return BlackjackSession(
            wallet=wallet,
            wager=int(row["wager"]),
            player_cards=self._deserialize_cards(row["player_cards"]),
            dealer_cards=self._deserialize_cards(row["dealer_cards"]),
            deck=self._deserialize_cards(row["deck"]),
        )

    def start_blackjack(
        self,
        discord_id: int,
        username: str,
        wager: int,
    ) -> tuple[BlackjackSession | None, BlackjackResult | None]:
        if wager <= 0:
            raise UserInputError("error.invalid_wager")

        with self.database.connect() as connection:
            wallet = self._get_wallet_for_update(connection, discord_id, username)
            existing = connection.execute(
                "SELECT 1 FROM blackjack_sessions WHERE user_id = ?",
                (wallet.user_id,),
            ).fetchone()
            if existing is not None:
                raise UserInputError("error.blackjack_session_exists")
            if wallet.balance < wager:
                raise UserInputError("error.insufficient_credits")

            deck = self._build_shuffled_deck()
            player_cards = (deck.pop(), deck.pop())
            dealer_cards = (deck.pop(), deck.pop())
            balance_after_stake = wallet.balance - wager

            connection.execute(
                "UPDATE users SET username = ? WHERE id = ?",
                (username, wallet.user_id),
            )
            connection.execute(
                """
                UPDATE wallets
                SET balance = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (balance_after_stake, wallet.user_id),
            )
            self._insert_transaction(
                connection,
                user_id=wallet.user_id,
                entry_type="blackjack_stake",
                amount=-wager,
                balance_after=balance_after_stake,
                reason="blackjack:stake",
            )

            staked_wallet = Wallet(
                user_id=wallet.user_id,
                discord_id=wallet.discord_id,
                username=username,
                balance=balance_after_stake,
                last_daily_claim_at=wallet.last_daily_claim_at,
            )

            player_total = self.blackjack_hand_value(player_cards)
            dealer_total = self.blackjack_hand_value(dealer_cards)
            player_blackjack = len(player_cards) == 2 and player_total == 21
            dealer_blackjack = len(dealer_cards) == 2 and dealer_total == 21

            if player_blackjack or dealer_blackjack:
                if player_blackjack and dealer_blackjack:
                    outcome = "push"
                    payout = wager
                elif player_blackjack:
                    outcome = "blackjack"
                    payout = int(wager * 2.5)
                else:
                    outcome = "dealer_blackjack"
                    payout = 0

                result = self._finalize_blackjack(
                    connection,
                    wallet=staked_wallet,
                    wager=wager,
                    player_cards=player_cards,
                    dealer_cards=dealer_cards,
                    outcome=outcome,
                    payout=payout,
                )
                connection.commit()
                return None, result

            connection.execute(
                """
                INSERT INTO blackjack_sessions (user_id, wager, player_cards, dealer_cards, deck)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    wallet.user_id,
                    wager,
                    self._serialize_cards(player_cards),
                    self._serialize_cards(dealer_cards),
                    self._serialize_cards(deck),
                ),
            )
            connection.commit()
            return (
                BlackjackSession(
                    wallet=staked_wallet,
                    wager=wager,
                    player_cards=player_cards,
                    dealer_cards=dealer_cards,
                    deck=tuple(deck),
                ),
                None,
            )

    def hit_blackjack(
        self,
        discord_id: int,
        username: str,
    ) -> tuple[BlackjackSession | None, BlackjackResult | None]:
        with self.database.connect() as connection:
            session = self._get_blackjack_session_for_update(connection, discord_id, username)
            deck = list(session.deck)
            player_cards = tuple(list(session.player_cards) + [deck.pop()])
            player_total = self.blackjack_hand_value(player_cards)

            if player_total > 21:
                result = self._finalize_blackjack(
                    connection,
                    wallet=session.wallet,
                    wager=session.wager,
                    player_cards=player_cards,
                    dealer_cards=session.dealer_cards,
                    outcome="bust",
                    payout=0,
                )
                connection.commit()
                return None, result

            connection.execute(
                """
                UPDATE blackjack_sessions
                SET player_cards = ?, deck = ?
                WHERE user_id = ?
                """,
                (
                    self._serialize_cards(player_cards),
                    self._serialize_cards(deck),
                    session.wallet.user_id,
                ),
            )
            connection.commit()
            return (
                BlackjackSession(
                    wallet=session.wallet,
                    wager=session.wager,
                    player_cards=player_cards,
                    dealer_cards=session.dealer_cards,
                    deck=tuple(deck),
                ),
                None,
            )

    def stand_blackjack(self, discord_id: int, username: str) -> BlackjackResult:
        with self.database.connect() as connection:
            session = self._get_blackjack_session_for_update(connection, discord_id, username)
            dealer_cards = list(session.dealer_cards)
            deck = list(session.deck)

            while True:
                dealer_total = self.blackjack_hand_value(tuple(dealer_cards))
                if dealer_total >= 17:
                    break
                dealer_cards.append(deck.pop())

            player_total = self.blackjack_hand_value(session.player_cards)
            dealer_total = self.blackjack_hand_value(tuple(dealer_cards))

            if dealer_total > 21 or player_total > dealer_total:
                outcome = "win"
                payout = session.wager * 2
            elif dealer_total == player_total:
                outcome = "push"
                payout = session.wager
            else:
                outcome = "loss"
                payout = 0

            result = self._finalize_blackjack(
                connection,
                wallet=session.wallet,
                wager=session.wager,
                player_cards=session.player_cards,
                dealer_cards=tuple(dealer_cards),
                outcome=outcome,
                payout=payout,
            )
            connection.commit()
            return result

    def blackjack_hand_value(self, cards: tuple[str, ...]) -> int:
        total = 0
        aces = 0
        for card in cards:
            rank = card[:-1]
            if rank == "A":
                total += 11
                aces += 1
            elif rank in {"J", "Q", "K"}:
                total += 10
            else:
                total += int(rank)

        while total > 21 and aces:
            total -= 10
            aces -= 1

        return total

    def _slot_multiplier(self, symbols: tuple[str, str, str]) -> float:
        if symbols in SLOT_PAYOUTS:
            return float(SLOT_PAYOUTS[symbols])

        first, second, third = symbols
        if first == second or second == third or first == third:
            return 1.5
        if "seven" in symbols:
            return 1.2
        return 0.0

    def _build_shuffled_deck(self) -> list[str]:
        deck = [f"{rank}{suit}" for suit in CARD_SUITS for rank in CARD_RANKS]
        random.shuffle(deck)
        return deck

    def _serialize_cards(self, cards: list[str] | tuple[str, ...]) -> str:
        return ",".join(cards)

    def _deserialize_cards(self, serialized: str) -> tuple[str, ...]:
        if not serialized:
            return ()
        return tuple(part for part in serialized.split(",") if part)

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

    def _get_blackjack_session_for_update(
        self,
        connection: sqlite3.Connection,
        discord_id: int,
        username: str,
    ) -> BlackjackSession:
        wallet = self._get_wallet_for_update(connection, discord_id, username)
        row = connection.execute(
            """
            SELECT wager, player_cards, dealer_cards, deck
            FROM blackjack_sessions
            WHERE user_id = ?
            """,
            (wallet.user_id,),
        ).fetchone()
        if row is None:
            raise UserInputError("error.blackjack_no_session")

        return BlackjackSession(
            wallet=wallet,
            wager=int(row["wager"]),
            player_cards=self._deserialize_cards(row["player_cards"]),
            dealer_cards=self._deserialize_cards(row["dealer_cards"]),
            deck=self._deserialize_cards(row["deck"]),
        )

    def _finalize_blackjack(
        self,
        connection: sqlite3.Connection,
        *,
        wallet: Wallet,
        wager: int,
        player_cards: tuple[str, ...],
        dealer_cards: tuple[str, ...],
        outcome: str,
        payout: int,
    ) -> BlackjackResult:
        new_balance = wallet.balance + payout
        connection.execute(
            """
            UPDATE wallets
            SET balance = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (new_balance, wallet.user_id),
        )
        connection.execute(
            "DELETE FROM blackjack_sessions WHERE user_id = ?",
            (wallet.user_id,),
        )
        if payout > 0:
            self._insert_transaction(
                connection,
                user_id=wallet.user_id,
                entry_type=f"blackjack_{outcome}",
                amount=payout,
                balance_after=new_balance,
                reason=f"blackjack:{outcome}",
            )
        else:
            self._insert_transaction(
                connection,
                user_id=wallet.user_id,
                entry_type=f"blackjack_{outcome}",
                amount=0,
                balance_after=new_balance,
                reason=f"blackjack:{outcome}",
            )
        connection.execute(
            """
            INSERT INTO bets (user_id, game, wager, choice, outcome, payout)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                wallet.user_id,
                "blackjack",
                wager,
                self._serialize_cards(player_cards),
                f"{outcome}:{self._serialize_cards(dealer_cards)}",
                payout,
            ),
        )

        return BlackjackResult(
            wallet=Wallet(
                user_id=wallet.user_id,
                discord_id=wallet.discord_id,
                username=wallet.username,
                balance=new_balance,
                last_daily_claim_at=wallet.last_daily_claim_at,
            ),
            wager=wager,
            player_cards=player_cards,
            dealer_cards=dealer_cards,
            outcome=outcome,
            payout=payout,
            player_total=self.blackjack_hand_value(player_cards),
            dealer_total=self.blackjack_hand_value(dealer_cards),
        )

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
