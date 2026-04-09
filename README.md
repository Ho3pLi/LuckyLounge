# Lucky Lounge — Discord Casino Bot

**Italian**

Lucky Lounge è un bot Discord in Python con economia virtuale locale, minigiochi da casinò e persistenza SQLite. Include comandi slash per saldo, reward giornaliera, classifica, profilo giocatore e giochi come **coinflip**, **blackjack** e **slots**. I dati vengono salvati localmente nel file database configurato tramite `.env` (default: `data/lucky_lounge.db`).

**English**

Lucky Lounge is a Python Discord bot with a local virtual economy, casino-style minigames, and SQLite persistence. It includes slash commands for balance, daily rewards, leaderboard, player profile, and games such as **coinflip**, **blackjack**, and **slots**. Data is stored locally in the database file configured through `.env` (default: `data/lucky_lounge.db`).


## Badges

[![GPLv3 License](https://img.shields.io/badge/License-GPL%20v3-yellow.svg)](https://opensource.org/licenses/)

![GitHub last commit](https://img.shields.io/github/last-commit/Ho3pLi/LuckyLounge)

![GitHub repo size](https://img.shields.io/github/repo-size/Ho3pLi/LuckyLounge)


## Requirements

- Python 3.10+
- `discord.py`
- `Pillow`
- A Discord bot token from the Discord Developer Portal


## Installation & Usage

**Italian**

1. Crea un'applicazione bot nel Discord Developer Portal.
2. Copia `.env.example` in `.env`.
3. Imposta almeno `DISCORD_TOKEN` nel file `.env`.
4. Installa le dipendenze:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

5. Avvia il bot:

```bash
python3 bot.py
```

**English**

1. Create a bot application in the Discord Developer Portal.
2. Copy `.env.example` to `.env`.
3. Set at least `DISCORD_TOKEN` in the `.env` file.
4. Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

5. Start the bot:

```bash
python3 bot.py
```


## Configuration

The bot reads configuration from `.env`.

- `DISCORD_TOKEN`: Discord bot token
- `DATABASE_PATH`: SQLite database path
- `STARTING_BALANCE`: starting credits for new players
- `DAILY_REWARD`: daily reward amount
- `COINFLIP_PAYOUT_MULTIPLIER`: payout multiplier for coinflip wins


## Commands

- `/balance`
- `/daily`
- `/coinflip side:<heads|tails> wager:<amount>`
- `/blackjack wager:<amount>`
- `/slots wager:<amount>`
- `/leaderboard`
- `/profile`
- `/help`


## Useful Information

- The bot uses only fictional in-game credits.
- No real-money gambling, deposits, or withdrawals are supported.
- Player data is stored locally with SQLite.
- The bot includes English and Italian localization.
- Global slash commands may take a short time to appear after first startup.


## Support

Open an issue in this repository.


## License

[GPL v3](https://choosealicense.com/licenses/gpl-3.0/)


## Authors

- [@Ho3pLi](https://www.github.com/Ho3pLi)
