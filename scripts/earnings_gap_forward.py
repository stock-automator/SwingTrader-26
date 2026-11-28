#!/usr/bin/env python3
"""
Forward paper journal for earnings-day gap-ups
(docs/specs/earnings-gap-forward-spec.md). No orders are placed.

    python scripts/earnings_gap_forward.py [--day YYYY-MM-DD] [--no-send]

Run by cron after the US close. For the last finished session (New York
time) it:
1. fetches Alpaca split-adjusted daily bars for `config/universe.json`
   (in memory) and any missing premarket 5-minute days into
   `data/intraday/premarket_5m/` (stored, resumable);
2. builds the frozen shortlist: premarket gap >= 3%, >= $5, ADV >= 1M,
   premarket volume >= 100k, RVOL >= 2x, and an 8-K item 2.02 filed since
   the prior close (EDGAR), top 5 by RVOL;
3. fetches 5- and 1-minute bars for those names (stored), simulates the
   open-candle primary (judged) and the premarket breakout (logged only)
   on the journal's equity, and writes `data/reports/earnings_gap_forward.json`
   (one entry per session, replaced on a rerun);
4. sends the day to Telegram when anything was shortlisted, and a weekly
   summary on Fridays (skipped with `--no-send`).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pandas as pd  # noqa: E402
from open_candle import (  # noqa: E402
    BARS_1M,
    BARS_1M_STAGING,
    NY,
    PM,
    PM_STAGING,
    PMB_PRIMARY,
    PRIMARY,
    REQUESTS_PER_MIN,
    SL_BARS,
    SL_STAGING,
    _pm_breakout,
    alpaca_client,
    bars_request,
    grid,
    pm_fetcher,
    pmb_grid,
    regular_fetcher,
    simulate_all,
)

from backend.app.data.edgar import EdgarClient  # noqa: E402
from backend.app.quant.intraday.downloader import (  # noqa: E402
    RateLimiter,
    consolidate,
    download_dates,
)
from backend.app.quant.intraday.forward import (  # noqa: E402
    completed_session,
    earnings_before_open,
    format_day,
    update_journal,
    weekly_summary,
)
from backend.app.quant.intraday.open_candle import (  # noqa: E402
    ShortlistParams,
    run_oc_portfolio,
    shortlist,
)
from backend.app.quant.intraday.premarket import (  # noqa: E402
    premarket_features,
    premarket_only,
)

JOURNAL = ROOT / "data" / "reports" / "earnings_gap_forward.json"
EDGAR_CACHE = ROOT / "data" / "edgar"
#: Calendar days of daily bars: enough for 20 prior sessions plus holidays.
DAILY_DAYS = 45

log = logging.getLogger("earnings_gap_forward")


def universe() -> list[str]:
    return json.loads((ROOT / "config" / "universe.json").read_text())["symbols"]


def daily_bars(symbols: list[str], end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    from alpaca.data.timeframe import TimeFrame

    client = alpaca_client()
    start = end - pd.Timedelta(days=DAILY_DAYS)
    out: dict[str, pd.DataFrame] = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:][:100]
        df = bars_request(client, chunk, TimeFrame.Day, start, end)
        if df.empty:
            continue
        stamp = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(NY)
        df["date"] = stamp.dt.tz_localize(None).dt.normalize()
        for sym, g in df.groupby("symbol"):
            d = g.set_index("date")[["open", "high", "low", "close", "volume"]]
            d.columns = ["Open", "High", "Low", "Close", "Volume"]
            out[str(sym)] = d.astype(float).sort_index()
    return out


def candidates(day, daily, syms) -> pd.DataFrame:
    spy = daily["SPY"]
    spy_gap = float(spy["Open"][day] / spy["Close"].shift(1)[day] - 1)
    rows = []
    for sym in syms:
        d, path = daily.get(sym), PM / f"{sym}.parquet"
        if d is None or day not in d.index or not path.exists():
            continue
        d = d[d.index <= day]
        f = premarket_features(pd.read_parquet(path), d)
        adv20 = d["Volume"].shift(1).rolling(20).mean()
        row = f.loc[day].to_dict()
        row.update(
            date=day,
            ticker=sym,
            adv20=float(adv20[day]),
            daily_open=float(d["Open"][day]),
            spy_gap=spy_gap,
            member=True,
        )
        rows.append(row)
    return pd.DataFrame(rows)


def with_earnings(c: pd.DataFrame, day, prev_day) -> pd.DataFrame:
    """`member` = an earnings 8-K since the prior close, checked only for
    names that pass every other shortlist rule."""
    pre = shortlist(c, ShortlistParams(top_n=10_000))
    c = c.copy()
    c["member"] = False
    if pre.empty:
        return c
    client = EdgarClient(EDGAR_CACHE, refresh=True)
    ciks = client.company_tickers()
    for sym in pre["ticker"]:
        cik = ciks.get(sym)
        if cik is None:
            log.warning("%s: no CIK, treated as no earnings", sym)
            continue
        earn = earnings_before_open(
            client.filings(cik, since=str(prev_day.date())), day, prev_day
        )
        c.loc[c["ticker"] == sym, "member"] = earn
    return c


def fetch_bars(day, tickers: list[str]) -> None:
    plan = {day.date(): tickers}
    limiter = RateLimiter(REQUESTS_PER_MIN)
    download_dates(regular_fetcher(5), plan, SL_STAGING, limiter=limiter)
    consolidate(SL_STAGING, SL_BARS)
    download_dates(regular_fetcher(1), plan, BARS_1M_STAGING, limiter=limiter)
    consolidate(BARS_1M_STAGING, BARS_1M)


def trade_rows(t: pd.DataFrame) -> list[dict]:
    rows = []
    for r in t.itertuples(index=False):
        rows.append(
            {
                "ticker": r.ticker,
                "direction": r.direction,
                "entry_time": r.entry_time.strftime("%H:%M"),
                "exit_time": r.exit_time.strftime("%H:%M"),
                "entry": float(r.entry),
                "stop": float(r.stop),
                "exit": float(r.exit),
                "exit_reason": r.exit_reason,
                "r_multiple": float(r.r_multiple),
                "shares": int(r.shares),
                "pnl": float(r.pnl),
            }
        )
    return rows


def send(text: str) -> None:
    from backend.app.alerts.config_store import effective_channel_config
    from backend.app.alerts.dispatcher import TelegramAlertChannel
    from backend.app.config import get_settings

    config = effective_channel_config(get_settings())
    token, chat = config["telegram_bot_token"], config["telegram_chat_id"]
    if not (token and chat):
        log.info("Telegram not configured, not sent")
        return
    try:
        TelegramAlertChannel(token, chat).send_text(text)
    except Exception as exc:  # noqa: BLE001 - a failed send must not lose the journal
        log.warning("Telegram send failed: %s", str(exc).replace(token, "<token>"))


def run(args: argparse.Namespace) -> None:
    syms = universe()
    now = pd.Timestamp.now(tz=NY)
    # The free data plan refuses SIP bars from the last 15 minutes.
    daily = daily_bars(sorted(set(syms) | {"SPY"}), now - pd.Timedelta(minutes=20))
    sessions = daily["SPY"].index
    day = pd.Timestamp(args.day) if args.day else completed_session(sessions, now)
    if day not in sessions:
        sys.exit(f"{day.date()} is not a session in the Alpaca daily bars")
    prev_day = sessions[sessions < day][-1]
    recent = [d.date() for d in sessions[sessions <= day][-25:]]
    download_dates(
        pm_fetcher(),
        {d: syms for d in recent},
        PM_STAGING,
        chunk=800,
        limiter=RateLimiter(REQUESTS_PER_MIN),
        session=premarket_only,
    )
    consolidate(PM_STAGING, PM)

    c = with_earnings(candidates(day, daily, syms), day, prev_day)
    sl = shortlist(c, ShortlistParams())
    log.info("%s: %d candidates, %d earnings shortlist", day.date(), len(c), len(sl))
    trades = []
    if len(sl):
        fetch_bars(day, sorted(sl["ticker"]))
        setups = simulate_all(sl, {"p": grid()[PRIMARY]})["p"]
        log.info("open candle: %s", setups[["ticker", "status"]].to_dict("records"))
        before = json.loads(args.journal.read_text()) if args.journal.exists() else {}
        # Size off the equity before this day, so a rerun sizes the same.
        equity = update_journal(before, str(day.date()), [], [])["days"][
            str(day.date())
        ]["equity_before"]
        res = run_oc_portfolio(setups, pd.DatetimeIndex([day]), start_equity=equity)
        trades = trade_rows(res.trades)
        pmb = simulate_all(
            sl, {"p": pmb_grid()[PMB_PRIMARY]}, _pm_breakout, (BARS_1M,)
        )["p"]
        log.info(
            "breakout (logged only): %s", pmb[["ticker", "status"]].to_dict("records")
        )
    short = [
        {"ticker": r.ticker, "pm_gap": float(r.pm_gap), "pm_rvol": float(r.pm_rvol)}
        for r in sl.itertuples(index=False)
    ]
    journal = json.loads(args.journal.read_text()) if args.journal.exists() else {}
    journal = update_journal(journal, str(day.date()), short, trades)
    args.journal.parent.mkdir(parents=True, exist_ok=True)
    args.journal.write_text(json.dumps(journal, indent=2))
    text = format_day(str(day.date()), journal["days"][str(day.date())])
    print(text)
    if not args.no_send:
        if short:
            send(text)
        if day.weekday() == 4:
            send(weekly_summary(journal, day))


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--day", help="session to journal (default: last finished)")
    ap.add_argument("--no-send", action="store_true")
    ap.add_argument("--journal", type=Path, default=JOURNAL, help="for dry runs")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
