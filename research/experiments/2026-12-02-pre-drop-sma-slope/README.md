# 2026-12-02: Pre-drop 50-day SMA slope and recovery

Status: **completed exploratory analysis; all evaluation outcomes previously inspected**.

## Question and hypothesis

Does a stronger pre-drop trend distinguish recoveries from otherwise similar
large drops? A rising trend could signal prior strength, or the drop could
mark a break with that trend. This follows the
[event-return z-score study](../2026-12-02-event-return-z-score/README.md).

## Protocol before viewing SMA outcomes

- Reuse the same 2,020 events, the purged older/recent split, 30-session complete
  windows, and ticker non-overlap rule. Saved S&P 500 universe, adjusted Alpaca
  IEX daily bars, at least 5% close-to-close decline, next observed open entry,
  10 bps per side, data from September 2024 to September 2026.
- Use the exact previously displayed slope: percentage change between the
  50-close SMA ending the session before the drop and the 50-close SMA ending
  20 observed sessions earlier. Require 70 valid closes before the signal;
  exclude the signal and later data. Report missing slopes.
- Freeze slope quartiles on eligible older events and apply the same cutoffs
  in both periods. The top quartile includes its lower boundary. Compare all
  groups descriptively. Primary test: top quartile versus all other events,
  matched without replacement within period, GICS sector and the existing
  sector-risk flag, within one raw-drop percentage point and 180 calendar days.
  Reuse the existing scarce-first deterministic matcher.
- Secondary sensitivity: repeat the primary match within frozen event-return
  z-score quartiles as well (use all eligible older events for the existing
  z-score cutoffs, then require both indicators). This is a coarse control for
  evidence already supplied to Qwen, not proof of incremental predictive value.
- Compare 5/10/20/30-session net returns, 30-session pre-drop close recovery
  and lower tail. For a candidate worth prospective testing, require 30 matched
  pairs per period, favorable median paired separation of at least 2 points at
  both 20 and 30 sessions in both periods, at least a 10-point recovery gap in
  both, and no worse 30-session 10th percentile. The sensitivity should not
  contradict the direction at 20/30 sessions. Do not tune cutoffs on the results.
- Both periods have already been inspected in other experiments. This is an
  exploratory stock study, not untouched validation, a Qwen A/B test, an
  options backtest, an earnings-only study, or a portfolio test.

## Reproduction and provenance

- Command:

  ```powershell
  python -B -m scripts.analyze_pre_drop_sma_slope exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv --output exports/pre-drop-sma-2026-12-02.json
  ```

- Revision `94ef439f8df1f18d256c6239edeba65e6df623ec`, dirty with the SMA
  calculation, cache fix, widget removal, and analysis uncommitted. Python
  3.14.3, pandas 2.3.3, NumPy 2.5.1. No new Alpaca or Qwen calls.
- Input SHA-256: `events_with_sector.csv`
  `7bbd2c38f39397908bbd06beb785496a4f9c3be7a34b5f0e0cf23e37ca0f90c6`;
  `daily_bars.csv`
  `78cc73c37375c078e5f7ed8ee3808ea13c8e617c730f1d34515c7ae16292e5fc`.
- Aggregate output SHA-256:
  `b05558ad3e8695a73976b5926ea17575f52efebe86f54b309ea567ea5b88596a`.
  The full-precision JSON stays in ignored exports, with key aggregates
  preserved here. No private backup was created or verified.
- Analysis script SHA-256:
  `85a8676eab73fa0c83cd7a144fc210c7594bd6755f8d0ada3dc7b642a0475e83`.
  Verified each signal's prior date and close-to-close return against the
  saved bars using the prior z-score analysis guard. Tests cover the
  exact SMA window, pre-drop inclusion boundary, missing history, and
  applying older cutoffs to recent scores. All 112 tests passed. A Streamlit
  smoke test confirmed results still render without the widget or extra fetch.

## Results

Of 2,020 events, 1,961 had all 70 pre-drop closes (1,267/1,323 older and
694/697 recent). The older slope cutoffs were −2.1201%, +1.1235%, and +4.7809%.
Q4 is at least +4.7809% (using the full-precision cutoff).

| Period | Quartile | Events | Median SMA slope | 20-session median return | 30-session median return | 30-session recovery |
|---|---|---:|---:|---:|---:|---:|
| Older | Q1 | 317 | −4.67% | +5.24% | +7.47% | 65.6% |
| Older | Q2 | 316 | −0.47% | +1.03% | +1.70% | 40.5% |
| Older | Q3 | 317 | +2.69% | +1.78% | +0.77% | 43.2% |
| Older | Q4 | 317 | +7.67% | +3.15% | +2.58% | 57.4% |
| Recent | Q1 | 207 | −5.28% | +0.72% | +0.13% | 50.2% |
| Recent | Q2 | 130 | −0.47% | +0.54% | +0.62% | 45.4% |
| Recent | Q3 | 123 | +2.90% | +0.21% | −0.53% | 55.3% |
| Recent | Q4 | 234 | +9.58% | −0.92% | +0.14% | 56.4% |

Primary matching retained 505 of 551 Q4 events. Adding the z-score band
retained 442. Paired differences below are Q4 minus control.

| Match | Period | Pairs | 5-session | 10-session | 20-session | 30-session | Q4 vs control recovery |
|---|---|---:|---:|---:|---:|---:|---:|
| Primary | Older | 294 | +0.86 pp | +0.12 pp | +2.35 pp | −0.32 pp | 59.9% vs 49.0% |
| Primary | Recent | 211 | +0.76 pp | +0.13 pp | −2.19 pp | −1.69 pp | 59.7% vs 54.5% |
| Same z-score band | Older | 260 | +0.61 pp | +0.25 pp | +1.74 pp | −0.54 pp | 58.8% vs 54.2% |
| Same z-score band | Recent | 182 | −0.03 pp | +1.06 pp | +0.25 pp | +1.31 pp | 58.2% vs 52.2% |

Both primary 30-session descriptive 95% pair-bootstrap intervals covered zero
(older −3.76 to +4.81 points; recent −3.82 to +2.35). The 30-session
10th-percentile return was worse for Q4 in the primary comparison (−14.26%
vs −13.14% older and −15.56% vs −13.24% recent). In the same-z-band check,
that downside was slightly better older (−13.89% vs −14.24%) but remained
worse recent (−14.78% vs −13.29%).

## Interpretation and limitations

The top slope quartile tended to reclaim the old close more often in matched
comparisons, but the recovery-rate gap did not reach 10 points in both
periods, and post-entry returns were inconsistent. The unadjusted quartiles
also do not support a monotonic rule whereby a more positive slope is
always better. The primary result failed the prespecified follow-up criteria.

Matching controls a binary sector flag and at most a coarse z-score band,
not market regime, sector-excess magnitude, earnings, news, or company
quality. Primary matched dates were a median of 89 days apart older and 70
days apart recent. The bootstrap does not account for dependence by date or
ticker; survivorship and IEX coverage caveats are inherited from the source.

## Decision and next question

The screener widget was removed while keeping the calculator for offline
reproduction. Leave SMA slope out of the Qwen payload, scoring, and coverage.
If revisited, test recovery hit rate separately from post-entry return on
new events before running an actual Qwen payload A/B comparison.
