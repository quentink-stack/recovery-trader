from datetime import date, time, timedelta
from unittest import TestCase
from unittest.mock import patch

from recovery_trader.domain.market import DailyBar
from scripts.backtest_historical_calls import MarketReads, exit_session, first_print, select_call, summarize


class HistoricalCallBacktestTests(TestCase):
    def test_contract_selection_uses_atm_within_target_expiry_and_standard_size(self):
        entry = date(2025, 5, 19)

        def contract(symbol, dte, strike, **overrides):
            return {
                "symbol": symbol, "expiration_date": (entry + timedelta(days=dte)).isoformat(),
                "strike_price": str(strike), "size": "100", "multiplier": "100",
                "root_symbol": "TEST", "type": "call", **overrides,
            }

        options = [
            contract("far_expiry", 45, 100), contract("adjusted", 37, 100, root_symbol="TEST1"),
            contract("earlier", 36, 100), contract("higher", 37, 101),
            contract("lower", 37, 99),
        ]
        selected = select_call(options, "TEST", entry, 100)
        self.assertEqual(selected["symbol"], "lower")

    def test_uses_first_populated_minute_and_excludes_end_boundary_in_eastern_time(self):
        day = date(2025, 5, 19)
        bars = [{"t": f"2025-05-19T13:{minute}:00Z", "o": price, "v": volume}
                for minute, price, volume in [(45, 9, 1), (34, 8, 1), (35, 6, 0), (39, 4, 2), (36, 3, 1)]]
        selected = first_print(bars, day, time(9, 35), time(9, 45))
        self.assertEqual(selected["o"], 3)
        self.assertIsNone(first_print(bars[:3], day, time(9, 35), time(9, 45)))

    def test_stock_stop_fills_next_morning_but_does_not_override_expiry_cutoff(self):
        start = date(2025, 1, 1)
        prices = [105, 120, 100] + [100] * 27
        window = [
            DailyBar(start + timedelta(days=i), 100, max(close, 100), min(close, 100), close)
            for i, close in enumerate(prices)
        ]
        self.assertEqual(exit_session(window, 110, start + timedelta(days=35)), (3, "stock_trailing_stop"))
        self.assertEqual(exit_session(window, 110, start + timedelta(days=7)), (2, "five_dte_cutoff"))

    def test_unresolved_trades_are_visible_but_have_no_fabricated_returns(self):
        result = summarize([{"status": "unresolved_exit"}])
        self.assertEqual(result["status_counts"], {"unresolved_exit": 1})
        self.assertEqual(result["groups_by_haircut_pct_each_side"]["all"]["5"]["n"], 0)
        self.assertIsNone(result["groups_by_haircut_pct_each_side"]["all"]["5"]["median_return_pct"])

    def test_prevalidation_uses_positive_volume_on_signal_day_only_and_follows_pages(self):
        client = MarketReads(None, {"equities_feed": "iex", "responses": {}})
        pages = [
            {"bars": {"A": [{"t": "2025-05-19T04:00:00Z", "v": 10}]}, "next_page_token": "next"},
            {"bars": {
                "B": [{"t": "2025-05-20T04:00:00Z", "v": 10}],
                "C": [{"t": "2025-05-19T04:00:00Z", "v": 0}],
            }},
        ]
        with patch.object(client, "get", side_effect=pages) as get:
            self.assertEqual(client.traded_on(["A", "B", "C"], date(2025, 5, 19)), {"A"})
        self.assertEqual(get.call_count, 2)
