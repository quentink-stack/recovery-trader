# Research record

Start here when resuming strategy research. This index and the dated experiment
folders preserve the findings independently of a chat session.

## Current state — December 17, 2026

The original hypothesis is that some sharp one-session declines overreact to
news, creating a recovery opportunity. Our current dataset tests **all qualifying
close-to-close drops**, not specifically earnings-related drops. The main
studies use stock returns; the small call pilot below models actual option
trade prices with assumed fills.

The recovery-exit experiment improved median returns and win rates versus a
30-session hold, but reduced average returns and still suffered large losses.
It is an exploratory candidate, not a validated strategy. It did not change the
app or Qwen scoring. No unseen-data validation or portfolio simulation has been
completed for this candidate.

The sector-relative experiment found that the most company-specific quartile
was the weakest group in both reused periods, but the least-negative quartile's
strong older performance did not reproduce recently. Absolute drop magnitude
and sector-wide decline severity differ substantially across the groups, so the
result is a risk signal for further testing—not an approved score rule.

A post-hoc same-sector match kept raw stock declines within one percentage
point and preserved the adverse direction: extreme company-specific drops had
lower 20/30-session medians and recovery rates in both periods. Only 243 of 508
extreme events matched, and recent uncertainty remained wide, so this raises the
indicator to a promising risk flag but still does not authorize scoring.

The point-in-time NFCI experiment did not support the proposed tightening-risk
rule. Older 20/30-session differences were essentially flat, recent results ran
in the opposite direction, quartiles were non-monotonic, and every event occurred
while NFCI was below zero. NFCI remains inspection-only and does not authorize a
Qwen or scoring change.

The 60-session return z-score did not show a consistent directional effect
after matching on raw drop size, sector, and the existing sector-risk flag.
It remains descriptive Qwen context, with no new scoring rule.

The pre-drop 50-day SMA slope showed a higher matched recovery rate for
strongly rising trends, but returns and downside did not consistently
improve, even after matching on z-score bands. It remains offline-only.
With a 10% close-based trailing exit, the recent 20-session recovery-rate
lift shrank to about two points and missed the threshold for a Qwen A/B test.

Neither high RVOL, predominantly intraday declines, nor both together
cleared the 20-session recovery threshold before a trailing stop. High RVOL
was associated with fewer recoveries but not consistently worse net exits.
The six-band follow-up found no reliable stepwise decline. The 1.5–2x
vs 2–3x contrast persisted in matched intraday drops, but the recent
adjusted trend was weak and uncertain. The separate 2021–24 replication
failed: lower-volume recovery differences changed sign and paired exits
were worse in both periods. No scoring change.

Above 3x RVOL predicted fewer matched recoveries in all four reused periods,
but missed the 5 pp minimum in 2026 and net exit differences varied in sign.

The call pilot priced eight of 12 events after verifying contracts traded
before selection. Two priced calls won, six lost. The sample and missing
historical bid/ask data do not establish strategy profitability.

## Approved application decisions

- **December 17, 2026 — RVOL context for Qwen:** Signal volume strictly
  above 3× the prior 20-session median may corroborate independent evidence
  of weaker recovery. Ordinary or missing volume is neutral. No direct
  score adjustment, weight change or evidence coverage credit.

- **December 2, 2026 — Show the recovery-score ceiling:** Ticker research
  displays the score possible if every category were rated positive at the
  report's actual category coverage. This is display-only: the scoring
  formula, coverage, weights, and Qwen evidence are unchanged.
- **December 2, 2026 — 50-day SMA slope widget removed:** The screener preview
  was removed at the user's request. The calculation is retained for offline
  testing only. It is not sent to Qwen or used in recovery scoring or evidence
  coverage.
- **November 23, 2026 — 60-session event-return z-score for Qwen:** Ticker
  research standardizes the signal-day close-to-close return using the mean and
  sample standard deviation of the preceding 60 observed daily returns. The
  baseline ends on the reference-close session and excludes the signal day.
  Qwen receives the compact statistics as market context for distinguishing a
  routine move from a statistically unusual dislocation. This does not add
  evidence coverage, change category weights, or directly adjust the recovery
  score; abnormality alone is not evidence that a rebound will occur.
- **November 16, 2026 — NFCI inspection and experiment only:** Ticker research
  may show the latest point-in-time Chicago Fed NFCI value and four-week change
  from ALFRED. The preview is not sent to Qwen and does not affect evidence
  coverage, category weights, or recovery scoring. A pre-registered experiment
  must be reviewed before a separate scoring decision.
- **November 10, 2026 — sector-relative risk context for Qwen:** The user
  explicitly approved sending the compact stock/SPY/sector drop comparison,
  frozen `-7.3542`-point extreme-risk boundary, and 40% predictive confidence
  to Qwen. Prompt rules make the signal asymmetric: an extreme flag may support
  a negative market conclusion only with independent corroboration, while a
  non-extreme value cannot support a positive rating. The indicator adds no
  evidence coverage, category weight, or deterministic score adjustment, but
  it can affect the existing market assessment under those constraints.
- **November 10, 2026 — sector-relative preview only (superseded):** Ticker research for a
  saved S&P 500 constituent compares the signal-day stock decline with both SPY
  and the corresponding GICS sector ETF. The sector-relative value remains an
  inspection-only market feature. This evidence boundary was superseded by the
  later explicit decision above. Non-constituents remain without an inferred
  sector benchmark rather than receiving a guessed classification.
- **November 10, 2026 — readable news only:** Headline-only discoveries remain
  visible as research leads but are excluded from the Qwen payload, news
  evidence coverage, and recovery-score contribution. News coverage now uses
  validated excerpt count (60%), distinct readable publishers (25%), and
  readable-article freshness (15%). Three recent excerpts from three publishers
  provide full news coverage; undated or older excerpts receive less freshness
  credit. This is an approved evidence-quality rule, not an experimental return
  finding.

## Experiments

| Record | Status | Main finding |
|---|---|---|
| [2026-12-17: Extreme RVOL](experiments/2026-12-17-extreme-rvol/README.md) | Exploratory, both datasets reused | 929 pairs; fewer recoveries above 3x but mixed returns. |
| [2026-12-17: RVOL earlier-history replication](experiments/2026-12-17-rvol-earlier-history/README.md) | Previously untested dates for RVOL | 264 intraday pairs failed the frozen recovery and exit criteria. |
| [2026-12-17: RVOL ranges](experiments/2026-12-17-rvol-ranges/README.md) | Exploratory; reused outcomes | Recovery weakened around 2x, not at every matched step. Recent adjusted intervals included zero. |
| [2026-12-17: RVOL and intraday composition](experiments/2026-12-17-rvol-intraday/README.md) | Exploratory; reused outcomes | High RVOL hurt matched recovery rates; intraday lift faded by session 20 recently. Neither combined nor individual tests passed. |
| [2026-12-02: Call pilot with pre-entry verification](experiments/2026-12-02-call-preentry-contract-selection/README.md) | Exploratory; same pilot events | Eight priced round trips; both stock recoveries produced modeled gains, but six trades lost. |
| [2026-12-02: Initial long-call pilot](experiments/2026-12-02-call-backtest-pilot/README.md) | Exploratory; initial coverage check | Three of 12 priced; pre-entry activity needed to be checked before ranking contracts. |
| [2026-12-02: SMA slope and recovery before a trailing stop](experiments/2026-12-02-sma-trailing-recovery/README.md) | Exploratory; reused outcomes | The recent stop-adjusted recovery lift was too small to trigger Qwen testing. |
| [2026-12-02: Pre-drop 50-day SMA slope](experiments/2026-12-02-pre-drop-sma-slope/README.md) | Exploratory; reused outcomes | Strong prior slopes did not show consistent matched return or downside improvement, including after controlling for z-score band. |
| [2026-12-02: Event-return z-score and dip recovery](experiments/2026-12-02-event-return-z-score/README.md) | Exploratory; reused outcomes | Matched return direction reversed across periods, and the recent matched recovery-rate gap was zero. |
| [2026-11-16: Point-in-time NFCI and dip recovery](experiments/2026-11-16-nfci-recovery/README.md) | Exploratory; reused outcomes | The adverse tightening hypothesis failed; recent results reversed direction and the sample never entered an above-zero NFCI regime. |
| [2026-11-10: Raw-drop-matched sector-relative outcomes](experiments/2026-11-10-sector-relative-matched-drops/README.md) | Post-hoc exploratory; all outcomes already inspected | Extreme drops remained weaker after same-sector raw-drop matching, but match coverage and recent precision are insufficient for scoring. |
| [2026-11-10: Sector-relative drops](experiments/2026-11-10-sector-relative-drops/README.md) | Exploratory; data already inspected | Extreme company-specific drops were weakest; no stable monotonic rule, with raw-drop severity confounding the groups. |
| [2026-09-09: Recovery exits](experiments/2026-09-09-recovery-exits/README.md) | Exploratory; data already inspected | Recovery exits looked steadier by median/win rate; large losses and lower mean returns remain. |

The [detailed findings](../docs/market-consistency-findings.md) explain the first
run. The dated folder holds its machine-readable aggregate results and provenance.

## Pending work

The top-level [TODO.md](../TODO.md) is the single backlog for research and
application improvements. This file records completed findings and experiment
history rather than maintaining a second task list.

## What belongs where

- **Commit:** this index, dated notes, small aggregate result CSVs, methodology,
  manifests, analysis code, and tests.
- **Local/private backup:** raw bars, event-level data, individual simulated
  trades, and other large outputs under `exports/`. These remain Git-ignored.
- **Never add to research records:** API keys, config secrets, account data,
  authentication responses, private logs, or absolute user-specific paths.

The current raw files have **not** been backed up outside this workspace by this
workflow. Copy the two specific export directories listed in the experiment
record to a private backup location if exact reruns must survive loss of this
computer. Do not copy the whole project/config directory for this purpose.

A manifest's hash identifies the exact input, but is not a backup of that input.
Downloading again may yield revised prices or a changed universe. A future clone
can inspect committed results without raw files; recomputation needs the original
raw files restored under the documented relative paths.

## Saving the next experiment

1. Before running it, create a new dated folder with a descriptive suffix and
   copy [EXPERIMENT_TEMPLATE.md](EXPERIMENT_TEMPLATE.md) to its `README.md`.
   Write the hypothesis, fixed parameters, evaluation window, and success/failure
   criteria before inspecting new outcomes.
2. Run the analysis into a **new** local export directory. Keep prior runs intact.
3. Review and copy only its small aggregate results into the dated record.
   Preserve numeric precision and missing values. Keep raw data out of Git.
4. Record relative input/output locations, source dates/feed/universe, exclusions,
   exact commands, implementation revision (and dirty state), and SHA-256 hashes.
   Capture the code revision at run time for future experiments. If it was not
   captured, say so rather than inventing one.
5. Write findings and limitations, including negative outcomes. Mark whether the
   data had already been seen, and list the next unresolved question.
6. Update this index. Review `git status --short`, then stage only the intended
   record/code/test files. Check the staged diff for sensitive material before
   committing. Do not force-add ignored exports or credentials.

Use a separate record for a rerun or correction and link it to its predecessor.
Git preserves the notes/results only after you commit them; pushing or another
backup is needed to preserve that commit off this computer.
