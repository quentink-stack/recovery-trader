# 2026-12-17: Extreme RVOL as a recovery warning

Status: exploratory; both datasets previously inspected.

## Question and hypothesis

After the [ranges](../2026-12-17-rvol-ranges/README.md) and
[replication](../2026-12-17-rvol-earlier-history/README.md), does >3x
signal volume predict fewer recoveries?

## Protocol before viewing outcomes

- Reuse the saved 2021-07 to 2024-06 and 2024-09 to 2026-09 adjusted
  IEX stock cohorts, their purged splits and nonoverlapping 30-session
  windows. Snapshot constituents, >=5% declines, not earnings or calls.
- All valid RVOL >3 vs <=3 (20 preceding sessions' median; require 21
  positive finite volumes). Secondary: repeat within >=50% intraday losses.
  Match without replacement within period, sector, frozen sector-risk flag,
  1 pp drop and 180 days. Preserve unmatched counts.
- Next open entry, 10 bp each side, 10% peak-close trailing stop with next
  open fill or session 30 close. Require at least 30 pairs and >=5 pp fewer
  recoveries (close >= prior close by session 20 strictly before stop trigger)
  in each of four periods for a consistent warning. Report sessions 5/10/30
  and net exit separately. No tuning or scoring changes.

## Reproduction and provenance

Use a new output path on replay.

```powershell
python -B -c "import pandas as pd, json
from scripts.analyze_rvol_intraday import prepare, compare
from pathlib import Path
out=Path('exports/extreme-rvol-2026-12-17')
out.mkdir()
for name,e,b in [('early','rvol-earlier-2026-12-17/sectors','rvol-earlier-2026-12-17/checked'),('late','sector-relative-20261110-144044-607631','market-analysis-20260909-152502-884305')]:
 f=prepare(pd.read_csv('exports/'+e+'/events_with_sector.csv'),pd.read_csv('exports/'+b+'/daily_bars.csv'))
 print(name,len(f),f.rvol.isna().sum(),f.rvol.eq(3).sum())
 for scope,g in [('all',f),('intraday',f[f.share.ge(50)])]:
  a,c=g[g.rvol.gt(3)],g[g.rvol.le(3)]
  result=compare(a,c)
  for p,row in result.items():
   for key,x in [('extreme',a),('normal',c)]:
    z=x[x.period.eq(p)]
    row[key+'_raw_pct']=100*z.hit.le(20).mean()
    row[key+'_drop_pct']=z.stock_drop_pct.median()
  with (out/(name+'_'+scope+'.json')).open('x') as target:
   json.dump(result,target,allow_nan=False)"
```

HEAD 15000654b6d3d2fe866af0824437082448600f46 dirty with RVOL studies
and report-ceiling changes. Python 3.14.3, pandas 2.3.3, NumPy 2.5.1.
No new downloads or backup verified. Checked sector pair totals and
recomputed differences from the saved rates. SHA-256:

```
research/experiments/2026-12-17-extreme-rvol/matched.csv 150d530a8dddf6ffa0dffeeef30719988a03d7725904d1907f0c3baf7fbc8961
scripts/analyze_rvol_intraday.py 06fb42553faa77035d807b4399ee850d9b95121a845763800b1c46581bd3e5e4
exports/rvol-earlier-2026-12-17/checked/daily_bars.csv ac5e4fa6f58e7ff7cf61378dd66660da443cb5aea5533d6dee43ffdf8aab0827
exports/rvol-earlier-2026-12-17/sectors/events_with_sector.csv d037c03091d8bedb1df63c266e6d57dbf64375ae917ff6dbe0de873e3819bd83
exports/sector-relative-20261110-144044-607631/events_with_sector.csv 7bbd2c38f39397908bbd06beb785496a4f9c3be7a34b5f0e0cf23e37ca0f90c6
exports/market-analysis-20260909-152502-884305/daily_bars.csv 78cc73c37375c078e5f7ed8ee3808ea13c8e617c730f1d34515c7ae16292e5fc
```

## Results

Early and late cohorts: 2,496 and 2,020 drops, excluding 16 and 7
unusable RVOL histories respectively. No exact 3x values. Matched 929
of 1,519 extreme events. [Full aggregate](matched.csv); candidate = >3x.
Differences in percentage points, extreme minus control.

| Period | Pairs | 5 | 10 | 20 | 30 | Median paired net exit | Intraday 20 (pairs) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2021–23 | 377 | −6.90 | −13.00 | −9.28 | −10.88 | −0.41 | −8.06 (186) |
| 2023–24 | 160 | −6.25 | −6.25 | −6.88 | −5.00 | +1.62 | −3.53 (85) |
| 2024–25 | 292 | −7.88 | −9.25 | −13.01 | −17.12 | −3.91 | −12.24 (147) |
| 2026 | 100 | −10.00 | −11.00 | −4.00 | −4.00 | +0.10 | −12.00 (50) |

Pooled 20-session recoveries 313 vs 401 of 929, intraday 167 vs 209
of 468. Negative sector differences in 8, 6, 11 and 5 of 11 sectors.
Extreme p10 net exits were less negative in every period.

## Interpretation and limitations

Neither comparison cleared 5 pp throughout. Extreme drops were larger
before matching. Matching excluded 590 extreme events and cannot rule out
confounding. Periods reuse outcomes, intraday samples overlap, and dates
cluster. Recovery does not imply a profitable exit.

## Decision and next question

Keep as a possible warning for fresh evaluation, not a scoring rule.
