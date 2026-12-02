from datetime import date, timedelta
from unittest import TestCase

import pandas as pd

from recovery_trader.domain.market import DailyBar
from recovery_trader.research.market_features import build_market_features
from scripts.analyze_event_return_z_score import attach_z_scores, freeze_quartiles
from scripts.analyze_sector_relative_matched import HORIZONS, match_events


class EventReturnZScoreAnalysisTests(TestCase):
    def test_offline_z_score_matches_app_and_ignores_event_in_baseline(self):
        start = date(2025, 1, 1)
        prices = [100.0]
        for index in range(64):
            prices.append(prices[-1] * (1.008 if index % 2 == 0 else 0.995))
        prices.extend([prices[-1] * 0.9, prices[-1] * 1.05])
        bars = [
            DailyBar(start + timedelta(days=index), price, price, price, price)
            for index, price in enumerate(prices)
        ]
        app_event = build_market_features(bars, [], 5.0)
        self.assertIsNotNone(app_event)
        assert app_event is not None
        events = pd.DataFrame([{
            "ticker": "TEST", "signal_day": app_event.signal_day,
            "prior_day": app_event.prior_day,
            "stock_drop_pct": app_event.close_to_close_drop_pct,
        }])
        raw = pd.DataFrame([
            {"ticker": "TEST", "day": bar.day.isoformat(), "close": bar.close}
            for bar in reversed(bars)
        ])
        self.assertAlmostEqual(attach_z_scores(events, raw).z_score.iloc[0], app_event.event_return_z_score)
        self.assertTrue(attach_z_scores(events, raw.iloc[:62]).z_score.isna().all())
        flat = raw.copy()
        before = flat.day.lt(app_event.signal_day)
        flat.loc[before, "close"] = 100.0
        flat.loc[flat.day.eq(app_event.signal_day), "close"] = 90.0
        self.assertTrue(attach_z_scores(events, flat).z_score.isna().all())

    def test_quartiles_are_frozen_from_older_features(self):
        frame = pd.DataFrame({
            "period": ["older"] * 4 + ["recent"] * 2,
            "z_score": [-8., -6., -4., -2., -70., 100.],
            "excess_drop_vs_sector_pct": [-5.] * 6,
        })
        cohort, cutoffs = freeze_quartiles(frame)
        self.assertEqual(cutoffs, [-6.5, -5., -3.5])
        self.assertEqual(cohort.quartile.tolist(), ["Q1", "Q2", "Q3", "Q4", "Q1", "Q4"])

    def test_z_score_match_cannot_cross_sector_risk_strata(self):
        rows = [
            ("treatment", -8., -8., -8.),
            ("closer_wrong_flag", -3., -8., -7.),
            ("eligible", -4., -8.5, -8.),
        ]
        frame = pd.DataFrame([
            {
                "ticker": ticker, "period": "older", "sector": "Industrials",
                "signal_day": "2025-01-02", "stock_drop_pct": raw_drop,
                "excess_drop_vs_sector_pct": excess, "sector_risk": excess <= -7.35,
                "z_score": z_score, "recovered_prior_close_30_sessions": False,
                **{f"return_{horizon}_sessions_pct": 0. for horizon in HORIZONS},
            }
            for ticker, z_score, raw_drop, excess in rows
        ])
        pairs, counts = match_events(
            frame, treatment_column="z_score", treatment_cutoff=-6.,
            exact_match_columns=("sector_risk",),
        )
        self.assertEqual(counts["matched_pairs"], 1)
        self.assertEqual(pairs.control_ticker.tolist(), ["eligible"])
