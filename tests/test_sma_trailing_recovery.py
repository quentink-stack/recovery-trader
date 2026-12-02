from datetime import date, timedelta
from unittest import TestCase

from recovery_trader.domain.market import DailyBar
from recovery_trader.research.consistency import net_return_pct
from scripts.analyze_sma_trailing_recovery import replay


def bars(first_sessions, *, remaining_close=100):
    prices = first_sessions + [(remaining_close, remaining_close)] * (30 - len(first_sessions))
    return [
        DailyBar(date(2026, 1, 5) + timedelta(days=day), opening,
                 max(opening, close), min(opening, close), close)
        for day, (opening, close) in enumerate(prices)
    ]


class TrailingRecoveryTests(TestCase):
    def test_recovery_first_and_exact_next_open_fill(self):
        window = bars([(100, 104), (104, 112), (112, 100), (98, 120)])
        result = replay(window, 110)
        self.assertTrue(result["stopped"])
        self.assertEqual(result["recovery_session"], 2)
        self.assertAlmostEqual(result["net_exit_pct"], net_return_pct(100, 98, 10))

    def test_exit_day_rebound_is_not_available_to_trade(self):
        window = bars([(100, 89), (85, 120)], remaining_close=120)
        result = replay(window, 110)
        self.assertTrue(result["stopped"])
        self.assertIsNone(result["recovery_session"])

    def test_no_stop_counts_last_close_and_fills_at_that_close(self):
        window = bars([(100, 100)] * 29 + [(100, 112)])
        result = replay(window, 110)
        self.assertFalse(result["stopped"])
        self.assertEqual(result["recovery_session"], 30)
        self.assertAlmostEqual(result["net_exit_pct"], net_return_pct(100, 112, 10))
