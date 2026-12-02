from datetime import date
from unittest import TestCase
from unittest.mock import patch

from recovery_trader.domain import market
from recovery_trader.ui import app


class DailyBarCacheTests(TestCase):
    def test_cache_survives_class_replacement_and_rebuilds_bars(self) -> None:
        start = date(2026, 1, 1)
        end = date(2026, 1, 3)
        args = (("TEST", "EMPTY"), start, end, "bar-cache-regression")
        full = (start, 10.0, 11.0, 9.0, 10.5, 123.0, 4, 10.2)
        partial = (date(2026, 1, 2), 10.5, 12.0, 10.0, 11.5)
        stale_bars = {"TEST": [market.DailyBar(*full), market.DailyBar(*partial)], "EMPTY": []}

        class ReloadedDailyBar(market.DailyBar):
            pass

        app._load_daily_bar_rows.clear(*args)
        self.addCleanup(app._load_daily_bar_rows.clear, *args)
        with patch.object(market, "DailyBar", ReloadedDailyBar), patch.object(app, "client") as client:
            fetch = client.return_value.daily_bars_for_symbols
            fetch.return_value = stale_bars
            first = app.load_daily_bars(*args)
            self.assertEqual(first["TEST"], [ReloadedDailyBar(*full), ReloadedDailyBar(*partial)])
            first["TEST"].clear()

            second = app.load_daily_bars(*args)
            self.assertEqual(second, {
                "TEST": [ReloadedDailyBar(*full), ReloadedDailyBar(*partial)],
                "EMPTY": [],
            })
            fetch.assert_called_once_with(args[0], start, end)
