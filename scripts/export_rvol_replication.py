"""Export the fixed earlier-history RVOL sample; quarantine invalid tickers."""

from argparse import Namespace
from datetime import date
from math import isfinite
from pathlib import Path

from recovery_trader.integrations.alpaca import AlpacaMarketData
from scripts.export_market_analysis import run_export


class CheckedStocks:
    def __init__(self, client, output):
        self.client = client
        self.equities_feed = client.equities_feed
        self.output = output

    def daily_bars_for_symbols(self, symbols, start, end):
        data = self.client.daily_bars_for_symbols(symbols, start, end)
        for ticker, history in data.items():
            for b in history:
                if not start <= b.day < end:
                    continue
                prices = (b.open, b.high, b.low, b.close)
                if (not all(isfinite(p) and p > 0 for p in prices)
                        or b.low > min(b.open, b.close) or b.high < max(b.open, b.close)):
                    if ticker == "SPY":
                        raise ValueError("Invalid SPY bar")
                    with (self.output / "excluded.csv").open("a", encoding="utf-8") as log:
                        log.write(f"{ticker},{b.day},{b.open},{b.high},{b.low},{b.close}\n")
                    data[ticker] = []
                    break
        return data


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    client = AlpacaMarketData.from_config()
    if client.equities_feed != "iex":
        raise ValueError("Expected the IEX feed.")
    run_export(Namespace(universe=Path("data/sp500.csv"), output=output, tickers=None,
                         per_sector=None, min_drop=5.0, days=1096, as_of=date(2024, 7, 1)),
               CheckedStocks(client, output))
