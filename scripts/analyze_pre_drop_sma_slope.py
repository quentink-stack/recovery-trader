"""Test the 20-session change in the 50-day SMA against dip recovery outcomes."""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from recovery_trader.domain.market import DailyBar
from recovery_trader.domain.screener import pre_drop_sma_slope
from recovery_trader.research.sector_benchmarks import EXTREME_SECTOR_EXCESS_CUTOFF_PP
from scripts.analyze_event_return_z_score import attach_z_scores, digest, freeze_quartiles
from scripts.analyze_sector_relative_matched import HORIZONS, match_events, summarize_pairs


def attach_sma_slopes(events: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    """Join both indicators, using the original widget calculator for SMA."""
    scored = attach_z_scores(events, bars)
    slopes = {}
    needed = set(scored.ticker)
    for ticker, history in bars[bars.ticker.isin(needed)].sort_values("day").groupby("ticker"):
        by_day = {row.day: index for index, row in enumerate(history.itertuples(index=False))}
        daily = [
            DailyBar(date.fromisoformat(row.day), row.open, row.high, row.low, row.close)
            for row in history.itertuples(index=False)
        ]
        for signal in scored.loc[scored.ticker.eq(ticker), "signal_day"]:
            index = by_day[signal]
            slope = pre_drop_sma_slope(daily[max(0, index - 70):index], daily[index].day)
            slopes[ticker, signal] = slope.change_pct if slope else np.nan
    return scored.assign(sma_slope_pct=[
        slopes[ticker, signal] for ticker, signal in zip(scored.ticker, scored.signal_day)
    ])


def assign_slope_quartiles(scored: pd.DataFrame) -> tuple[pd.DataFrame, list[float]]:
    eligible = scored[np.isfinite(scored.sma_slope_pct)].copy()
    older = eligible.loc[eligible.period.eq("older"), "sma_slope_pct"]
    if len(older) < 4 or not eligible.period.eq("recent").any():
        raise ValueError("Both periods need eligible events; older needs at least four.")
    cutoffs = older.quantile([0.25, 0.5, 0.75]).tolist()
    if len(set(cutoffs)) != 3:
        raise ValueError("Tied older cutoffs prevent four distinct SMA slope ranges.")
    eligible["sma_quartile"] = pd.cut(
        eligible.sma_slope_pct, [-np.inf, *cutoffs, np.inf],
        labels=["Q1", "Q2", "Q3", "Q4"], right=False,
    )
    eligible["top_slope"] = eligible.sma_quartile.eq("Q4")
    eligible["sector_risk"] = eligible.excess_drop_vs_sector_pct.le(EXTREME_SECTOR_EXCESS_CUTOFF_PP)
    return eligible, cutoffs


def summarize_quartiles(events: pd.DataFrame) -> list[dict]:
    return [
        {
            "period": period, "quartile": quartile, "events": len(group),
            "tickers": group.ticker.nunique(), "signal_dates": group.signal_day.nunique(),
            "median_sma_slope_pct": group.sma_slope_pct.median(),
            "median_raw_drop_pct": group.stock_drop_pct.median(),
            "sector_risk_pct": group.sector_risk.mean() * 100,
            "recovery_30_pct": group.recovered_prior_close_30_sessions.mean() * 100,
            "p10_30_pct": group.return_30_sessions_pct.quantile(0.1),
            **{f"median_{h}_pct": group[f"return_{h}_sessions_pct"].median() for h in HORIZONS},
        }
        for (period, quartile), group in events.groupby(["period", "sma_quartile"], observed=True)
    ]


def run_analysis(events_path: Path, bars_path: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    events = pd.read_csv(events_path)
    bars = pd.read_csv(bars_path, usecols=["ticker", "day", "open", "high", "low", "close"])
    scored = attach_sma_slopes(events, bars)
    eligible, cutoffs = assign_slope_quartiles(scored)
    z_events, z_cutoffs = freeze_quartiles(scored)
    z_bands = z_events.quartile.rename("z_quartile")
    with_z = eligible.join(z_bands, how="inner")
    report = {
        "input_sha256": {path.name: digest(path) for path in (events_path, bars_path)},
        "python": python_version(), "pandas": pd.__version__, "numpy": np.__version__,
        "input_events_by_period": scored.period.value_counts().to_dict(),
        "eligible_events_by_period": eligible.period.value_counts().to_dict(),
        "sma_slope_cutoffs_pct": cutoffs, "z_score_cutoffs": z_cutoffs,
        "sector_risk_cutoff_pp": EXTREME_SECTOR_EXCESS_CUTOFF_PP,
        "quartiles": summarize_quartiles(eligible),
    }
    for label, cohort, exact in (
        ("primary", eligible, ("sector_risk",)),
        ("same_z_band", with_z, ("sector_risk", "z_quartile")),
    ):
        pairs, counts = match_events(
            cohort.assign(match_label=-cohort.top_slope.astype(int)).reset_index(drop=True),
            treatment_column="match_label", treatment_cutoff=-1, exact_match_columns=exact,
        )
        report[label] = {
            "counts": counts,
            "top_slope_events_by_period": cohort.loc[cohort.top_slope, "period"].value_counts().to_dict(),
            "outcomes": summarize_pairs(pairs).to_dict("records"),
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2, allow_nan=False)
        target.write("\n")
    print(f"Eligible: {len(eligible)}/{len(events)}; results: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path, help="Prior sector-relative events_with_sector.csv")
    parser.add_argument("bars", type=Path, help="Original daily_bars.csv")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path("exports") / f"pre-drop-sma-{datetime.now():%Y%m%d-%H%M%S-%f}.json"
    run_analysis(args.events, args.bars, output)


if __name__ == "__main__":
    main()
