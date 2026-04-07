from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Settings:
    discord_token: str
    command_prefix: str
    database_path: Path
    starting_balance: int
    daily_reward: int
    coinflip_payout_multiplier: float


def load_settings() -> Settings:
    project_root = Path(__file__).resolve().parent
    _load_env_file(project_root / ".env")

    discord_token = os.getenv("DISCORD_TOKEN", "").strip()
    if not discord_token:
        raise RuntimeError("DISCORD_TOKEN is required. Set it in .env or the environment.")

    database_path = Path(os.getenv("DATABASE_PATH", "./data/lucky_lounge.db")).expanduser()
    if not database_path.is_absolute():
        database_path = (project_root / database_path).resolve()

    return Settings(
        discord_token=discord_token,
        command_prefix=os.getenv("COMMAND_PREFIX", "!"),
        database_path=database_path,
        starting_balance=int(os.getenv("STARTING_BALANCE", "1000")),
        daily_reward=int(os.getenv("DAILY_REWARD", "250")),
        coinflip_payout_multiplier=float(os.getenv("COINFLIP_PAYOUT_MULTIPLIER", "1.9")),
    )
