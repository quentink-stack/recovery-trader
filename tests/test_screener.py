from datetime import date, timedelta
from unittest import TestCase

from recovery_trader.domain.market import DailyBar
from recovery_trader.domain.screener import WatchlistItem, latest_large_drop, pre_drop_sma_slope


class DropResearchTests(TestCase):
    def test_returns_first_close_on_or_after_calendar_checkpoints(self) -> None:
        bars = [
            DailyBar(date(2024, 1, 1), 100, 101, 99, 100),
            DailyBar(date(2024, 1, 2), 100, 100, 90, 90),
            DailyBar(date(2024, 1, 3), 92, 95, 91, 94),
            DailyBar(date(2024, 1, 9), 94, 96, 93, 95),
            DailyBar(date(2024, 2, 1), 96, 98, 95, 97),
        ]

        result = latest_large_drop(WatchlistItem("TEST", "Test Co."), bars, 5.0)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.signal_day, "2024-01-02")
        self.assertAlmostEqual(result.drop_pct, -10.0)
        self.assertEqual(result.prior_close, 100)
        self.assertEqual(result.signal_close, 90)
        self.assertEqual(result.entry_day, "2024-01-03")
        self.assertEqual(result.entry_open, 92)
        self.assertEqual(result.one_week_close, 95)
        self.assertEqual(result.thirty_day_close, 97)
        self.assertAlmostEqual(result.thirty_day_pct_change, 7.777777777777778)

    def test_leaves_unavailable_checkpoints_blank(self) -> None:
        bars = [
            DailyBar(date(2024, 1, 1), 100, 101, 99, 100),
            DailyBar(date(2024, 1, 2), 100, 100, 90, 90),
            DailyBar(date(2024, 1, 3), 92, 95, 91, 94),
        ]

        result = latest_large_drop(WatchlistItem("TEST", "Test Co."), bars, 5.0)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertIsNone(result.one_week_close)
        self.assertIsNone(result.thirty_day_close)
        self.assertIsNone(result.thirty_day_pct_change)


class PreDropSmaSlopeTests(TestCase):
    def test_uses_two_50_close_windows_20_observed_sessions_apart(self) -> None:
        start = date(2026, 1, 1)
        bars = [
            DailyBar(start + timedelta(days=2 * i), 100 + i, 100 + i, 100 + i, 100 + i)
            for i in range(72)
        ]
        signal_day = bars[70].day
        bars[70] = DailyBar(signal_day, 50, 50, 50, 50)
        slope = pre_drop_sma_slope(list(reversed(bars)), signal_day)

        self.assertIsNotNone(slope)
        assert slope is not None
        self.assertEqual((slope.earlier_day, slope.prior_day), (bars[49].day, bars[69].day))
        self.assertEqual((slope.earlier_sma, slope.prior_sma), (124.5, 144.5))
        self.assertAlmostEqual(slope.change_pct, 20 / 124.5 * 100)

    def test_drop_day_cannot_complete_a_short_baseline(self) -> None:
        start = date(2026, 1, 1)
        bars = [
            DailyBar(start + timedelta(days=i), 100, 100, 100, 100)
            for i in range(70)
        ]
        self.assertIsNone(pre_drop_sma_slope(bars, bars[-1].day))
