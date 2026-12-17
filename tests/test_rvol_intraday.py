from datetime import date
import unittest

import pandas as pd

from recovery_trader.domain.market import DailyBar
from scripts.analyze_rvol_intraday import compare, contrasts, indicators, outcome


def bar(opening=100, close=100, high=100, volume=10):
    return DailyBar(date(2026, 1, 2), opening, high, min(opening, close), close, volume)


class RvolIntradayTests(unittest.TestCase):
    def test_preceding_twenty_and_unclipped_share(self):
        history = [bar(volume=1)] + [bar(volume=10)] * 10 + [bar(volume=20)] * 10
        self.assertEqual(indicators(history, bar(85, 90, volume=30)), (2, -50))
        self.assertEqual(indicators(history, bar(105, 90, 105, 15)), (1, 150))
        for invalid in (None, 0, float("nan")):
            self.assertEqual(indicators(history, bar(95, 90, volume=invalid)), (None, 50))
            self.assertIsNone(indicators(history + [bar(volume=invalid)], bar(95, 90))[0])
        self.assertIsNone(indicators(history[:19], bar(95, 90))[0])

    def test_exposure_ends_at_open_not_later_high(self):
        window = [bar(close=89, high=110), bar(95, 150, 160)] + [bar()] * 28
        trade = outcome(window, 105)
        self.assertTrue(trade["stopped"])
        self.assertAlmostEqual(trade["mfe_pct"], 10)
        self.assertIsNone(trade["hit"])
        window[1] = bar(115, 150, 160)
        self.assertAlmostEqual(outcome(window, 105)["mfe_pct"], 15)

    def test_flags_and_missing_volume(self):
        data = pd.DataFrame({"rvol": [1, 2, 1, 2, None], "share": [-5, 10, 50, 80, 70]})
        self.assertEqual([(list(a.index), list(b.index)) for _, a, b in contrasts(data)], [
            ([1, 3], [0, 2]), ([2, 3, 4], [0, 1]), ([3], [0]), ([3], [1]), ([3], [2]),
        ])

    def test_match_alignment_and_horizons(self):
        data = pd.DataFrame({
            "ticker": ["A", "B", "C", "D"], "period": "older", "signal_day": "2025-06-03",
            "sector": "Energy", "sector_risk": False, "excess_drop_vs_sector_pct": -4,
            "stock_drop_pct": [-6, -8, -8, -6], "recovered_prior_close_30_sessions": True,
            "hit": [5, 20, 21, 10], "exit_pct": [12, -1, -2, 9], "mfe_pct": 15,
            "stopped": False, "recovered_at_open": False,
            **{f"return_{h}_sessions_pct": 0 for h in (5, 10, 20, 30)},
        })
        result = compare(data.iloc[:2], data.iloc[2:])
        self.assertEqual(result["recent"]["pairs"], 0)
        older = result["older"]
        self.assertEqual(older["lift_20_pp"], 50)
        self.assertEqual(older["candidate"]["recovery_5_pct"], 50)
        self.assertEqual(older["control"]["recovery_30_pct"], 100)
        self.assertEqual(older["median_paired_exit_pp"], 2)
