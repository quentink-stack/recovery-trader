"""Deterministic market features for reviewing a large-drop event."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import isfinite
from statistics import fmean, median, stdev

from recovery_trader.domain.market import DailyBar


EVENT_RETURN_Z_SCORE_SESSIONS = 60


@dataclass(frozen=True)
class MarketFeatures:
    """Compact, point-in-time features anchored to one qualifying drop."""

    prior_day: str
    signal_day: str
    entry_day: str
    minimum_drop_pct: float
    prior_close: float
    signal_open: float
    signal_close: float
    close_to_close_drop_pct: float
    spy_return_pct: float | None
    excess_drop_vs_spy_pct: float | None
    prior_daily_volatility_pct: float | None
    drop_volatility_multiple: float | None
    volatility_return_count: int
    prior_return_mean_pct: float | None
    prior_return_stdev_pct: float | None
    event_return_z_score: float | None
    z_score_return_count: int
    overnight_gap_pct: float
    intraday_return_pct: float
    sector_name: str | None = None
    sector_benchmark: str | None = None
    sector_return_pct: float | None = None
    excess_drop_vs_sector_pct: float | None = None
    rvol_20: float | None = None


def _signal_rvol_20(ordered: list[DailyBar], signal_index: int) -> float | None:
    """Use the signal and exactly 20 prior volumes from the same feed."""
    if signal_index < 20:
        return None
    volumes = [bar.volume for bar in ordered[signal_index - 20:signal_index + 1]]
    if any(v is None or not isfinite(v) or v <= 0 for v in volumes):
        return None
    ratio = volumes[-1] / median(volumes[:-1])
    return ratio if isfinite(ratio) else None


def build_market_features(
    bars: list[DailyBar],
    benchmark_bars: list[DailyBar],
    minimum_drop_pct: float,
    *,
    volatility_sessions: int = 20,
    z_score_sessions: int = EVENT_RETURN_Z_SCORE_SESSIONS,
    signal_start_day: date | None = None,
    sector_bars: list[DailyBar] | None = None,
    sector_name: str | None = None,
    sector_benchmark: str | None = None,
) -> MarketFeatures | None:
    """Build features for the latest actionable close-to-close drop.

    The signal must have a following session so the event timing matches the
    screener's day-1 close, day-2 signal close, and day-3 entry convention.
    Volatility uses only returns known through the session before the signal.
    """
    history = build_market_feature_history(
        bars,
        benchmark_bars,
        minimum_drop_pct,
        volatility_sessions=volatility_sessions,
        z_score_sessions=z_score_sessions,
        signal_start_day=signal_start_day,
        sector_bars=sector_bars,
        sector_name=sector_name,
        sector_benchmark=sector_benchmark,
    )
    return history[-1] if history else None


def build_market_feature_history(
    bars: list[DailyBar],
    benchmark_bars: list[DailyBar],
    minimum_drop_pct: float,
    *,
    volatility_sessions: int = 20,
    z_score_sessions: int = EVENT_RETURN_Z_SCORE_SESSIONS,
    signal_start_day: date | None = None,
    sector_bars: list[DailyBar] | None = None,
    sector_name: str | None = None,
    sector_benchmark: str | None = None,
) -> tuple[MarketFeatures, ...]:
    """Return every actionable qualifying event in chronological order."""
    if minimum_drop_pct <= 0:
        raise ValueError("Minimum drop percentage must be positive.")
    if volatility_sessions < 2:
        raise ValueError("Volatility sessions must be at least 2.")
    if z_score_sessions < 2:
        raise ValueError("Z-score sessions must be at least 2.")

    ordered = sorted(bars, key=lambda bar: bar.day)
    if len(ordered) < 3:
        return ()

    benchmark_by_day = {bar.day: bar for bar in benchmark_bars}
    sector_by_day = {bar.day: bar for bar in sector_bars or []}
    events: list[MarketFeatures] = []
    for signal_index in range(1, len(ordered) - 1):
        if signal_start_day is not None and ordered[signal_index].day < signal_start_day:
            continue
        drop_pct = _percent_return(ordered[signal_index - 1].close, ordered[signal_index].close)
        if drop_pct <= -minimum_drop_pct:
            events.append(
                _build_event_features(
                    ordered,
                    benchmark_by_day,
                    signal_index,
                    minimum_drop_pct,
                    volatility_sessions,
                    z_score_sessions,
                    sector_by_day,
                    sector_name,
                    sector_benchmark,
                )
            )
    return tuple(events)


def _build_event_features(
    ordered: list[DailyBar],
    benchmark_by_day: dict[date, DailyBar],
    signal_index: int,
    minimum_drop_pct: float,
    volatility_sessions: int,
    z_score_sessions: int,
    sector_by_day: dict[date, DailyBar],
    sector_name: str | None,
    sector_benchmark: str | None,
) -> MarketFeatures:
    prior_bar = ordered[signal_index - 1]
    signal_bar = ordered[signal_index]
    entry_bar = ordered[signal_index + 1]
    drop_pct = _percent_return(prior_bar.close, signal_bar.close)

    benchmark_prior = benchmark_by_day.get(prior_bar.day)
    benchmark_signal = benchmark_by_day.get(signal_bar.day)
    spy_return_pct = None
    excess_drop_vs_spy_pct = None
    if benchmark_prior is not None and benchmark_signal is not None:
        spy_return_pct = _percent_return(benchmark_prior.close, benchmark_signal.close)
        excess_drop_vs_spy_pct = drop_pct - spy_return_pct

    sector_prior = sector_by_day.get(prior_bar.day)
    sector_signal = sector_by_day.get(signal_bar.day)
    sector_return_pct = None
    excess_drop_vs_sector_pct = None
    if sector_prior is not None and sector_signal is not None:
        sector_return_pct = _percent_return(sector_prior.close, sector_signal.close)
        excess_drop_vs_sector_pct = drop_pct - sector_return_pct

    prior_daily_volatility_pct = None
    drop_volatility_multiple = None
    volatility_return_count = 0
    baseline = ordered[max(0, signal_index - volatility_sessions - 1) : signal_index]
    baseline_returns = [
        _percent_return(baseline[index - 1].close, baseline[index].close)
        for index in range(1, len(baseline))
    ]
    volatility_return_count = len(baseline_returns)
    if volatility_return_count == volatility_sessions:
        prior_daily_volatility_pct = stdev(baseline_returns)
        if prior_daily_volatility_pct > 0:
            drop_volatility_multiple = abs(drop_pct) / prior_daily_volatility_pct

    prior_return_mean_pct = None
    prior_return_stdev_pct = None
    event_return_z_score = None
    z_score_baseline = ordered[max(0, signal_index - z_score_sessions - 1) : signal_index]
    z_score_returns = [
        _percent_return(z_score_baseline[index - 1].close, z_score_baseline[index].close)
        for index in range(1, len(z_score_baseline))
    ]
    z_score_return_count = len(z_score_returns)
    if z_score_return_count == z_score_sessions:
        prior_return_mean_pct = fmean(z_score_returns)
        prior_return_stdev_pct = stdev(z_score_returns)
        if prior_return_stdev_pct > 0:
            event_return_z_score = (drop_pct - prior_return_mean_pct) / prior_return_stdev_pct

    return MarketFeatures(
        rvol_20=_signal_rvol_20(ordered, signal_index),
        prior_day=prior_bar.day.isoformat(),
        signal_day=signal_bar.day.isoformat(),
        entry_day=entry_bar.day.isoformat(),
        minimum_drop_pct=minimum_drop_pct,
        prior_close=prior_bar.close,
        signal_open=signal_bar.open,
        signal_close=signal_bar.close,
        close_to_close_drop_pct=drop_pct,
        spy_return_pct=spy_return_pct,
        excess_drop_vs_spy_pct=excess_drop_vs_spy_pct,
        prior_daily_volatility_pct=prior_daily_volatility_pct,
        drop_volatility_multiple=drop_volatility_multiple,
        volatility_return_count=volatility_return_count,
        prior_return_mean_pct=prior_return_mean_pct,
        prior_return_stdev_pct=prior_return_stdev_pct,
        event_return_z_score=event_return_z_score,
        z_score_return_count=z_score_return_count,
        overnight_gap_pct=_percent_return(prior_bar.close, signal_bar.open),
        intraday_return_pct=_percent_return(signal_bar.open, signal_bar.close),
        sector_name=sector_name,
        sector_benchmark=sector_benchmark,
        sector_return_pct=sector_return_pct,
        excess_drop_vs_sector_pct=excess_drop_vs_sector_pct,
    )


def _percent_return(start: float, end: float) -> float:
    if start <= 0:
        raise ValueError("Market prices must be positive.")
    return (end / start - 1) * 100
