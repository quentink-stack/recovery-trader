"""Test whether more negative event z-scores distinguish stock recovery outcomes."""

from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import file_digest
import json
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from recovery_trader.research.market_features import EVENT_RETURN_Z_SCORE_SESSIONS
from recovery_trader.research.sector_benchmarks import EXTREME_SECTOR_EXCESS_CUTOFF_PP
from scripts.analyze_sector_relative_matched import HORIZONS, match_events, summarize_pairs


def attach_z_scores(events: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    """Compute the app's signed z-score from bars strictly before each signal."""
    bars = bars[["ticker", "day", "close"]].sort_values(["ticker", "day"]).copy()
    if bars.duplicated(["ticker", "day"]).any():
        raise ValueError("Duplicate daily bars.")
    if not np.isfinite(bars.close).all() or not bars.close.gt(0).all():
        raise ValueError("Daily closes must be positive and finite.")
    tickers = bars.groupby("ticker", sort=False)
    event_return = (bars.close / tickers.close.shift() - 1) * 100
    history = event_return.groupby(bars.ticker, sort=False).shift()
    windows = history.groupby(bars.ticker, sort=False).rolling(EVENT_RETURN_Z_SCORE_SESSIONS)
    mean = windows.mean().droplevel(0)
    stdev = windows.std(ddof=1).droplevel(0)
    bars["z_score"] = (event_return - mean) / stdev.where(stdev.gt(0))
    bars["bar_return_pct"] = event_return
    bars["bar_prior_day"] = tickers.day.shift()
    joined = events.merge(
        bars[["ticker", "day", "z_score", "bar_return_pct", "bar_prior_day"]],
        left_on=["ticker", "signal_day"], right_on=["ticker", "day"],
        how="left", validate="one_to_one",
    )
    if not joined.bar_prior_day.eq(joined.prior_day).all() or not np.allclose(
        joined.bar_return_pct, joined.stock_drop_pct, rtol=0, atol=1e-8,
    ):
        raise ValueError("Signal reference dates or raw returns do not match the saved cohort.")
    return joined.drop(columns=["day", "bar_return_pct", "bar_prior_day"])


def freeze_quartiles(events: pd.DataFrame) -> tuple[pd.DataFrame, list[float]]:
    cohort = events[np.isfinite(events.z_score)].copy()
    older = cohort[cohort.period.eq("older")]
    if len(older) < 4 or not cohort.period.eq("recent").any():
        raise ValueError("Both periods need eligible events; older needs at least four.")
    cutoffs = older.z_score.quantile([0.25, 0.5, 0.75]).tolist()
    if len(set(cutoffs)) != 3:
        raise ValueError("Tied older cutoffs prevent four distinct z-score ranges.")
    cohort["quartile"] = pd.cut(
        cohort.z_score, [-np.inf, *cutoffs, np.inf], labels=["Q1", "Q2", "Q3", "Q4"],
    )
    cohort["sector_risk"] = cohort.excess_drop_vs_sector_pct.le(EXTREME_SECTOR_EXCESS_CUTOFF_PP)
    return cohort, cutoffs


def quartile_summary(cohort: pd.DataFrame) -> list[dict]:
    rows = []
    for (period, quartile), group in cohort.groupby(["period", "quartile"], observed=True):
        row = {
            "period": period, "quartile": quartile, "events": len(group),
            "tickers": group.ticker.nunique(), "signal_dates": group.signal_day.nunique(),
            "median_z_score": group.z_score.median(),
            "median_stock_drop_pct": group.stock_drop_pct.median(),
            "sector_risk_pct": group.sector_risk.mean() * 100,
            "recovery_30_pct": group.recovered_prior_close_30_sessions.mean() * 100,
            "median_worst_low_vs_entry_pct": group.max_drawdown_30_sessions_pct.median(),
        }
        for horizon in HORIZONS:
            returns = group[f"return_{horizon}_sessions_pct"]
            row[f"median_{horizon}_pct"] = returns.median()
            row[f"p10_{horizon}_pct"] = returns.quantile(0.1)
        rows.append(row)
    return rows


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def run_analysis(events_path: Path, bars_path: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    events = pd.read_csv(events_path)
    bars = pd.read_csv(bars_path, usecols=["ticker", "day", "close"])
    scored = attach_z_scores(events, bars)
    cohort, cutoffs = freeze_quartiles(scored)
    pairs, counts = match_events(
        cohort.reset_index(drop=True), treatment_column="z_score",
        treatment_cutoff=cutoffs[0], exact_match_columns=("sector_risk",),
    )
    matched = summarize_pairs(pairs).to_dict("records")
    by_risk = [
        {"sector_risk": bool(flag), **row}
        for flag, subset in pairs.groupby("sector_risk")
        for row in summarize_pairs(subset).to_dict("records")
        if row["period"] != "combined"
    ]
    per_period = {
        period: {
            "input_events": int(scored.period.eq(period).sum()),
            "eligible_events": int(cohort.period.eq(period).sum()),
            "q1_events": int((cohort.period.eq(period) & cohort.quartile.eq("Q1")).sum()),
            "matched_pairs": int(pairs.period.eq(period).sum()),
        }
        for period in ("older", "recent")
    }
    report = {
        "input_sha256": {path.name: digest(path) for path in (events_path, bars_path)},
        "python": python_version(), "pandas": pd.__version__, "numpy": np.__version__,
        "prior_return_count": EVENT_RETURN_Z_SCORE_SESSIONS,
        "older_z_score_quartile_cutoffs": cutoffs,
        "sector_risk_cutoff_pp": EXTREME_SECTOR_EXCESS_CUTOFF_PP,
        "z_score_unavailable": len(scored) - len(cohort),
        "match_counts": counts, "period_counts": per_period,
        "quartiles": quartile_summary(cohort), "matched": matched, "matched_by_sector_risk": by_risk,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2, allow_nan=False)
        target.write("\n")
    print(f"Eligible: {len(cohort)}/{len(scored)}; matched pairs: {len(pairs)}; results: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path, help="Prior sector-relative events_with_sector.csv")
    parser.add_argument("bars", type=Path, help="Original daily_bars.csv")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path("exports") / f"event-z-score-{datetime.now():%Y%m%d-%H%M%S-%f}.json"
    run_analysis(args.events, args.bars, output)


if __name__ == "__main__":
    main()
