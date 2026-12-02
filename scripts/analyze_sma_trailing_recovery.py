"""Replay the frozen SMA matches with the 10% close-observed trailing exit."""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from recovery_trader.domain.market import DailyBar
from recovery_trader.research.consistency import net_return_pct, simulate_exit
from scripts.analyze_event_return_z_score import digest, freeze_quartiles
from scripts.analyze_pre_drop_sma_slope import assign_slope_quartiles, attach_sma_slopes
from scripts.analyze_sector_relative_matched import match_events

HORIZONS = (10, 20, 30)
EXIT_POLICY = "trailing_close_10"
COST_BPS = 10


def replay(window: list[DailyBar], prior_close: float) -> dict:
    """Count only closes strictly before a stop signal, or through a time exit."""
    exit = simulate_exit(window, prior_close, EXIT_POLICY)
    # Opening fills follow the trigger close; that trigger itself does not
    # qualify as a recovery before the stop. A time-limit close does qualify.
    observed = window[:exit.index - 1] if exit.timing == "open" else window[:exit.index + 1]
    recovery = next((i for i, bar in enumerate(observed, 1) if bar.close >= prior_close), None)
    return {
        "recovery_session": recovery,
        "net_exit_pct": net_return_pct(window[0].open, exit.price, COST_BPS),
        "stopped": exit.timing == "open",
        "already_recovered_at_entry_open": window[0].open >= prior_close,
    }


def event_paths(events: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for ticker, events_for_ticker in events.groupby("ticker"):
        history = [
            DailyBar(date.fromisoformat(row.day), row.open, row.high, row.low, row.close)
            for row in bars[bars.ticker.eq(ticker)].sort_values("day").itertuples(index=False)
        ]
        positions = {bar.day.isoformat(): i for i, bar in enumerate(history)}
        for event in events_for_ticker.itertuples(index=False):
            index = positions[event.entry_day]
            if index < 2 or (
                history[index - 2].day.isoformat(), history[index - 1].day.isoformat()
            ) != (event.prior_day, event.signal_day):
                raise ValueError("Entry does not immediately follow the saved signal.")
            window, prior = history[index:index + 30], history[index - 2].close
            if any(bar.close >= prior for bar in window) != event.recovered_prior_close_30_sessions:
                raise ValueError("Saved 30-session recovery label does not match the replay bars.")
            rows.append({"ticker": ticker, "signal_day": event.signal_day, **replay(window, prior)})
    return pd.DataFrame(rows).set_index(["ticker", "signal_day"], verify_integrity=True)


def summarize(pairs: pd.DataFrame, paths: pd.DataFrame) -> list[dict]:
    for side in ("treatment", "control"):
        pairs = pairs.join(paths.add_prefix(f"{side}_"), on=[f"{side}_ticker", f"{side}_signal_day"], validate="many_to_one")
        if pairs[f"{side}_net_exit_pct"].isna().any():
            raise ValueError("Missing replay for a matched event.")

    rows = []
    for period, group in pairs.groupby("period"):
        row = {"period": period, "pairs": len(group)}
        for horizon in HORIZONS:
            for side in ("treatment", "control"):
                row[f"{side}_recovered_by_{horizon}_pct"] = group[f"{side}_recovery_session"].le(horizon).mean() * 100
            row[f"lift_by_{horizon}_pp"] = row[f"treatment_recovered_by_{horizon}_pct"] - row[f"control_recovered_by_{horizon}_pct"]
        for side in ("treatment", "control"):
            sessions = group[f"{side}_recovery_session"]
            by_twenty = sessions[sessions.le(20)]
            returns = group[f"{side}_net_exit_pct"]
            row.update({
                f"{side}_median_sessions_if_recovered_by_20": float(by_twenty.median()) if not by_twenty.empty else None,
                f"{side}_median_exit_pct": returns.median(),
                f"{side}_p10_exit_pct": returns.quantile(0.1),
                f"{side}_stop_pct": group[f"{side}_stopped"].mean() * 100,
                f"{side}_recovered_without_stop_30_pct": group[f"{side}_recovered_30"].mean() * 100,
                f"{side}_already_recovered_at_entry_open": int(group[f"{side}_already_recovered_at_entry_open"].sum()),
            })
        row["median_paired_exit_difference_pp"] = (group.treatment_net_exit_pct - group.control_net_exit_pct).median()
        rows.append(row)
    return rows


def run(events_path: Path, bars_path: Path, frozen_path: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    with frozen_path.open(encoding="utf-8") as source:
        frozen = json.load(source)
    hashes = {path.name: digest(path) for path in (events_path, bars_path)}
    if hashes != frozen["input_sha256"]:
        raise ValueError("Raw inputs do not match the prior SMA study.")
    bars = pd.read_csv(bars_path, usecols=["ticker", "day", "open", "high", "low", "close"])
    if not np.isfinite(bars[["open", "high", "low", "close"]]).all().all() or not bars[["open", "high", "low", "close"]].gt(0).all().all():
        raise ValueError("Market bars must contain positive finite OHLC prices.")
    scored = attach_sma_slopes(pd.read_csv(events_path), bars)
    eligible, slope_cutoffs = assign_slope_quartiles(scored)
    z_events, z_cutoffs = freeze_quartiles(scored)
    if slope_cutoffs != frozen["sma_slope_cutoffs_pct"] or z_cutoffs != frozen["z_score_cutoffs"]:
        raise ValueError("Recomputed cutoffs differ from the frozen SMA study.")
    paths = event_paths(eligible, bars)
    results = {
        "input_sha256": {**hashes, frozen_path.name: digest(frozen_path)},
        "python": python_version(), "pandas": pd.__version__, "numpy": np.__version__,
        "eligible_events": len(eligible), "entry_cost_bps": COST_BPS, "exit_cost_bps": COST_BPS,
        "exit_policy": EXIT_POLICY,
    }
    for label, cohort, exact in (
        ("primary", eligible, ("sector_risk",)),
        ("same_z_band", eligible.join(z_events.quartile.rename("z_quartile"), how="inner"), ("sector_risk", "z_quartile")),
    ):
        pairs, counts = match_events(
            cohort.assign(match_label=-cohort.top_slope.astype(int)).reset_index(drop=True),
            treatment_column="match_label", treatment_cutoff=-1, exact_match_columns=exact,
        )
        prior_summary = frozen[label]["outcomes"]
        prior_counts = {row["period"]: row["pairs"] for row in prior_summary if row["horizon_sessions"] == 30 and row["period"] != "combined"}
        if counts != frozen[label]["counts"] or pairs.period.value_counts().to_dict() != prior_counts:
            raise ValueError(f"Pairs do not reproduce the prior {label} match counts.")
        results[label] = summarize(pairs, paths)
    results["passes_payload_test_gate"] = all(
        len(results[label]) == 2 and all(row["pairs"] >= 30 and row["lift_by_20_pp"] >= lift for row in results[label])
        for label, lift in (("primary", 5), ("same_z_band", 3))
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as target:
        json.dump(results, target, indent=2, allow_nan=False)
        target.write("\n")
    print(f"Payload-test gate passed: {results['passes_payload_test_gate']}; results: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("events", "bars", "prior_sma_report", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.events, args.bars, args.prior_sma_report, args.output)


if __name__ == "__main__":
    main()
