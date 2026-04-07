# Lucky Lounge

Lucky Lounge is a Discord casino-style bot written in Python. It uses only fictional in-game credits and stores data locally with SQLite.

## Features

- Automatic user registration on first slash command
- Starting balance of 1000 credits
- Daily reward of 250 credits
- Balance lookup
- Coinflip betting game
- Blackjack game
- Slot machine game
- Leaderboard and player profile
- Local SQLite persistence

## Setup

1. Create a Discord bot in the Discord Developer Portal.
2. Copy `.env.example` to `.env`.
3. Set your bot token in `.env`.
4. Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

5. Run the bot:

```bash
python3 bot.py
```

## Commands

- `/balance`
- `/daily`
- `/coinflip side:<heads|tails> wager:<amount>`
- `/blackjack wager:<amount>`
- `/slots wager:<amount>`
- `/leaderboard`
- `/profile`
- `/help`

## Notes

- The bot uses only virtual credits.
- No real-money gambling, deposits, or withdrawals are supported.
- Global slash commands can take a short time to appear after the first startup.
