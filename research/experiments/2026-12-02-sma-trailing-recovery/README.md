# 2026-12-02: SMA slope and recovery before a trailing stop

Status: **completed exploratory replay; reused historical cohort**.

## Question and hypothesis

Does the [pre-drop 50-day SMA slope](../2026-12-02-pre-drop-sma-slope/README.md)
identify more rebounds that occur while the trade is still active? The previous
test counted any return to the old close, including recoveries after a stop
would have taken the trader out.

## Protocol before viewing outcomes

- Reuse the prior study's cohort and both sets of feature-only pairs: top SMA
  quartile versus the rest, matched on period, sector, sector-risk flag, and
  bounded differences in raw drop and date; the second match also holds z-score
  quartile constant. Freeze the exact previous SMA and z-score cutoffs and
  verify pair counts and inputs against the prior aggregate. Preserve the
  original purged split and complete 30-session, non-overlapping windows.
- Adjusted Alpaca IEX daily stock bars for the saved S&P 500 universe,
  September 2024 through the September 9, 2026 exclusive data cutoff. Enter
  at the observed day-3 open, with 10 basis points per side. No contract or
  options stop is modeled.
- Reuse the existing `trailing_close_10` research policy: a close at least
  10% below the highest close observed since entry (initially entry open)
  signals an exit at the next session's open; otherwise exit at session 30
  close. No target exit or same-day high/low assumptions.
- Recovery means a close at or above the pre-drop reference close, observed
  before the stop signal. If no stop triggers, the final close is eligible.
  Never count the close of an opening-exit session. Primary endpoint:
  recovery by session 20. Report 10 and 30 as secondary horizons, median
  time to first recovery among successes by 20, and net exit return,
  10th-percentile exit return, and stop frequency. Measure unfiltered
  recovery on the same pairs for context.
- Advance to a separate prospective Qwen A/B test only if the 20-session
  recovery gap favors top slopes by at least 5 percentage points in each
  primary period and by at least 3 in each same-z-score period, with at
  least 30 pairs in every comparison. These are screening criteria, not
  statistical significance tests. Any evidence of worse modeled exit
  returns is reported separately; a hit-rate signal is not an exit-return rule.
- All outcomes come from a previously studied cohort. A distinct model
  comparison needs fresh point-in-time evidence; do not change the live Qwen
  payload, weight, or coverage on the basis of this experiment.

## Reproduction and provenance

- Command:

  ```powershell
  python -B -m scripts.analyze_sma_trailing_recovery exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv exports/pre-drop-sma-2026-12-02.json exports/sma-trailing-recovery-2026-12-02.json
  ```

- Revision `94ef439f8df1f18d256c6239edeba65e6df623ec`, dirty with the prior
  SMA code and the replay uncommitted. Python 3.14.3, pandas 2.3.3, NumPy 2.5.1.
  No Alpaca or Qwen calls. No private backup created or verified.
- Input SHA-256: `events_with_sector.csv`
  `7bbd2c38f39397908bbd06beb785496a4f9c3be7a34b5f0e0cf23e37ca0f90c6`,
  `daily_bars.csv`
  `78cc73c37375c078e5f7ed8ee3808ea13c8e617c730f1d34515c7ae16292e5fc`,
  and `pre-drop-sma-2026-12-02.json`
  `b05558ad3e8695a73976b5926ea17575f52efebe86f54b309ea567ea5b88596a`.
- The ignored output JSON contains full-precision aggregates. Output SHA-256:
  `e5510f162c512e5b0e81017a8d53a3d7c8e993e4697f17ba356e9a7ea5438910`.
  Replay script SHA-256:
  `55f4b32ee35d18dc609887b08ba4da873d71c82d1d632c34626a6d4d774efe41`.
- Verified source hashes, exact cutoffs, prior match counts, and 30-session
  recovery labels. All 115 tests passed, including replay semantics for a
  next-open fill, a rebound after exit, and a time-limit recovery.

## Results

Replayed the 1,961 eligible events and reproduced 505 primary pairs and 442
same-z-score pairs. Neither recent comparison cleared the gate. Lifts and
paired differences below are top SMA quartile minus matched control.

| Match | Period | Pairs | Session-10 lift | Session-20 recovery (top vs control) | Session-20 lift | Session-30 lift |
|---|---|---:|---:|---:|---:|---:|
| Primary | Older | 294 | +5.78 pp | 50.00% vs 40.14% | +9.86 pp | +12.24 pp |
| Primary | Recent | 211 | +2.84 pp | 45.02% vs 42.65% | +2.37 pp | +1.90 pp |
| Same z-score band | Older | 260 | +1.15 pp | 48.85% vs 42.69% | +6.15 pp | +5.00 pp |
| Same z-score band | Recent | 182 | +1.65 pp | 42.86% vs 40.66% | +2.20 pp | +3.30 pp |

| Match | Period | Median sessions among hits by 20 (top vs control) | Stop rate (top vs control) | Median exit return (top vs control) | Median paired exit gap |
|---|---|---:|---:|---:|---:|
| Primary | Older | 10 vs 9 | 46.60% vs 40.82% | +2.36% vs +1.16% | +0.06 pp |
| Primary | Recent | 6 vs 7 | 75.83% vs 59.24% | −4.46% vs −2.48% | −1.64 pp |
| Same z-score band | Older | 10 vs 9 | 46.15% vs 41.92% | +1.88% vs +1.16% | +0.05 pp |
| Same z-score band | Recent | 6 vs 6 | 75.27% vs 65.93% | −4.57% vs −4.88% | +0.40 pp |

The 10th-percentile modeled exit return did not worsen in any pairing
(top-minus-control differences +0.88/+0.45 points primary older/recent,
+0.84/+0.30 same-z). Without the stop, recent 30-session recovery gaps were
+5.21 points primary and +6.04 points same-z; requiring recovery before the
stop reduced them to +1.90 and +3.30.

## Interpretation and limitations

This is a weak positive rebound marker under this rule, not a consistent
capturable return advantage. Recent stop rates were materially higher in the
top SMA quartile. Conditioning median recovery speed on successful hits does
not establish faster recovery across all events. A small number of matched
events opened at or above the old close; for comparability only closes after
entry are eligible as in the original study.

The close-observed proxy does not model actual intraday stop orders, option
premium paths or expiry, slippage beyond the fixed friction, or an exit that
activates the trail only after prior gains. Both periods are reused and the
matching caveats from the prior SMA study still apply.

## Decision and next question

Leave SMA slope out of the Qwen payload and do not run the conditional A/B
test on the strength of this replay. No app, scoring, or evidence coverage
change. If revisited, freeze the rule on new observations rather than tune
the trail on these same outcomes.
