"""Offline RVOL and intraday-loss composition study on the frozen drop cohort."""

from __future__ import annotations

import argparse
from datetime import date
import json
from math import isclose, isfinite
from pathlib import Path
from platform import python_version
from statistics import median

import numpy as np
import pandas as pd

from recovery_trader.domain.market import DailyBar
from recovery_trader.research.consistency import net_return_pct, simulate_exit
from recovery_trader.research.sector_benchmarks import EXTREME_SECTOR_EXCESS_CUTOFF_PP
from scripts.analyze_event_return_z_score import digest
from scripts.analyze_sector_relative_matched import HORIZONS, match_events
from scripts.analyze_sma_trailing_recovery import COST_BPS, EXIT_POLICY


def indicators(history: list[DailyBar], signal: DailyBar) -> tuple[float | None, float]:
    """History ends immediately before the signal. Do not clip gap reversals."""
    loss = history[-1].close - signal.close
    if loss <= 0:
        raise ValueError("Expected a close-to-close loss.")
    share = 100 * (signal.open - signal.close) / loss
    volumes = [bar.volume for bar in history[-20:]]
    if len(volumes) < 20 or any(
        v is None or not isfinite(v) or v <= 0 for v in [*volumes, signal.volume]
    ):
        return None, share
    return signal.volume / median(volumes), share


def outcome(window: list[DailyBar], prior: float) -> dict:
    trade = simulate_exit(window, prior, EXIT_POLICY)
    stopped = trade.timing == "open"
    held = window[:trade.index] if stopped else window
    eligible = held[:-1] if stopped else held
    hit = next((i for i, bar in enumerate(eligible, 1) if bar.close >= prior), None)
    entry = window[0].open
    peak = max(entry, trade.price, *(bar.high for bar in held))
    return {
        "hit": hit, "stopped": stopped,
        "mfe_pct": (peak / entry - 1) * 100,
        "exit_pct": net_return_pct(entry, trade.price, COST_BPS),
        "recovered_at_open": entry >= prior,
    }


def prepare(events: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    prices = bars[["open", "high", "low", "close"]]
    if not (np.isfinite(prices) & prices.gt(0)).all().all() or bars.duplicated(["ticker", "day"]).any():
        raise ValueError("Expected positive finite prices and unique daily bars.")
    if not np.isfinite(events.excess_drop_vs_sector_pct).all() or events.sector.isna().any():
        raise ValueError("Missing sector data.")
    groups = bars.groupby("ticker")
    rows = []
    for ticker, signals in events.groupby("ticker"):
        history = [
            DailyBar(date.fromisoformat(b.day), b.open, b.high, b.low, b.close, b.volume)
            for b in groups.get_group(ticker).sort_values("day").itertuples()
        ]
        positions = {b.day.isoformat(): i for i, b in enumerate(history)}
        for event in signals.itertuples():
            i = positions[event.signal_day]
            if (i < 1 or i + 30 >= len(history)
                    or history[i - 1].day.isoformat() != event.prior_day
                    or history[i + 1].day.isoformat() != event.entry_day):
                raise ValueError("Missing or misaligned event window.")
            prior = history[i - 1].close
            drop = (history[i].close / prior - 1) * 100
            window = history[i + 1:i + 31]
            if not isclose(drop, event.stock_drop_pct, abs_tol=1e-8) or drop > -5 + 1e-8:
                raise ValueError("Unexpected signal return.")
            if any(b.close >= prior for b in window) != event.recovered_prior_close_30_sessions:
                raise ValueError("Saved recovery does not agree with bars.")
            rvol, share = indicators(history[max(0, i - 20):i], history[i])
            rows.append({
                "ticker": ticker, "signal_day": event.signal_day,
                "rvol": rvol, "share": share, **outcome(window, prior),
            })
    frame = events.merge(pd.DataFrame(rows), on=["ticker", "signal_day"], validate="one_to_one")
    if len(frame) != len(events):
        raise ValueError("Incomplete event join.")
    frame["sector_risk"] = frame.excess_drop_vs_sector_pct.le(EXTREME_SECTOR_EXCESS_CUTOFF_PP)
    return frame


def contrasts(frame: pd.DataFrame):
    complete = frame[frame.rvol.notna()]
    high = complete.rvol.ge(2)
    intra = complete.share.ge(50)
    both = high & intra
    yield "rvol", complete[high], complete[~high]
    yield "intraday", frame[frame.share.ge(50)], frame[frame.share.lt(50)]
    yield "both_vs_neither", complete[both], complete[~high & ~intra]
    yield "both_vs_rvol_only", complete[both], complete[high & ~intra]
    yield "both_vs_intraday_only", complete[both], complete[~high & intra]


def metrics(frame: pd.DataFrame) -> dict:
    hits = frame.hit[frame.hit.le(20)]
    return {
        "n": len(frame),
        **{f"recovery_{h}_pct": frame.hit.le(h).mean() * 100 for h in HORIZONS},
        "median_session_if_hit_by_20": float(hits.median()) if len(hits) else None,
        "median_mfe_pct": frame.mfe_pct.median(),
        "median_exit_pct": frame.exit_pct.median(),
        "p10_exit_pct": frame.exit_pct.quantile(.1),
        "stop_pct": frame.stopped.mean() * 100,
        "already_recovered_at_open": int(frame.recovered_at_open.sum()),
    }


def compare(candidate: pd.DataFrame, control: pd.DataFrame) -> dict:
    cohort = pd.concat([candidate.assign(flag=0), control.assign(flag=1)], ignore_index=True)
    result = {}
    lookup = cohort.set_index(["ticker", "signal_day"], verify_integrity=True)
    for period in ("older", "recent"):
        subset = cohort[cohort.period.eq(period)]
        row = result[period] = {
            "candidates": int(subset.flag.eq(0).sum()), "controls": int(subset.flag.eq(1).sum()),
            "pairs": 0,
        }
        try:
            pairs, _ = match_events(
                subset, treatment_column="flag", treatment_cutoff=0, exact_match_columns=("sector_risk",),
            )
        except ValueError as exc:
            if not str(exc).startswith("No treatment events"):
                raise
            continue
        sides = []
        for side in ("treatment", "control"):
            keys = pd.MultiIndex.from_frame(pairs[[f"{side}_ticker", f"{side}_signal_day"]])
            sides.append(lookup.loc[keys].reset_index(drop=True))
        selected, reference = sides
        delta = selected.hit.le(20).astype(int) - reference.hit.le(20).astype(int)
        row.update({
            "pairs": len(pairs), "candidate": metrics(selected), "control": metrics(reference),
            "median_abs_drop_gap_pp": pairs.absolute_drop_difference_pp.median(),
            "median_date_gap_days": pairs.calendar_gap_days.median(),
            "median_paired_exit_pp": (selected.exit_pct - reference.exit_pct).median(),
            "lift_20_pp": 100 * delta.mean(),
            "candidate_only_hits_20": int(delta.eq(1).sum()),
            "control_only_hits_20": int(delta.eq(-1).sum()),
            "sector_lift_20": {
                sector: {"pairs": len(group), "lift_pp": 100 * group.mean()}
                for sector, group in delta.groupby(pairs.sector)
            },
        })
    return result


def run(events: Path, bars: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    frame = prepare(pd.read_csv(events), pd.read_csv(bars))
    composition = pd.cut(frame.share, [-np.inf, 0, 50, np.inf],
                         labels=["bounce", "gap_led", "intraday"], right=False)
    volume = pd.cut(frame.rvol, [-np.inf, 2, np.inf], labels=["below_2x", "high"], right=False)
    result = {
        "input_sha256": {p.name: digest(p) for p in (events, bars)},
        "python": python_version(), "numpy": np.__version__, "pandas": pd.__version__,
        "policy": EXIT_POLICY, "cost_bps_per_side": COST_BPS,
        "by_period": {period: metrics(group) for period, group in frame.groupby("period")},
        "missing_rvol": int(frame.rvol.isna().sum()),
        "unmatched_cells": [
            {"period": period, "volume": vol, "composition": shape, **metrics(group)}
            for (period, vol, shape), group in frame.groupby(["period", volume, composition], observed=True)
        ],
        "matched": {name: compare(a, b) for name, a, b in contrasts(frame)},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as target:
        json.dump(result, target, indent=2, allow_nan=False)
        target.write("\n")
    print(f"Replayed {len(frame)} events. Aggregate report: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("events", "bars", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.events, args.bars, args.output)
