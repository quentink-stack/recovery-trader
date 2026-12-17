import unittest

import pandas as pd

from scripts.analyze_rvol_ranges import BANDS, populations, trend


class RvolRangeTests(unittest.TestCase):
    def test_inclusive_boundaries_and_nested_populations(self):
        data = pd.DataFrame({
            "rvol": [0.8, 1, 1.5, 2, 3, 5, None, 0],
            "share": [49, 50, -1, 120, 0, 100, 90, 0],
        })
        groups = dict(populations(data))
        self.assertEqual(tuple(groups["all"].band), BANDS)
        self.assertEqual(list(groups["intraday"].index), [1, 3, 5])
        self.assertEqual(list(groups["other"].index), [0, 2, 4])

    def test_adjusted_trend_uses_within_sector_doubling(self):
        # Sector A falls from 100% to 50%; B from 50% to zero.
        data = pd.DataFrame({
            "rvol": [1, 1, 2, 2, 4, 4, 8, 8],
            "hit": [1, 20, 15, None, 5, 21, 30, None],
            "sector": ["A"] * 4 + ["B"] * 4,
            "sector_risk": False, "stock_drop_pct": -6,
            "signal_day": ["2025-01-02", "2025-01-03"] * 4,
        })
        result = trend(data)
        self.assertAlmostEqual(result["pp_per_doubling"], -50)
        self.assertEqual(result["dates"], 2)
        with self.assertRaises(ValueError):
            trend(data.assign(rvol=1))
