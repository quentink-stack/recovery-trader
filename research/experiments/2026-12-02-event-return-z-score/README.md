# 2026-12-02: Event-return z-score and dip recovery

Status: **completed exploratory analysis; all evaluation outcomes previously inspected**.

## Question and hypothesis

Does a more unusually negative return for the stock's own recent history add
information beyond raw drop size and the existing sector-risk flag? Both
overreaction (better subsequent recovery) and repricing (worse) are plausible.
The [raw-drop-matched sector study](../2026-11-10-sector-relative-matched-drops/README.md)
motivates separating those effects.

## Protocol before viewing z-score outcomes

- Reuse the prior 2,020-event cohort, including its purged older/recent split,
  30-session complete-window requirement, and per-ticker non-overlap rule.
  Source: saved S&P 500 constituents and adjusted Alpaca IEX daily bars;
  signal window starts September 9, 2024; data end September 9, 2026 exclusive.
- Use the at-least-5% close-to-close signal, next session's open entry,
  5/10/20/30-session net returns at 10 bps per side, close-based recovery to
  pre-drop close within 30 sessions, and worst low relative to entry.
- Recompute the signed z-score from 60 prior observed close-to-close returns
  using sample standard deviation. Exclude the event return. Exclude events
  lacking a full finite, nonzero-variation baseline; report exclusions.
- Freeze quartile cutoffs using only older eligible z-scores. Assess quartiles
  descriptively, then match the most negative quartile to Q2–Q4 without
  replacement within period, GICS sector, and frozen sector-risk flag.
  Require raw drop within 1 percentage point and signal dates within 180 days;
  choose scarce treatments first, then nearest drop, date, ticker, signal date.
- Compare all four horizons, recovery, and downside; inspect matched results
  separately by sector-risk flag and report sparse strata without drawing
  conclusions. For a follow-up candidate, require at least 30 pairs per period,
  the same direction with at least 2 points of median paired separation at
  both 20 and 30 sessions in each period, a recovery-rate gap of at least 10
  points in the same direction in both periods, and no conflicting 30-session
  lower-tail direction. Otherwise keep the z-score descriptive.
- This is a stock-price event study, not earnings-only, not options, and not
  a portfolio simulation. All evaluation outcomes were previously inspected in
  other experiments; the recent period is not an untouched holdout.

## Reproduction and provenance

- Command:

  ```powershell
  python -B -m scripts.analyze_event_return_z_score exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv --output exports/event-z-score-2026-12-02.json
  ```

- Revision `804047defc25f3066c75dcdc294d9f764a7b2d08`, dirty with the app
  z-score implementation and offline analysis uncommitted. Python 3.14.3,
  pandas 2.3.3, NumPy 2.5.1. No Alpaca or Qwen calls were made.
- Input SHA-256: `events_with_sector.csv`
  `7bbd2c38f39397908bbd06beb785496a4f9c3be7a34b5f0e0cf23e37ca0f90c6`;
  `daily_bars.csv`
  `78cc73c37375c078e5f7ed8ee3808ea13c8e617c730f1d34515c7ae16292e5fc`.
- Output SHA-256: `event-z-score-2026-12-02.json`
  `c8a6c1e1d37e9ae2ea8dd5ee19e890ced73d650a533e5846f10f5e2bed3fd625`.
  Full-precision aggregate JSON stays in the ignored export directory. No
  private backup was created or verified. The tables below retain the main
  aggregates.
- Analysis script SHA-256
  `b4e8042d38e04571ec4fa03122369043f7c8ff6735d07f129fcb3e7e78556802`;
  reused matcher SHA-256
  `37361800991a5988f2be9583be212670f8c1fbf5c020cff270a9431d21728016`.
- Verified each cohort signal date, pre-event reference date, and raw return
  against the saved bars. A parity test checks the app calculation and missing
  and constant baselines. Tests cover frozen cutoffs and exact risk-flag
  matching. Full suite: 107 tests passed.

## Results

Of 2,020 events, 1,987 had a usable baseline (1,292/1,323 older, 695/697
recent). Older cutoffs were −5.2622, −3.7834, and −2.6950. Q1 is the most
negative. Recovery means reclaiming the pre-drop close within 30 sessions.

| Period | Quartile | Events | Median raw drop | Sector risk flagged | 30-session median return | 30-session recovery | 30-session return p10 |
|---|---|---:|---:|---:|---:|---:|---:|
| Older | Q1 | 323 | −9.68% | 53.87% | +2.59% | 27.86% | −12.55% |
| Older | Q2 | 323 | −6.92% | 21.67% | +1.54% | 47.99% | −10.86% |
| Older | Q3 | 323 | −6.11% | 14.55% | +2.03% | 58.51% | −14.62% |
| Older | Q4 | 323 | −5.99% | 10.22% | +5.43% | 72.45% | −16.32% |
| Recent | Q1 | 85 | −11.14% | 82.35% | +0.15% | 24.71% | −12.34% |
| Recent | Q2 | 111 | −7.28% | 39.64% | −3.70% | 27.93% | −14.54% |
| Recent | Q3 | 175 | −6.14% | 17.14% | −1.34% | 48.57% | −15.11% |
| Recent | Q4 | 324 | −5.80% | 10.19% | +4.02% | 70.06% | −15.48% |

Matching retained 245 of 408 Q1 events (196/323 older, 49/85 recent). Median
absolute raw-drop gaps were 0.17 and 0.12 points; calendar gaps were 64 and
80 days, respectively.

| Matched period | Pairs | Median paired 5s | 10s | 20s | 30s | Q1 vs control recovery |
|---|---:|---:|---:|---:|---:|---:|
| Older | 196 | +0.26 pp | −0.16 pp | −0.94 pp | −1.78 pp | 34.18% vs 53.57% |
| Recent | 49 | +1.08 pp | +1.68 pp | +3.88 pp | +5.17 pp | 30.61% vs 30.61% |

Paired differences are Q1 minus control. The descriptive 95% pair-bootstrap
intervals at 30 sessions crossed zero: −4.66 to +0.81 points older, −0.68 to
+9.51 recent. Q1's 30-session p10 was less negative in both matched periods
(−9.57% vs −13.76% older; −11.00% vs −17.67% recent).

Within the sector-risk-flagged stratum, the 30-session paired difference
reversed from −3.26 points (67 older pairs) to +5.90 (35 recent). Unflagged
pairs were negative in both periods (−1.34 and −2.39 points), but the recent
unflagged sample was only 14 pairs.

## Interpretation and limitations

Unmatched recovery rates look compelling, but the lowest z-score group had
substantially deeper raw drops and more sector-risk flags. A deeper drop
also leaves a higher hurdle for reclaiming the old close. After matching,
the recent recovery gap vanished and the median return direction reversed.
The study failed the predeclared follow-up criteria. Neither the unmatched
recovery rates nor the recent upside support a directional rule.

Matching dropped 40% of Q1 events and controls the existing risk flag, not
continuous sector excess, earnings/news, or regime. Bootstrap ranges do not
account for dependence across tickers and dates. Current membership and IEX
feed limitations remain. The z-score describes distance from a recent
baseline; it is not a tail probability or a calibrated recovery probability.

## Decision and next question

Keep the existing Qwen input descriptive. Do not add a cutoff, score weight,
or evidence coverage credit based on these results. If revisited, freeze the
comparison on genuinely new events (or prospective trials), rather than tune
the window or threshold on these same outcomes.
