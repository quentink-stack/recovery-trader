# 2026-12-17: Earlier-history RVOL replication

Status: completed earlier-history replication; failed frozen criteria.

## Question and hypothesis

Replicate the [selected contrast](../2026-12-17-rvol-ranges/README.md)
on July 1 2021 through June 30 2024, before even the first warmup bar
of the previous study. No prior RVOL inspection of this period found
in repository records. This is retrospective, not prospective.

## Protocol before viewing outcomes

- Saved S&P 500 snapshot, adjusted IEX stocks, SPY and sector ETFs.
  >=5% close declines. Use existing 70/30 unique complete signal-date split,
  purge crossing windows, exclude incomplete, overlapping 30-session windows
  and benchmark gaps. Next open entry, 10 bp each side, 10% peak-close trail
  filled next open or day 30 close. Stock test only, not earnings or calls.
- Intraday loss >=50% of total loss. Signal volume / median of 20 prior
  volumes (all positive finite). Match [2,3) against [1.5,2), in that order
  as before, no replacement, same period, sector and frozen extreme flag,
  <=1 pp drop difference and <=180 days. Report lower-volume advantage.
- Require >=30 pairs, >=5 pp more closes reclaiming the prior close by
  session 20 strictly before stop trigger AND positive median paired net
  exit advantage for lower volume in each period. No retuning or scoring.
  Report 5/10/30 recovery, stop rates and downside as context.

Data-quality amendment before outcomes: the first connected export stopped
on an invalid 2021-06-11 price. Exclude entire stocks with nonpositive,
nonfinite or inconsistent OHLC, including warmup, without bridging gaps.
Reject invalid benchmarks. Keep an exclusion log locally.

## Reproduction and provenance

Use new directories for reruns. Python 3.14.3, pandas 2.3.3, NumPy 2.5.1.
HEAD 15000654b6d3d2fe866af0824437082448600f46 dirty with RVOL studies
and score-display work. 127 tests passed. Verified raw dates disjoint
and benchmark ranges consistent. No private backup made or verified.
Generic sector export quartiles ignored; used frozen −7.354168958370034 pp.
```powershell
python -B -m scripts.export_rvol_replication exports/rvol-earlier-2026-12-17/checked
python -B -m scripts.analyze_sector_relative exports/rvol-earlier-2026-12-17/checked --output exports/rvol-earlier-2026-12-17/sectors
python -B -c "import pandas as pd,json
from scripts.analyze_rvol_intraday import prepare,compare
f=prepare(pd.read_csv('exports/rvol-earlier-2026-12-17/sectors/events_with_sector.csv'),pd.read_csv('exports/rvol-earlier-2026-12-17/checked/daily_bars.csv'))
g=f[f.share.ge(50)]
print(len(f),f.rvol.isna().sum(),len(g),g.rvol.isna().sum())
print(json.dumps(compare(g[g.rvol.between(2,3,inclusive='left')],g[g.rvol.between(1.5,2,inclusive='left')]),allow_nan=False))"
python -B -m unittest discover -s tests -q
```

SHA-256 (checked/ and sectors/ relative to exports/rvol-earlier-2026-12-17/):

- checked/daily_bars.csv ac5e4fa6f58e7ff7cf61378dd66660da443cb5aea5533d6dee43ffdf8aab0827
- checked/events.csv dd0be9b8e18a7386a304fadc91ed180eada39323a0120472e49eb287ed40da8f
- checked/excluded.csv fdb116fb3dab9dd8d52b4f9f85541e4e7c1696942a5b1e8a5e51ae68addb85cc
- sectors/sector_bars.csv acd0e6c326eb4a18fc7ac0101c7e6529a5ad263f17f742fef92ab943f30c769b
- sectors/events_with_sector.csv d037c03091d8bedb1df63c266e6d57dbf64375ae917ff6dbe0de873e3819bd83
- checked/universe_coverage.csv d25392bd46352f6f33f6a61a5fe7e55169742fb01858ed51ddc3ca3f70ba079c
- scripts/export_rvol_replication.py 4a3187271e5abfe9709457cc6cdcf442fd5cfebddda67649992d68e3d335075d
- scripts/analyze_rvol_intraday.py 06fb42553faa77035d807b4399ee850d9b95121a845763800b1c46581bd3e5e4
- research/experiments/2026-12-17-rvol-earlier-history/results.json fabb946f3026883b7e65b5af361c7e8490f5ee96b6b46475fdd98812a3073c39

## Results

496 of 503 stocks usable. T and IP failed OHLC, five had no history.
4,958 drops less 98 incomplete, 74 crossing 2023-07-05, 62 calendar gaps
and 2,228 overlaps left 2,496 (16 missing RVOL). 1,656 intraday, six
missing RVOL, 709 in range. 217 older and 47 later pairs.
[Results](results.json) use candidate = higher RVOL.

| Signal dates | RVOL | Recovery 5 / 10 / 20 / 30 (%) | Median exit | p10 exit | Stopped |
|---|---|---|---:|---:|---:|
| 2021-07-01 to 2023-05-17 | 1.5–2 | 18.43 / 34.10 / 49.31 / 53.92 | −1.29% | −11.19% | 57.14% |
| same | 2–3 | 18.89 / 31.80 / 44.70 / 52.53 | −1.06% | −11.44% | 50.23% |
| 2023-07-05 to 2024-05-10 | 1.5–2 | 19.15 / 34.04 / 44.68 / 55.32 | +0.92% | −10.64% | 40.43% |
| same | 2–3 | 19.15 / 36.17 / 46.81 / 59.57 | +2.30% | −10.73% | 38.30% |

Lower minus higher recovery: +4.61 and −2.13 pp. Median paired net exit:
−0.41 and −1.20 pp. Both periods failed.

## Interpretation and limitations

Later difference was one recovery. Sector directions varied; only technology
and consumer discretionary had >=10 later pairs. Single venue, clustered
dates and retrospective constituent membership limit generalization.

## Decision and next question

Do not promote this threshold to scoring. These dates are now inspected.
