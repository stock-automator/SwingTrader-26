#!/usr/bin/env python3
"""
Forward paper journal for earnings-day gap-ups
(docs/specs/earnings-gap-forward-spec.md). No orders are placed.

    python scripts/earnings_gap_forward.py [--day YYYY-MM-DD] [--no-send]

Run by cron after the US close. For the last finished session (New York
time) it:
1. fetches Alpaca split-adjusted daily bars for `config/universe.json` and
   the premarket 5-minute bars of the day and its 24 prior sessions, fresh
   (so a split can't mix bases), and adds missing days to
   `data/intraday/premarket_5m/`;
2. builds the frozen shortlist: premarket gap >= 3%, >= $5, ADV >= 1M,
   premarket volume >= 100k, RVOL >= 2x, and an 8-K item 2.02 whose day 0 is
   the session (EDGAR, as in the backtest), top 5 by RVOL;
3. fetches 5- and 1-minute bars for those names (stored), simulates the
   open-candle primary on 5-minute bars as in the backtest (judged) and the
   premarket breakout on 1-minute bars (stored, not compounded) on the
   journal's equity, and writes `data/reports/earnings_gap_forward.json`
   (one entry per session, replaced on a rerun);
4. sends the day to Telegram when anything was shortlisted, and a weekly
   summary on Fridays (skipped with `--no-send`). Any failed download stops
   the run before the journal is written, so a gap shows as a missing day.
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
    with_retry,
)
from backend.app.quant.intraday.forward import (  # noqa: E402
    completed_session,
    earnings_day,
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
#: Calendar days of daily bars before the day: 25+ sessions with holidays.
DAILY_DAYS = 45
#: Premarket sessions fetched fresh each run (the day and 20+ before it), so
#: a split between runs can't mix price or volume bases.
PM_WINDOW = 25

log = logging.getLogger("earnings_gap_forward")


def universe() -> list[str]:
    return json.loads((ROOT / "config" / "universe.json").read_text())["symbols"]


def daily_bars(
    symbols: list[str], start: pd.Timestamp, end: pd.Timestamp
) -> dict[str, pd.DataFrame]:
    from alpaca.data.timeframe import TimeFrame

    client = alpaca_client()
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


EMPTY_PM = pd.DataFrame(
    columns=["Open", "High", "Low", "Close", "Volume"],
    index=pd.DatetimeIndex([], tz=NY),
    dtype=float,
)


def premarket_window(days: list) -> dict[str, pd.DataFrame]:
    """Premarket 5-minute bars of every universe symbol on `days`, fetched
    in one go (same adjustment basis as today's daily bars)."""
    fetch, frames = pm_fetcher(), []
    syms = universe()
    for day in days:
        for i in range(0, len(syms), 800):
            frames.append(with_retry(lambda: fetch(syms[i:][:800], day)))
    frames = [f for f in frames if not f.empty]
    if not frames:
        sys.exit("no premarket bars returned: journal not written")
    raw = pd.concat(frames, ignore_index=True)
    raw = raw.rename(columns={c.lower(): c for c in EMPTY_PM.columns})
    raw = raw.set_index(pd.DatetimeIndex(pd.to_datetime(raw["timestamp"], utc=True)))
    raw = premarket_only(raw[["symbol"] + list(EMPTY_PM.columns)])
    return {str(s): g.drop(columns="symbol") for s, g in raw.groupby("symbol")}


def candidates(day, daily, syms, pm) -> pd.DataFrame:
    spy = daily["SPY"]
    spy_gap = float(spy["Open"][day] / spy["Close"].shift(1)[day] - 1)
    rows = []
    for sym in syms:
        d = daily.get(sym)
        if d is None or day not in d.index:
            continue
        d = d[d.index <= day]
        f = premarket_features(pm.get(sym, EMPTY_PM), d)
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
    """`member` = an earnings 8-K with `day` as day 0 (as in the backtest),
    checked only for names that pass every other shortlist rule."""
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
        earn = earnings_day(
            client.filings(cik, since=str(prev_day.date())), day, prev_day
        )
        c.loc[c["ticker"] == sym, "member"] = earn
    return c


def fetch_bars(day, tickers: list[str]) -> None:
    plan = {day.date(): tickers}
    limiter = RateLimiter(REQUESTS_PER_MIN)
    for minutes, staging, out in (
        (5, SL_STAGING, SL_BARS),
        (1, BARS_1M_STAGING, BARS_1M),
    ):
        stats = download_dates(regular_fetcher(minutes), plan, staging, limiter=limiter)
        if stats["failed"]:
            sys.exit(
                f"{minutes}-minute bars for {day.date()} failed: journal not written"
            )
        consolidate(staging, out)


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
    latest = now - pd.Timedelta(minutes=20)
    target = pd.Timestamp(args.day, tz=NY) if args.day else latest
    end = min(target + pd.Timedelta(days=1), latest)
    daily = daily_bars(
        sorted(set(syms) | {"SPY"}), target - pd.Timedelta(days=DAILY_DAYS), end
    )
    sessions = daily["SPY"].index
    day = pd.Timestamp(args.day) if args.day else completed_session(sessions, now)
    if day not in sessions:
        sys.exit(f"{day.date()} is not a session in the Alpaca daily bars")
    prev_day = sessions[sessions < day][-1]
    recent = [d.date() for d in sessions[sessions <= day][-PM_WINDOW:]]
    pm = premarket_window(recent)
    # Keep a copy in the shared premarket store (only missing days are fetched).
    stats = download_dates(
        pm_fetcher(),
        {d: syms for d in recent},
        PM_STAGING,
        chunk=800,
        limiter=RateLimiter(REQUESTS_PER_MIN),
        session=premarket_only,
    )
    if stats["failed"]:
        log.warning("premarket store not updated for %d days", stats["failed"])
    else:
        consolidate(PM_STAGING, PM)

    c = with_earnings(candidates(day, daily, syms, pm), day, prev_day)
    sl = shortlist(c, ShortlistParams())
    log.info("%s: %d candidates, %d earnings shortlist", day.date(), len(c), len(sl))
    trades: list[dict] = []
    breakout: list[dict] = []
    journal = json.loads(args.journal.read_text()) if args.journal.exists() else {}
    if len(sl):
        fetch_bars(day, sorted(sl["ticker"]))
        # Size off the equity before this day, so a rerun sizes the same.
        equity = update_journal(journal, str(day.date()), [], [])["days"][
            str(day.date())
        ]["equity_before"]
        one_day = pd.DatetimeIndex([day])
        setups = simulate_all(sl, {"p": grid()[PRIMARY]})["p"]
        log.info("open candle: %s", setups[["ticker", "status"]].to_dict("records"))
        trades = trade_rows(
            run_oc_portfolio(setups, one_day, start_equity=equity).trades
        )
        pmb = simulate_all(
            sl, {"p": pmb_grid()[PMB_PRIMARY]}, _pm_breakout, (BARS_1M,)
        )["p"]
        log.info("breakout: %s", pmb[["ticker", "status"]].to_dict("records"))
        breakout = trade_rows(
            run_oc_portfolio(pmb, one_day, start_equity=equity).trades
        )
    short = [
        {"ticker": r.ticker, "pm_gap": float(r.pm_gap), "pm_rvol": float(r.pm_rvol)}
        for r in sl.itertuples(index=False)
    ]
    journal = update_journal(journal, str(day.date()), short, trades, breakout)
    args.journal.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.journal.with_suffix(".tmp")
    tmp.write_text(json.dumps(journal, indent=2))
    tmp.rename(args.journal)  # atomic: a crash never leaves half a journal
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
