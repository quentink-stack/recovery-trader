from datetime import date, timedelta
from unittest import TestCase

import pandas as pd

from scripts.analyze_pre_drop_sma_slope import assign_slope_quartiles, attach_sma_slopes


class PreDropSmaAnalysisTests(TestCase):
    def test_uses_saved_closes_before_signal_and_keeps_short_history_missing(self):
        start = date(2026, 1, 1)
        rows, events = [], []
        for ticker, count in (("FULL", 70), ("SHORT", 69)):
            prices = [100 + index for index in range(count)] + [80, 500]
            days = [(start + timedelta(days=index)).isoformat() for index in range(len(prices))]
            rows.extend(
                {"ticker": ticker, "day": day, "open": close, "high": close, "low": close, "close": close}
                for day, close in zip(days, prices)
            )
            events.append({
                "ticker": ticker, "prior_day": days[count - 1], "signal_day": days[count],
                "stock_drop_pct": (prices[count] / prices[count - 1] - 1) * 100,
            })

        result = attach_sma_slopes(pd.DataFrame(events), pd.DataFrame(rows[::-1])).set_index("ticker")

        self.assertAlmostEqual(result.at["FULL", "sma_slope_pct"], 20 / 124.5 * 100)
        self.assertTrue(pd.isna(result.at["SHORT", "sma_slope_pct"]))

    def test_older_cutoffs_apply_to_recent_and_top_band_includes_boundary(self):
        frame = pd.DataFrame({
            "period": ["older"] * 4 + ["recent"] * 3,
            "sma_slope_pct": [-4., 0., 4., 8., -90., 5., 100.],
            "excess_drop_vs_sector_pct": [-3.] * 7,
        })

        eligible, cutoffs = assign_slope_quartiles(frame)

        self.assertEqual(cutoffs, [-1., 2., 5.])
        self.assertEqual(eligible.sma_quartile.tolist(), ["Q1", "Q2", "Q3", "Q4", "Q1", "Q4", "Q4"])
        self.assertEqual(eligible.top_slope.tolist(), [False, False, False, True, False, True, True])
