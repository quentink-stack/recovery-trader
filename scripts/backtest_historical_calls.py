"""Bounded read-only pilot: historical call bars with a stock-triggered exit."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import date, datetime, time, timedelta
import json
from math import isfinite
from pathlib import Path
from statistics import fmean, median
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from recovery_trader.domain.market import DailyBar
from recovery_trader.integrations.alpaca import AlpacaMarketData, DATA_URL
from recovery_trader.research.consistency import net_return_pct, simulate_exit
from scripts.analyze_event_return_z_score import digest

TICKERS = ("AAPL", "AMZN", "GOOGL", "META", "NVDA", "TSLA")
HAIRCUTS = (2, 5, 10)
NEW_YORK = ZoneInfo("America/New_York")
PAPER_URL = "https://paper-api.alpaca.markets"


class MarketReads:
    """Archive public market responses, never authentication headers."""

    def __init__(self, client: AlpacaMarketData | None, archive: dict | None = None):
        self.client = client
        self.archive = archive if archive is not None else {"equities_feed": client.equities_feed, "responses": {}}

    def get(self, host: str, path: str, params: dict) -> dict:
        url = f"{host}{path}?{urlencode(sorted(params.items()))}"
        responses = self.archive["responses"]
        if url not in responses:
            if self.client is None:
                raise ValueError(f"No archived response for {path}")
            request = Request(url, headers={
                "APCA-API-KEY-ID": self.client.api_key, "APCA-API-SECRET-KEY": self.client.api_secret,
                "Accept": "application/json",
            })
            with urlopen(request, timeout=20) as response:
                responses[url] = json.load(response)
        return responses[url]

    def raw_open(self, ticker: str, day: date) -> float | None:
        bars = self.get(DATA_URL, f"/v2/stocks/{ticker}/bars", {
            "timeframe": "1Day", "start": day.isoformat(),
            "end": (day + timedelta(days=1)).isoformat(), "adjustment": "raw",
            "feed": self.archive["equities_feed"], "limit": 10,
        }).get("bars") or []
        return next((bar["o"] for bar in bars if local_time(bar["t"]).date() == day), None)

    def contracts(self, ticker: str, day: date, spot: float) -> list[dict]:
        params = {
            "underlying_symbols": ticker, "status": "inactive", "type": "call",
            "expiration_date_gte": (day + timedelta(days=30)).isoformat(),
            "expiration_date_lte": (day + timedelta(days=45)).isoformat(),
            "strike_price_gte": f"{spot * .9:.3f}", "strike_price_lte": f"{spot * 1.1:.3f}",
            "limit": 100,
        }
        rows = []
        for _ in range(10):
            page = self.get(PAPER_URL, "/v2/options/contracts", params)
            rows.extend(page["option_contracts"])
            if not page.get("next_page_token"):
                return rows
            params["page_token"] = page["next_page_token"]
        raise ValueError("Contract lookup exceeded the pilot pagination bound.")

    def option_minutes(self, symbol: str, day: date, start: time, end: time, limit: int) -> list[dict]:
        params = {
            "symbols": symbol, "timeframe": "1Min", "sort": "asc", "limit": limit,
            "start": datetime.combine(day, start, NEW_YORK).isoformat(),
            "end": datetime.combine(day, end, NEW_YORK).isoformat(),
        }
        data = self.get(DATA_URL, "/v1beta1/options/bars", params)
        return (data.get("bars") or {}).get(symbol, [])

    def traded_on(self, symbols: list[str], day: date) -> set[str]:
        traded = set()
        symbols = sorted(set(symbols))
        for offset in range(0, len(symbols), 100):
            params = {
                "symbols": ",".join(symbols[offset:offset + 100]), "timeframe": "1Day",
                "start": datetime.combine(day, time.min, NEW_YORK).isoformat(),
                "end": datetime.combine(day + timedelta(days=1), time.min, NEW_YORK).isoformat(),
                "limit": 1000,
            }
            for _ in range(10):
                page = self.get(DATA_URL, "/v1beta1/options/bars", params)
                traded.update(symbol for symbol, rows in (page.get("bars") or {}).items()
                              if any(local_time(row["t"]).date() == day and row["v"] > 0 for row in rows))
                if not page.get("next_page_token"):
                    break
                params["page_token"] = page["next_page_token"]
            else:
                raise ValueError("Pre-entry bar lookup exceeded the pilot pagination bound.")
        return traded


def local_time(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp).astimezone(NEW_YORK)


def select_call(contracts: list[dict], ticker: str, entry: date, spot: float) -> dict | None:
    ranked = []
    for row in contracts:
        if (row["type"] != "call" or row["root_symbol"] != ticker
                or str(row.get("size")) != "100" or str(row.get("multiplier")) != "100"):
            continue
        dte = (date.fromisoformat(row["expiration_date"]) - entry).days
        strike = float(row["strike_price"])
        if 30 <= dte <= 45 and .9 * spot <= strike <= 1.1 * spot:
            ranked.append(((abs(dte - 37), dte, round(abs(strike - spot), 8), strike, row["symbol"]), row))
    return min(ranked, key=lambda item: item[0])[1] if ranked else None


def first_print(rows: list[dict], day: date, start: time, end: time) -> dict | None:
    valid = [
        bar for bar in rows
        if local_time(bar["t"]).date() == day and start <= local_time(bar["t"]).time() < end
        and isfinite(bar["o"]) and bar["o"] > 0 and bar["v"] > 0
    ]
    return min(valid, key=lambda bar: local_time(bar["t"])) if valid else None


def exit_session(window: list[DailyBar], prior_close: float, expiration: date) -> tuple[int, str]:
    stop = simulate_exit(window, prior_close, "trailing_close_10")
    cutoff = expiration - timedelta(days=5)
    cap = max(i for i, bar in enumerate(window) if bar.day <= cutoff)
    if stop.timing == "open" and stop.index <= cap:
        return stop.index, "stock_trailing_stop"
    return cap, "five_dte_cutoff" if cap < 29 or window[-1].day == cutoff else "session_30_cap"


def run_event(event: dict, history: list[DailyBar], data: MarketReads, *, prevalidate: bool = False) -> dict:
    ticker = event["ticker"]
    entry = date.fromisoformat(event["entry_day"])
    signal = date.fromisoformat(event["signal_day"])
    i = next(j for j, bar in enumerate(history) if bar.day == entry)
    window = history[i:i + 30]
    if i < 2 or (history[i - 2].day.isoformat(), history[i - 1].day) != (event["prior_day"], signal):
        raise ValueError("Saved signal, reference, and next-session entry are not aligned.")
    prior = history[i - 2].close
    if abs((history[i - 1].close / prior - 1) * 100 - float(event["stock_drop_pct"])) > 1e-8:
        raise ValueError("Saved drop disagrees with the stock bars.")
    result = {key: event[key] for key in ("ticker", "period", "signal_day", "entry_day", "stock_drop_pct")}
    spot = data.raw_open(ticker, entry)
    if spot is None or not isfinite(spot) or spot <= 0:
        return {**result, "status": "missing_raw_stock_open"}
    result["raw_stock_entry_open"] = spot
    contracts = data.contracts(ticker, entry, spot)
    if prevalidate:
        traded = data.traded_on([row["symbol"] for row in contracts], signal)
        contracts = [row for row in contracts if row["symbol"] in traded]
    call = select_call(contracts, ticker, entry, spot)
    if call is None:
        return {**result, "status": "no_eligible_call"}
    symbol, expiration = call["symbol"], date.fromisoformat(call["expiration_date"])
    result.update(contract=symbol, expiration=expiration.isoformat(), entry_dte=(expiration - entry).days,
                  strike=float(call["strike_price"]))
    if not prevalidate and first_print(data.option_minutes(symbol, signal, time(9, 30), time(16), 1),
                   signal, time(9, 30), time(16)) is None:
        return {**result, "status": "no_signal_day_print"}
    start, end = time(9, 35), time(9, 45)
    buy = first_print(data.option_minutes(symbol, entry, start, end, 20), entry, start, end)
    if buy is None:
        return {**result, "status": "missing_entry_print"}
    exit_index, reason = exit_session(window, prior, expiration)
    exit_day = window[exit_index].day
    result.update(exit_day=exit_day.isoformat(), exit_reason=reason, entry_minute=buy["t"],
                  entry_trade_price=buy["o"], sessions_to_exit=exit_index + 1)
    sell = first_print(data.option_minutes(symbol, exit_day, start, end, 20), exit_day, start, end)
    if sell is None:
        return {**result, "status": "unresolved_exit"}
    end_index = exit_index - (reason == "stock_trailing_stop")
    result.update(
        status="complete", exit_minute=sell["t"], exit_trade_price=sell["o"],
        recovered_stock_close=any(bar.close >= prior for bar in window[:end_index]),
        **{f"return_{pct}pct_each_side": net_return_pct(buy["o"], sell["o"], pct * 100) for pct in HAIRCUTS},
    )
    return result


def summarize(trades: list[dict]) -> dict:
    completed = [row for row in trades if row["status"] == "complete"]
    groups = {
        "all": completed,
        "stock_recovered": [row for row in completed if row["recovered_stock_close"]],
        "stock_did_not_recover": [row for row in completed if not row["recovered_stock_close"]],
    }
    summaries = {}
    for label, group in groups.items():
        result = {}
        for pct in HAIRCUTS:
            returns = [row[f"return_{pct}pct_each_side"] for row in group]
            result[str(pct)] = {
                "n": len(returns), "wins": sum(value > 0 for value in returns),
                "mean_return_pct": fmean(returns) if returns else None,
                "median_return_pct": median(returns) if returns else None,
                "worst_return_pct": min(returns) if returns else None,
                "best_return_pct": max(returns) if returns else None,
            }
        summaries[label] = result
    return {
        "events": len(trades), "status_counts": dict(Counter(row["status"] for row in trades)),
        "complete_exit_reasons": dict(Counter(row["exit_reason"] for row in completed)),
        "median_entry_dte": median(row["entry_dte"] for row in completed) if completed else None,
        "median_sessions_to_exit": median(row["sessions_to_exit"] for row in completed) if completed else None,
        "groups_by_haircut_pct_each_side": summaries,
    }


def load_pilot(events_path: Path, bars_path: Path) -> tuple[list[dict], dict[str, list[DailyBar]]]:
    with events_path.open(newline="", encoding="utf-8") as source:
        rows = [row for row in csv.DictReader(source) if row["ticker"] in TICKERS]
    events = [
        min((row for row in rows if row["period"] == period and row["ticker"] == ticker),
            key=lambda row: row["signal_day"])
        for period in ("older", "recent") for ticker in TICKERS
    ]
    histories = {ticker: [] for ticker in TICKERS}
    with bars_path.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            if row["ticker"] in histories:
                values = [float(row[key]) for key in ("open", "high", "low", "close")]
                if any(not isfinite(value) or value <= 0 for value in values):
                    raise ValueError("Pilot stock history contains an invalid price.")
                histories[row["ticker"]].append(DailyBar(date.fromisoformat(row["day"]), *values))
    for history in histories.values():
        history.sort(key=lambda bar: bar.day)
        if len({bar.day for bar in history}) != len(history):
            raise ValueError("Duplicate pilot stock bars.")
    return events, histories


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("events", "stock_bars", "output"):
        parser.add_argument(name, type=Path)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--archive", type=Path, help="Replay a saved market_responses.json without credentials or network")
    sources.add_argument("--seed-archive", type=Path, help="Reuse saved responses and fetch missing responses")
    parser.add_argument("--prevalidate-contracts", action="store_true", help="Rank only contracts traded on the signal day")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Output already exists: {args.output}")
    if args.archive:
        with args.archive.open(encoding="utf-8") as source:
            data = MarketReads(None, json.load(source))
    elif args.seed_archive:
        with args.seed_archive.open(encoding="utf-8") as source:
            data = MarketReads(AlpacaMarketData.from_config(), json.load(source))
    else:
        data = MarketReads(AlpacaMarketData.from_config())
    events, histories = load_pilot(args.events, args.stock_bars)
    trades = []
    for event in events:
        row = run_event(event, histories[event["ticker"]], data, prevalidate=args.prevalidate_contracts)
        print(f'{row["period"]} {row["ticker"]} {row["entry_day"]}: {row["status"]}', flush=True)
        trades.append(row)
    report = summarize(trades)
    report["input_sha256"] = {path.name: digest(path) for path in (args.events, args.stock_bars)}
    report["unique_market_responses"] = len(data.archive["responses"])
    if args.prevalidate_contracts:
        report["contract_prevalidation"] = "positive signal-day daily volume before ranking"
    args.output.mkdir(parents=True, exist_ok=False)
    for filename, contents in (
        ("summary.json", report), ("trades.json", trades), ("market_responses.json", data.archive),
    ):
        with (args.output / filename).open("x", encoding="utf-8") as target:
            json.dump(contents, target, indent=2, allow_nan=False)
            target.write("\n")


if __name__ == "__main__":
    main()
