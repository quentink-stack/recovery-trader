# 2026-12-17: Relative volume and intraday share of the decline

Status: completed exploratory replay on previously inspected stock outcomes.

## Question and hypothesis

Following the [SMA trailing replay](../2026-12-02-sma-trailing-recovery/README.md),
do high participation and predominantly intraday losses, separately and
together, identify more recoveries while a position is still open?

## Protocol before viewing outcomes

- Reuse the 2,020 non-overlapping, complete 30-session windows from the saved
  S&P 500 snapshot, adjusted Alpaca IEX bars, September 2024 to September 9,
  2026 exclusive. Retain the purged January 15, 2026 split. Both periods
  already inspected. All close-to-close declines of at least 5%, not just
  earnings events. Stock prices only, not calls.
- RVOL = signal volume divided by median volume of 20 preceding observed
  sessions; require all 21 volumes positive and finite. High = >=2x.
  Intraday share = 100 × (signal open − close) / (prior close − signal close).
  Keep negative values (intraday bounce) and values over 100. Predominantly
  intraday = >=50%. Use all valid events for each single test and complete
  cases for combinations. Show descriptive splits including bounces.
- Primary comparisons: each flag vs its absence independently; both vs neither.
  Also match both vs RVOL only and both vs intraday only to check incremental
  usefulness, not a formal statistical interaction test. Reuse the prior
  no-replacement matcher separately per contrast: same period, sector and
  extreme sector-risk flag, within 1 pp raw drop and 180 calendar days.
- Enter next open (session 1), 10 bp each side. Trail 10% below the peak
  close or entry, fill next open, otherwise sell at session 30 close.
  Primary outcome: reclaim prior close on a close strictly before the stop
  trigger by session 20. Also measure sessions 5/10/30, median time among
  hits by 20, stop frequency, net exit median and 10th percentile, and
  median maximum favorable excursion (high while held including trigger
  day, plus exit fill, never later prices). No profit target.
- For each primary comparison require >=30 pairs and >=5 percentage points
  recovery lift in EACH period to justify fresh-data testing. For a joint
  advantage also require positive lift vs each single-only group with >=30
  pairs each period. Report paired exit differences and downside separately;
  no optimization, scoring changes or model calls.

## Reproduction and provenance

```powershell
python -B -m scripts.analyze_rvol_intraday exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv exports/rvol-intraday-2026-12-17/results.json
python -B -m unittest discover -s tests -q
```

Use a new output path for a rerun. Revision
`15000654b6d3d2fe866af0824437082448600f46`, dirty with this new study
and unrelated report-ceiling edits. Python 3.14.3, pandas 2.3.3, NumPy 2.5.1.
No new network data, private backup made or backup verified. SHA-256:

- events_with_sector.csv: `7bbd2c38f39397908bbd06beb785496a4f9c3be7a34b5f0e0cf23e37ca0f90c6`
- daily_bars.csv: `78cc73c37375c078e5f7ed8ee3808ea13c8e617c730f1d34515c7ae16292e5fc`
- analyze_rvol_intraday.py: `06fb42553faa77035d807b4399ee850d9b95121a845763800b1c46581bd3e5e4`
- Local results.json: `c951cb3189567e4681b8b6beb2e7952e4631e1f9689592d23dbb5c0ba707b05a`
- [Matched aggregate](matched.csv): `72136ec6ad0b91a9dbb0607494045d68d2d406f4a14328c33989e6b7bcbdf87e`

125 tests passed. Independently recomputed the 12 unmatched period ×
volume × composition cell sizes and 20-session recovery rates with rolling
medians and vectorized peak-close paths. All agreed. The replay checks prior
and entry dates, raw drops and original 30-session recovery labels.

## Results

1,323 older and 697 recent events; seven lacked usable RVOL (five older,
two recent), retained for composition alone. Unfiltered 20-session recovery
was 39.23% and 41.61%. Median net exits were +1.35% and −3.43%.
Each row uses its own matched sample. Differences are candidate minus
control in percentage points, not relative percentages.

| Comparison | Period | Pairs | 5 | 10 | 20 | 30 | Median paired exit difference |
|---|---|---:|---:|---:|---:|---:|---:|
| High RVOL vs lower | Older | 429 | −9.56 | −9.09 | −11.89 | −13.52 | −3.00 |
| High RVOL vs lower | Recent | 199 | −7.54 | −7.04 | −4.52 | −4.02 | −0.03 |
| Intraday vs other | Older | 365 | +4.66 | +3.01 | +5.21 | +4.93 | −1.36 |
| Intraday vs other | Recent | 172 | +4.07 | −2.33 | 0.00 | −1.16 | −0.02 |
| Both vs neither | Older | 92 | −16.30 | −15.22 | −13.04 | −20.65 | −8.03 |
| Both vs neither | Recent | 54 | +1.85 | −7.41 | −3.70 | −7.41 | −1.50 |
| Both vs high RVOL only | Older | 270 | +5.56 | +5.56 | +8.52 | +10.37 | +1.90 |
| Both vs high RVOL only | Recent | 92 | +5.43 | −5.43 | −8.70 | −8.70 | −2.05 |
| Both vs intraday only | Older | 307 | −6.84 | −6.19 | −10.10 | −9.12 | −2.41 |
| Both vs intraday only | Recent | 142 | −7.04 | −7.75 | −8.45 | −5.63 | −0.37 |

High RVOL hits took two more median sessions in both periods among hits
by 20. Only 2/11 older and 2/6 recent sectors with >=10 RVOL pairs showed
positive recovery lift. Yet recent high RVOL had fewer stops (57.29% vs
70.35%), better 10th percentile exits (−11.20% vs −13.00%) and a higher
median exit (−2.48% vs −4.91%). Marginal medians and median paired
differences need not agree. Intraday-only contrast across all volumes had
recent median peak upside of 6.77% vs 7.72%, with 10th percentile exits
of −12.57% vs −11.74%. See CSV for all side-specific metrics.

## Interpretation and limitations

No primary comparison passed. The five-session intraday advantage is
secondary. Among predominantly intraday declines, lower RVOL was associated
with more recoveries, but not consistently better net exits. Do not invert
the rule after observing outcomes. IEX is a single venue. Dates and sectors
cluster, multiple contrasts reuse events, and matching discards many
candidates (only 54 of 199 recent joint events matched neither). The
historical universe uses a saved constituent list, not point-in-time
membership. Recovery is not a realized sale; peak highs are not assumed
fills. This tests neither option premiums nor earnings-specific effects.

## Decision and next question

Leave Qwen, evidence coverage and scoring unchanged. A possible new study
on unseen data: can below-2x intraday drops improve recovery **and** net
exit returns versus matched high-volume intraday drops?
