# 2026-12-17: Is recovery progressively weaker at higher relative volume?

Status: completed exploratory follow-up on reused stock outcomes.

## Question and hypothesis

The [binary RVOL study](../2026-12-17-rvol-intraday/README.md) found fewer
recoveries at >=2x. Does recovery decline at each step, both overall and
when at least 50% of the dollar loss occurs intraday? Does a broad negative
association survive adjustment even if the individual steps are uneven?

## Protocol before viewing outcomes

- Same frozen cohort, not a holdout: adjusted IEX daily bars for the saved
  S&P 500 snapshot, September 2024 to September 9, 2026 exclusive, purged
  January 15, 2026 split. All >=5% close-to-close drops with nonoverlapping
  complete 30-session windows. Exclude the seven unusable volume histories.
  Stock prices only, not an earnings or options test.
- Reuse prior definitions: signal volume / median of preceding 20 volumes,
  positive and finite throughout. Intraday share = (open − close) / (prior
  close − close). Report all and >=50% separately, plus <50% for context.
  Fixed lower-inclusive bands: <1, 1–1.5, 1.5–2, 2–3, 3–5, >=5x.
  No search for cutoffs or merging sparse cells.
- Next-open entry, 10 bp per side, 10% peak-close trailing stop filled
  next open, otherwise exit session 30 close. Primary endpoint: reclaim
  prior close by session 20 on a close strictly before the stop trigger.
  Also report sessions 5/10/30, peak upside, median and p10 net exit,
  stops, median raw drop, and median time among recoveries by 20.
- In each primary population, require all five steps down in both periods
  with >=30 events per cell for a consistent raw staircase. Test each higher
  vs adjacent lower band with the previous no-replacement matcher: within
  period, sector, extreme sector-risk flag, 1 pp raw drop, 180 days.
  Require all steps negative and >=30 pairs each for matched confirmation.
- Separate broader trend check: linear probability change per RVOL doubling,
  controlling for signed drop %, sector, extreme flag and signal calendar
  month (year-month) within each period/population. Report approximate
  signal-date clustered 95% intervals. Negative estimates in both periods
  indicate directional consistency, not proof of monotonicity or causation.
  No live scoring changes.

## Reproduction and provenance

```powershell
python -B -m scripts.analyze_rvol_ranges exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv exports/rvol-ranges-2026-12-17
python -B -m unittest discover -s tests -q
```

Choose a new output directory for a rerun. HEAD
`15000654b6d3d2fe866af0824437082448600f46`, dirty with both RVOL studies
and unrelated score-display work. Python 3.14.3, pandas 2.3.3, NumPy 2.5.1.
No new data downloads or private backup created/verified. SHA-256:

- events_with_sector.csv: `7bbd2c38f39397908bbd06beb785496a4f9c3be7a34b5f0e0cf23e37ca0f90c6`
- daily_bars.csv: `78cc73c37375c078e5f7ed8ee3808ea13c8e617c730f1d34515c7ae16292e5fc`
- analyze_rvol_intraday.py: `06fb42553faa77035d807b4399ee850d9b95121a845763800b1c46581bd3e5e4`
- analyze_rvol_ranges.py: `62acaea8c20e37212db87ee781c985c1653ac1f14b05f1b200fbc0a6410c71d5`
- [bands.csv](bands.csv): `1467c8aa18763b2fb81d5a2146449401461c2e54c5b3c629f83b9290433b78ae`
- [adjacent.csv](adjacent.csv): `a9a5c529a4d22d958d18d7e1daf17e72545bffae86287321454d5bc59e75de76`
- [trends.csv](trends.csv): `f7394b7a03522551a861401aef90bf5ed890940042056b8973a91d81abd3af0e`

127 tests passed. Verified byte-identical aggregate copies, recombined
intraday bands against the earlier binary study and independently checked
slopes and date-clustered intervals using the full design pseudoinverse.

## Results

2,013 usable drops (1,318 older, 695 recent), including 1,298 predominantly
intraday. Unmatched 20-session recovery rates, percent (events):

| RVOL | All older | All recent | Intraday older | Intraday recent |
|---|---:|---:|---:|---:|
| <1 | 60.0 (60) | 49.3 (71) | 61.5 (52) | 52.6 (57) |
| 1–1.5 | 56.9 (167) | 52.9 (155) | 56.3 (135) | 54.8 (124) |
| 1.5–2 | 48.9 (225) | 53.5 (127) | 48.2 (170) | 57.0 (93) |
| 2–3 | 42.4 (384) | 37.8 (164) | 43.9 (262) | 35.8 (123) |
| 3–5 | 28.4 (306) | 26.9 (130) | 33.8 (160) | 29.9 (67) |
| >=5 | 14.8 (176) | 16.7 (48) | 15.2 (46) | 11.1 (9) |

Neither population passed the raw or matched staircase criterion. In order
of increasing bands, higher-minus-lower matched differences (pp):

| Population | <1 to 1–1.5 | to 1.5–2 | to 2–3 | to 3–5 | to >=5 |
|---|---:|---:|---:|---:|---:|
| All older | −6.90 | −6.47 | −9.52 | −8.48 | 0.00 |
| All recent | −1.52 | +5.56 | −10.75 | 0.00 | +3.23 |
| Intraday older | −2.08 | −8.33 | −6.49 | −7.56 | −10.71 |
| Intraday recent | 0.00 | +3.75 | −14.93 | −2.50 | 0.00 |

Only 28/5 older/recent intraday pairs for the last step. The 1.5–2 vs
2–3 contrast used 210/93 pairs overall and 154/67 intraday. Higher-band
median paired net exit differences: −5.60/+0.63 pp overall and −2.73/−2.69
pp intraday. Recent intraday medians were negative in every raw band;
1.5–2 vs 2–3 yielded −1.84% vs −4.66% with p10 −12.34% vs −12.49%.

Adjusted change per doubling (pp, approximate 95% intervals):
all older −10.87 [−15.16, −6.59], recent −1.64 [−8.67, +5.39];
intraday older −10.60 [−16.57, −4.63], recent −2.02 [−10.66, +6.62].
The <50% group also weakened from −6.96 to −0.59 pp.

## Interpretation and limitations

Greater volume coincided with deeper losses: recent overall median drops
were −5.56% below 1x vs −10.67% at >=5x. Recovery requires more upside
after deeper drops. Both adjusted slopes remain negative but attenuate
substantially recently. Linear controls can miss nonlinear effects;
date clustering does not address repeated tickers or dependence across dates.
Each comparison has different matches. Sector was controlled, not validated
sector by sector. Intraday events overlap the full sample. Single-venue
volume, snapshot membership and previously seen outcomes limit inference.

## Decision and next question

No Qwen or score changes. A candidate for fresh confirmation, selected
after reviewing multiple contrasts, is the intraday 1.5–2 vs 2–3 comparison.
Test both recovery and net exits; this does not establish a cutoff at 2x.
