"""
Runtime configuration, read from the environment once per process.

Nothing here has a secret as its default: an unset `FINNHUB_API_KEY` means
the live screener falls back to yfinance quotes rather than silently
running with a placeholder key.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Loads a repo-root `.env` file into the process environment, if one exists,
# before `get_settings()` reads from it - lets a beginner following the
# README's "create a .env file" step just work, rather than needing to
# `export` each variable in their shell. A real environment variable already
# set always wins (`load_dotenv`'s default: it does not override existing
# keys), so this is a convenience layer, not a second source of truth.
load_dotenv()

#: Default browser origins allowed to call the API - the Vite dev server.
DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")

#: Matches the Vite dev server (any port) reached over a private/CGNAT
#: network - LAN (`192.168.x.x`, `10.x.x.x`), and the CGNAT range
#: (`100.64.0.0/10`, approximated here as any `100.x.x.x`) that Tailscale
#: and NordVPN Meshnet both hand out. Lets a phone on the same Meshnet/LAN
#: reach the API with `vite.config.ts`'s `server.host = '0.0.0.0'` without
#: hardcoding one machine's current IP into `CORS_ORIGINS`. Not used for
#: `allow_origins` directly - `CORSMiddleware`'s `allow_origin_regex`
#: matches per-origin at request time, unlike the exact-match origin list.
DEFAULT_CORS_ORIGIN_REGEX = (
    r"^https?://(192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|100\.\d{1,3}\.\d{1,3}\.\d{1,3}):\d+$"
)

#: The daily brief's per-strategy shortlist sections (cycle 03 step 4), in
#: order: the scorecard's top 3, long-only. `REGISTRY` ids.
DEFAULT_SHORTLIST_STRATEGIES = (
    "zscore_mean_reversion",
    "supertrend_psar",
    "bollinger_keltner_squeeze",
)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_optional_int(name: str, default: int | None) -> int | None:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_csv(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return tuple(part.strip() for part in raw.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    """Process-wide settings.

    Attributes:
        finnhub_api_key: Enables Finnhub real-time quotes on the live
            screener. Unset means yfinance-only.
        data_dir: Parquet cache directory.
        allow_downloads: Whether the API may hit a live data provider for an
            uncached ticker. Off in CI so a test run cannot depend on the
            network.
        cors_origins: Browser origins allowed to call the API.
        cors_origin_regex: Pattern matching additional allowed origins by
            shape rather than exact value - private-network/Meshnet IPs on
            any port, so a phone on the same LAN/Tailscale/NordVPN Meshnet
            can reach the API without hardcoding its current IP into
            `cors_origins`. `None` disables this (exact-match `cors_origins`
            only).
        universe_path: The ticker universe (`symbols` in a JSON file) the
            screener, scans and data sync use; refreshed monthly by
            `data.universe.UniverseManager`.
        screener_max_tickers: Hard cap on tickers scanned per screener call -
            a safety valve against an accidentally enormous watchlist, not a
            throttle. Loading is parallelized across `screener_max_workers`
            threads (see `api.deps.load_frames`), so this can comfortably
            cover a full multi-hundred-name watchlist without pinning a
            worker for minutes; raise it further only if your watchlist
            outgrows the default.
        screener_max_workers: Thread-pool size `load_frames` uses to fetch
            tickers concurrently. Bounds how many parquet reads / yfinance
            requests are in flight at once - both the parallelism and the
            de facto rate limit against the data provider.
        screener_min_avg_volume: Tickers whose trailing average volume
            (see `screener_volume_lookback`) falls below this are skipped
            as `VOLUME_FILTER_FAILED` rather than scanned - an illiquid
            name's setup is not tradable at any real size.
        screener_volume_lookback: Trailing bar count `screener_min_avg_volume`
            is averaged over.
        screener_stale_after_days: Skip a ticker as `DATA_STALE` if its most
            recent bar is more than this many days old. `None` (the default)
            disables the check - a lagging local parquet sync should not
            silently empty the screener for every name in the watchlist.
        ws_poll_seconds: Interval between WebSocket screener pushes.
        max_backtest_tickers: Cap on tickers per backtest request, for the
            same reason.
        journal_path: CSV file `journal.TradeJournal` reads/writes trade
            history to.
        telegram_bot_token: Bot token for the Telegram alert channel. Unset
            (with `telegram_chat_id`) means Telegram alerts are disabled.
        telegram_chat_id: Destination chat id for Telegram alerts.
        discord_webhook_url: Discord incoming-webhook URL. Unset means
            Discord alerts are disabled.
        generic_webhook_url: Arbitrary HTTP endpoint alerts are POSTed to as
            flat JSON. Unset means the generic webhook channel is disabled.
        alert_config_path: JSON file the Alert Channel Configuration UI
            reads/writes via `PUT /api/v1/alerts/config` - see
            `alerts.config_store`. A field saved here overrides the
            matching `telegram_*`/`discord_*`/`generic_webhook_url` value
            above without editing `.env` or restarting the process.
        alpaca_api_key: Alpaca paper-trading API key. Unset means the
            execution endpoints return 503 rather than silently no-opping.
        alpaca_api_secret: Alpaca paper-trading API secret.
        execution_allow_extended_hours: Whether a new entry may go out in
            Alpaca's pre-market/after-hours session (still noisy/illiquid)
            or is blocked like a closed market. See `execution.guards.
            enforce_order_guards`.
        earnings_lockout_hours: Hours before/after a scheduled earnings
            release or stock split during which new entries are blocked.
            See `execution.guards.EarningsLockoutGuard`.
        fx_cost_pct: Broker currency-conversion fee per conversion, as a
            fraction of notional (0.15% at Trading 212).
        fx_conversions_per_round_trip: How many GBP<->USD conversions a
            round trip incurs. `0` (the default) means a USD balance, so no
            FX cost; `2` converts in and out on every trade.
        scheduler_enabled: Whether app startup runs the in-process
            APScheduler jobs (universe refresh, 07:30 UK data sync, 08:00 UK
            daily brief). Off under tests and for a one-off `uvicorn` run.
        shortlist_strategies: Strategy ids that get a shortlist section in
            the daily brief, in display order (`SHORTLIST_STRATEGIES`,
            comma-separated).
        scorecard_path: The scorecard JSON (`scripts/run_scorecard.py`)
            whose test-period line heads each shortlist section.
        momentum_sleeve_pct: Share of paper account equity the momentum
            sleeve (`execution.momentum_sleeve`) holds, split equally across
            its names (`MOMENTUM_SLEEVE_PCT`, default 0.50 since 2026-11-29).

    Secret fields (API keys, tokens, webhook URLs) are `repr=False`, so
    logging or printing a `Settings` never shows them; reading the attribute
    still returns the real value.
    """

    finnhub_api_key: str | None = field(default=None, repr=False)
    data_dir: Path = Path("data/raw")
    allow_downloads: bool = True
    cors_origins: tuple[str, ...] = field(default=DEFAULT_CORS_ORIGINS)
    cors_origin_regex: str | None = DEFAULT_CORS_ORIGIN_REGEX
    universe_path: Path = Path("config/universe.json")
    screener_max_tickers: int = 750
    screener_max_workers: int = 16
    screener_min_avg_volume: float = 100_000.0
    screener_volume_lookback: int = 20
    screener_stale_after_days: int | None = None
    ws_poll_seconds: float = 15.0
    max_backtest_tickers: int = 10
    journal_path: Path = Path("data/trades_live.csv")
    telegram_bot_token: str | None = field(default=None, repr=False)
    telegram_chat_id: str | None = field(default=None, repr=False)
    discord_webhook_url: str | None = field(default=None, repr=False)
    generic_webhook_url: str | None = field(default=None, repr=False)
    alert_config_path: Path = Path("config/alerts_channels.json")
    alpaca_api_key: str | None = field(default=None, repr=False)
    alpaca_api_secret: str | None = field(default=None, repr=False)
    execution_allow_extended_hours: bool = False
    earnings_lockout_hours: int = 48
    fx_cost_pct: float = 0.0015
    fx_conversions_per_round_trip: int = 0
    scheduler_enabled: bool = True
    shortlist_strategies: tuple[str, ...] = DEFAULT_SHORTLIST_STRATEGIES
    scorecard_path: Path = Path("data/reports/scorecard.json")
    momentum_sleeve_pct: float = 0.50

    @property
    def has_finnhub(self) -> bool:
        return bool(self.finnhub_api_key)

    @property
    def has_alpaca(self) -> bool:
        return bool(self.alpaca_api_key and self.alpaca_api_secret)

    @property
    def universe_status_path(self) -> Path:
        """Outcome of the last universe sync attempt, for the weekly report."""
        return self.universe_path.with_name("universe_status.json")

    @property
    def momentum_state_path(self) -> Path:
        """The momentum sleeve's holdings, beside the swing executor's state
        (`data/reports/` for the default `data/raw` cache)."""
        return Path(self.data_dir).parent / "reports" / "momentum_sleeve.json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings. FastAPI depends on this, and tests override it via
    `app.dependency_overrides` rather than mutating the environment."""
    origins = os.environ.get("CORS_ORIGINS", "").strip()

    return Settings(
        finnhub_api_key=os.environ.get("FINNHUB_API_KEY") or None,
        data_dir=Path(os.environ.get("DATA_DIR", "data/raw")),
        allow_downloads=_env_bool("ALLOW_DOWNLOADS", True),
        cors_origins=(
            tuple(o.strip() for o in origins.split(",") if o.strip())
            if origins
            else DEFAULT_CORS_ORIGINS
        ),
        cors_origin_regex=os.environ.get("CORS_ORIGIN_REGEX", DEFAULT_CORS_ORIGIN_REGEX)
        or None,
        screener_max_tickers=_env_int("SCREENER_MAX_TICKERS", 750),
        screener_max_workers=_env_int("SCREENER_MAX_WORKERS", 16),
        screener_min_avg_volume=_env_float("SCREENER_MIN_AVG_VOLUME", 100_000.0),
        screener_volume_lookback=_env_int("SCREENER_VOLUME_LOOKBACK", 20),
        screener_stale_after_days=_env_optional_int("SCREENER_STALE_AFTER_DAYS", None),
        ws_poll_seconds=_env_float("WS_POLL_SECONDS", 15.0),
        max_backtest_tickers=_env_int("MAX_BACKTEST_TICKERS", 10),
        journal_path=Path(os.environ.get("JOURNAL_PATH", "data/trades_live.csv")),
        telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN") or None,
        telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID") or None,
        discord_webhook_url=os.environ.get("DISCORD_WEBHOOK_URL") or None,
        generic_webhook_url=os.environ.get("GENERIC_WEBHOOK_URL") or None,
        alert_config_path=Path(
            os.environ.get("ALERT_CONFIG_PATH", "config/alerts_channels.json")
        ),
        alpaca_api_key=os.environ.get("ALPACA_API_KEY") or None,
        # ALPACA_SECRET_KEY is Alpaca's own name for it (and the Hermes bot's).
        alpaca_api_secret=os.environ.get("ALPACA_API_SECRET")
        or os.environ.get("ALPACA_SECRET_KEY")
        or None,
        execution_allow_extended_hours=_env_bool(
            "EXECUTION_ALLOW_EXTENDED_HOURS", False
        ),
        earnings_lockout_hours=_env_int("EARNINGS_LOCKOUT_HOURS", 48),
        fx_cost_pct=_env_float("FX_COST_PCT", 0.0015),
        fx_conversions_per_round_trip=_env_int("FX_CONVERSIONS_PER_ROUND_TRIP", 0),
        scheduler_enabled=_env_bool("SCHEDULER_ENABLED", True),
        shortlist_strategies=_env_csv(
            "SHORTLIST_STRATEGIES", DEFAULT_SHORTLIST_STRATEGIES
        ),
        scorecard_path=Path(
            os.environ.get("SCORECARD_PATH", "data/reports/scorecard.json")
        ),
        momentum_sleeve_pct=_env_float("MOMENTUM_SLEEVE_PCT", 0.50),
    )
