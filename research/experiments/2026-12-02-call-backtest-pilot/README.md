# 2026-12-02: Day-3 long-call recovery pilot

Status: **completed; initial rule missed the data-coverage threshold**.

## Question and hypothesis

Can actual historical call trade prices support a small replay of the
[stock-based trailing exit](../2026-12-02-sma-trailing-recovery/README.md)?
Do rebounds produce a positive modeled call exit after a fill haircut?
This is a data and implementation pilot, not an SMA comparison or validation.

## Protocol before viewing outcomes

- Use each period's first saved ≥5% event for AAPL, AMZN, GOOGL, META,
  NVDA, and TSLA (12 planned). No replacement by outcomes or data coverage.
  The cohort uses the saved current S&P 500 constituents, adjusted Alpaca IEX
  equity bars, complete 30-session paths and purged older/recent periods.
  Stock outcomes have been inspected; historical call outcomes for these
  selections were not previously analyzed.
- On day 3, select one standard 100-share call with 30–45 calendar DTE.
  Rank expiration closest to 37 DTE (earlier ties), then strike closest to
  the unadjusted IEX opening price (lower ties), within ±10%. Ignore current
  tradability. Verify the selected contract traded in the signal-day regular
  session; no substitute if unverified or missing the entry.
- Use the existing 10% trailing rule on adjusted stock closes, filled on the
  next morning. Close no later than the morning of the last observed session
  at least five calendar days before expiration, or the 30th session's
  morning, whichever comes first. For both entry and exit, use the opening
  trade price of the first populated option minute from 09:35 through 09:44 ET.
  A missing exit is unresolved, not a zero return.
- Report outcomes with 2%, 5%, and 10% adverse premium adjustments per side
  (5% primary), no separate commission assumption. These are hypothetical
  execution haircuts; the feed supplies trade prices, not historical bids
  and asks. Report coverage, median/mean, wins, worst result and whether the
  stock reclaimed its old close while the position was active.
- Data feasibility means at least eight complete pairs of entry/exit trades.
  Do not infer a trading edge from this small liquid-ticker convenience sample,
  or change the app, scoring, or Qwen.

## Reproduction and provenance

- Run from the repository root:

  ```powershell
  python -B -m scripts.backtest_historical_calls exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv exports/call-backtest-2026-12-02
  ```

- Revision `94ef439f8df1f18d256c6239edeba65e6df623ec`, dirty with the pilot and
  prior work uncommitted; Python 3.14.3. Sample inputs are the
  [trailing-stop study's stock files](../2026-12-02-sma-trailing-recovery/README.md),
  with hashes repeated in the run summary. 49 read-only Alpaca market responses.
- Ignored output directory above: `summary.json` SHA-256
  `1245e6ac607c071e733db319fbd7ffae07929e38b5b7314d9e345e997ba0598b`;
  `market_responses.json`
  `ee53d652439bdc2525cb696deb251cc1ecd1d923e0f88d0450dbf183bfb981ec`;
  `trades.json`
  `44ed2f4681ef4f604c84d8a3de2deb522bf5025c48305a6f5c50a91842370420`.
  Use `--archive` pointing to the saved responses for offline replay. No
  headers or credentials were archived; private backup not verified.

## Results

Three of 12 round trips priced, all in the older period. Eight selections
lacked a signal-day print and one exit was unresolved. All three completed
trades exited on the stock trailing stop without the stock reclaiming its
old close. With the primary haircut: 0/3 wins, −92.03% median, −85.39% mean,
−96.70% worst. These are three priced observations, not strategy estimates.

## Interpretation and limitations

Retrospective catalog ranking picked eight calls without a signal-day print,
so listing availability and actual activity could not be distinguished.
The coverage failure and omission of every recent event preclude conclusions.

## Decision and next question

No app or model changes. Preserve this snapshot. The
[pre-entry verification rerun](../2026-12-02-call-preentry-contract-selection/README.md)
tests the same events with the known-to-have-traded filter applied before
ranking contracts.
