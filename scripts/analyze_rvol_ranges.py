"""Offline range, adjacent-match and adjusted trend checks for relative volume."""

import argparse
import csv
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.analyze_rvol_intraday import compare, metrics, prepare

BANDS = ("<1", "1-1.5", "1.5-2", "2-3", "3-5", "5+")
EDGES = (0, 1, 1.5, 2, 3, 5, np.inf)


def populations(frame: pd.DataFrame):
    valid = frame[np.isfinite(frame.rvol) & frame.rvol.gt(0)].copy()
    valid["band"] = pd.cut(valid.rvol, EDGES, labels=BANDS, right=False)
    yield "all", valid
    yield "intraday", valid[valid.share.ge(50)]
    yield "other", valid[valid.share.lt(50)]


def trend(frame: pd.DataFrame) -> dict:
    """Partial out controls, then estimate the RVOL coefficient and clustered SE."""
    categorical = pd.get_dummies(
        frame[["sector"]].assign(month=frame.signal_day.str[:7]), drop_first=True, dtype=float,
    )
    controls = categorical.assign(
        intercept=1., risk=frame.sector_risk.astype(float), drop=frame.stock_drop_pct,
    ).to_numpy()
    xy = np.column_stack((np.log2(frame.rvol), 100. * frame.hit.le(20)))
    fit, _, rank, _ = np.linalg.lstsq(controls, xy, rcond=None)
    x, y = (xy - controls @ fit).T
    n = len(frame)
    dates = frame.signal_day.nunique()
    if dates < 2 or n <= rank + 1 or np.isclose(x @ x, 0):
        raise ValueError("Insufficient independent RVOL variation or dates.")
    slope = (x @ y) / (x @ x)
    scores = pd.Series(x * (y - slope * x), index=frame.signal_day).groupby(level=0).sum()
    # CR1 small-sample correction, counting the full regression rank.
    correction = dates / (dates - 1) * (n - 1) / (n - rank - 1)
    se = sqrt(correction * (scores @ scores)) / (x @ x)
    return {
        "n": n, "dates": dates, "pp_per_doubling": slope,
        "low_95_pp": slope - 1.96 * se, "high_95_pp": slope + 1.96 * se,
    }


def analyze(frame: pd.DataFrame) -> dict:
    cells, steps, trends = [], [], []
    for scope, population in populations(frame):
        for period, group in population.groupby("period"):
            key = {"scope": scope, "period": period}
            trends.append({**key, **trend(group)})
            for band in BANDS:
                cell = group[group.band.eq(band)]
                row = {**key, "band": band, "n": len(cell)}
                if len(cell):
                    row.update(metrics(cell), hits_20=int(cell.hit.le(20).sum()),
                               median_drop_pct=cell.stock_drop_pct.median())
                cells.append(row)
        if scope == "other":
            continue
        for lower, higher in zip(BANDS, BANDS[1:]):
            matched = compare(population[population.band.eq(higher)], population[population.band.eq(lower)])
            for period, result in matched.items():
                row = {"scope": scope, "period": period, "lower": lower, "higher": higher,
                       "pairs": result["pairs"]}
                if result["pairs"]:
                    row.update(
                        lower_pct=result["control"]["recovery_20_pct"],
                        higher_pct=result["candidate"]["recovery_20_pct"],
                        higher_minus_lower_pp=result["lift_20_pp"],
                        median_paired_exit_pp=result["median_paired_exit_pp"],
                        median_drop_gap_pp=result["median_abs_drop_gap_pp"],
                        median_date_gap_days=result["median_date_gap_days"],
                    )
                steps.append(row)
    return {"bands": cells, "adjacent": steps, "trends": trends}


def run(events: Path, bars: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    frame = prepare(pd.read_csv(events), pd.read_csv(bars))
    tables = analyze(frame)
    output.mkdir(parents=True)
    for name, rows in tables.items():
        columns = dict.fromkeys(k for row in rows for k in row)
        with (output / f"{name}.csv").open("x", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=list(columns), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"Replayed {len(frame)} events; aggregate results in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("events", "bars", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.events, args.bars, args.output)
