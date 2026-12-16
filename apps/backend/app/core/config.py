"""Application settings.

All configuration comes from environment variables / `.env` (never from the frontend).
`DEMO_MODE` in particular can only be changed by editing `.env` and restarting.
"""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parents[1]

# Hard ceilings that no setting can exceed (CLAUDE.md safety rules).
HARD_MAX_RISK_PER_TRADE_PCT = Decimal("2.0")
HARD_MAX_DAILY_LOSS_PCT = Decimal("5.0")
HARD_MAX_KELLY_FRACTION = Decimal("0.25")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── App ──────────────────────────────────────────
    APP_ENV: Literal["development", "test", "production"] = "development"
    DEMO_MODE: bool = True
    LOG_LEVEL: str = "INFO"
    SECRET_KEY: str = "change-me"
    ACCESS_TOKEN_TTL_MIN: int = 30
    REFRESH_TOKEN_TTL_DAYS: int = 7
    ALLOW_REGISTRATION: bool = True
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Origin of the bundled Android app (Capacitor WebView). Empty → the app cannot connect.
    MOBILE_APP_ORIGINS: str = "https://localhost,capacitor://localhost"
    DATA_DIR: Path = BACKEND_DIR / "data"

    # ── Database / Redis ─────────────────────────────
    # SQLite works out of the box; use Postgres in production.
    DATABASE_URL: str = ""
    REDIS_URL: str = ""  # empty → in-process event bus

    # ── Broker ───────────────────────────────────────
    BROKER: Literal["paper", "mt5", "binance", "bybit"] = "paper"
    PAPER_START_BALANCE: Decimal = Decimal("1000")
    PAPER_LEVERAGE: int = 100
    SIM_SPEED: float = 20.0  # simulated seconds per real second (paper market only)
    SIM_SEED: int = 42
    SYMBOLS: str = "EURUSD,GBPUSD,USDJPY,XAUUSD,BTCUSDT,ETHUSDT"
    # Prices for the paper broker: "sim" = synthetic simulator (offline, tests), "binance" = real Binance
    # spot prices over a direct WebSocket (no key; ADR-004: demo = virtual money + real prices).
    MARKET_DATA: Literal["sim", "binance"] = "sim"
    LIVE_SYMBOLS: str = "BTCUSDT,ETHUSDT,BNBUSDT,SOLUSDT,XRPUSDT"
    MARKET_STREAM_URL: str = ""  # empty = Binance's market-data-only stream host (override for tests)
    MARKET_API_URL: str = ""  # empty = Binance WebSocket API
    DEVICE_RUNTIME: bool = False  # set by app/device.py: the backend runs inside the phone app
    MT5_LOGIN: str = ""
    MT5_PASSWORD: str = ""
    MT5_SERVER: str = ""
    MT5_MAGIC: int = 270027
    BINANCE_API_KEY: str = ""
    BINANCE_API_SECRET: str = ""
    BINANCE_TESTNET: bool = True
    # ws = WebSocket API, stop-loss/take-profit held on the exchange (works on the phone too);
    # ccxt = the older REST adapter whose stops are watched by the app.
    BINANCE_ADAPTER: Literal["ws", "ccxt"] = "ws"
    BINANCE_WS_API_URL: str = ""  # empty = Binance (or its testnet); override for tests only
    BYBIT_API_KEY: str = ""
    BYBIT_API_SECRET: str = ""
    BYBIT_TESTNET: bool = True

    # ── Strategy / engine ────────────────────────────
    TRADING_TIMEFRAME: str = "15m"
    HIGHER_TIMEFRAME: str = "1h"
    MIN_CONFIDENCE: int = 60
    ENGINE_INTERVAL_SEC: float = 1.0
    WARMUP_SECONDS: int = 30  # read-only period after start (spec: 300 for real)

    # ── Risk ─────────────────────────────────────────
    RISK_PER_TRADE_PCT: Decimal = Decimal("1.0")
    SMALL_ACCOUNT_THRESHOLD_USD: Decimal = Decimal("50")
    SMALL_ACCOUNT_MAX_RISK_PCT: Decimal = Decimal("0.1")  # safety rule 4: $10 accounts risk 0.1%
    MAX_DAILY_LOSS_PCT: Decimal = Decimal("5.0")
    MAX_WEEKLY_LOSS_PCT: Decimal = Decimal("10.0")
    MAX_PORTFOLIO_RISK_PCT: Decimal = Decimal("3.0")
    MAX_OPEN_POSITIONS: int = 3
    MAX_TRADES_PER_DAY: int = 10
    MIN_RR_RATIO: Decimal = Decimal("1.5")
    MIN_FREE_MARGIN_PCT: Decimal = Decimal("20")
    MAX_SPREAD_MULTIPLIER: Decimal = Decimal("3")
    TRAILING_ATR_MULT: Decimal = Decimal("0.5")
    BREAKEVEN_AT_R: Decimal = Decimal("1.0")
    PARTIAL_CLOSE_AT_R: Decimal = Decimal("1.0")
    PARTIAL_CLOSE_FRACTION: Decimal = Decimal("0.5")
    LOSS_STREAK_HALVE: int = 3
    LOSS_STREAK_PAUSE: int = 5
    LOSS_STREAK_PAUSE_MIN: int = 60
    ALLOW_MARTINGALE: bool = False  # never enabled implicitly

    # ── Real-money floor ─────────────────────────────
    MIN_REAL_DEPOSIT_USD: Decimal = Decimal("10")
    REAL_MODE_2FA_WINDOW_MIN: int = 15

    # ── i18n ─────────────────────────────────────────
    DEFAULT_LANGUAGE: Literal["uz", "ru", "en"] = "uz"

    @field_validator("RISK_PER_TRADE_PCT")
    @classmethod
    def _cap_risk(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("RISK_PER_TRADE_PCT must be > 0")
        return min(v, HARD_MAX_RISK_PER_TRADE_PCT)

    @field_validator("MAX_DAILY_LOSS_PCT")
    @classmethod
    def _cap_daily(cls, v: Decimal) -> Decimal:
        return min(v, HARD_MAX_DAILY_LOSS_PCT)

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        self.DATA_DIR.mkdir(parents=True, exist_ok=True)
        return f"sqlite+aiosqlite:///{self.DATA_DIR / 'robot.db'}"

    @property
    def symbols(self) -> list[str]:
        live = (self.BROKER == "paper" and self.MARKET_DATA != "sim") or (
            self.BROKER == "binance" and self.BINANCE_ADAPTER == "ws"
        )
        raw = self.LIVE_SYMBOLS if live else self.SYMBOLS
        return [s.strip().upper() for s in raw.split(",") if s.strip()]

    @property
    def cors_origins(self) -> list[str]:
        raw = f"{self.CORS_ORIGINS},{self.MOBILE_APP_ORIGINS}"
        return list(dict.fromkeys(o.strip().rstrip("/") for o in raw.split(",") if o.strip()))

    def assert_production_safe(self) -> None:
        if self.SECRET_KEY in ("", "change-me") or len(self.SECRET_KEY) < 32:
            if self.APP_ENV == "production":
                raise RuntimeError("SECRET_KEY must be set (≥32 chars) in production")
            self.SECRET_KEY = _dev_secret(self.DATA_DIR)


def _dev_secret(data_dir: Path) -> str:
    """Development only: a random key persisted in DATA_DIR so tokens survive restarts."""
    import secrets

    data_dir.mkdir(parents=True, exist_ok=True)
    f = data_dir / ".secret_key"
    if f.exists():
        return f.read_text().strip()
    key = secrets.token_hex(32)
    f.write_text(key)
    f.chmod(0o600)
    return key


_settings_override: Settings | None = None


@lru_cache
def _load() -> Settings:
    return Settings()


def get_settings() -> Settings:
    return _settings_override or _load()


def override_settings(settings: Settings | None) -> None:
    """Used by tests to inject settings."""
    global _settings_override
    _settings_override = settings


__all__ = ["Field", "Settings", "get_settings", "override_settings"]
