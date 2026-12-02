# 2026-12-02: Call pilot with pre-entry contract verification

Status: **completed exploratory pilot; same convenience sample**.

## Question and hypothesis

Can we price more of the same 12 discarded-or-completed events by selecting
from calls with evidence of trading before entry? The
[initial pilot](../2026-12-02-call-backtest-pilot/README.md) ranked contracts
from a retrospective catalog before checking that the selected contract
actually traded on the signal date.

## Protocol before viewing corrected-run outcomes

- Keep the same 12 events, costs, DTE range, strike/expiry ranking, entry and
  exit windows, stopping rule, and reporting. Use a separate output directory.
- Before ranking candidates, request signal-date daily option bars and retain
  only contracts with positive traded volume from that date. No fallback if
  the selected call lacks an opening-window print on entry or exit.
- Success is still at least eight priced round trips. The initial three call
  outcomes have already been inspected; this rerun changes eligibility and
  tests data coverage, not strategy profitability or Qwen scoring.

## Reproduction and provenance

- Command:

  ```powershell
  python -B -m scripts.backtest_historical_calls exports/sector-relative-20261110-144044-607631/events_with_sector.csv exports/market-analysis-20260909-152502-884305/daily_bars.csv exports/call-backtest-prevalidated-2026-12-02 --prevalidate-contracts --seed-archive exports/call-backtest-2026-12-02/market_responses.json
  ```

- Revision `94ef439f8df1f18d256c6239edeba65e6df623ec`, dirty with the pilot
  and prior research uncommitted; Python 3.14.3. Source stock file hashes are
  the same as in the [trailing-stop study](../2026-12-02-sma-trailing-recovery/README.md).
  79 unique read-only responses after adding 30 to the original 49-response
  archive. No order or Qwen calls. No private backup was verified.
- Ignored output directory above: `summary.json` SHA-256
  `b4a73be76f87fa05dc3172b236f4e832b1348c080c99f380e2d97d0b5510bbd7`;
  `market_responses.json`
  `4aad9ce3073c8330237ca55091f1e46f5faa30fae892c609736de0b8a69a48a5`;
  `trades.json`
  `e3a055350ecdbdcc6bbb3ff6cd77152276cf24b16fd90043aed7bbeb303fd4db`.
  Script SHA-256
  `185bd1499dc6f54cbbc4715261b412e8faac641d1de2bf1da1bb63b1b509b5f4`.
- Offline replay with `--archive` pointed at the corrected archive and a
  new output directory reproduced summary and trade files byte for byte.
  All 120 tests passed, including date/volume gating, pagination, contract
  ranking, fill-window bounds, expiration cutoff and missing exit handling.

## Results

Eight of 12 completed (three older, five recent); three did not have entry
prints in the fixed window and one entered but could not be priced at exit.
Median entry DTE was 35.5, and median exit session was 20 (entry counts as one).
Three priced exits were stock-triggered; five were forced by the DTE cutoff.

| Adverse premium adjustment per side | Wins | Mean | Median | Worst | Best |
|---|---:|---:|---:|---:|---:|
| 2% | 2/8 | −10.96% | −71.15% | −96.49% | +265.10% |
| 5% | 2/8 | −16.16% | −72.83% | −96.70% | +243.81% |
| 10% | 2/8 | −24.18% | −75.43% | −97.01% | +210.91% |

At 5% per side, both stocks that reclaimed the old close before exit had
positive call returns (+105.55%, +243.81%); both were DTE-cutoff exits.
All six priced trades that did not reclaim the close lost money (−85.13%
median). Do not treat the unpriced exit as either a win or a loss.

## Interpretation and limitations

Actual contract trades make the analysis possible, but historical spreads and
executable prices are unknown. A first minute trade plus a haircut is a model,
not a bid/ask fill. Calls can lose much more than the underlying percentage
move; this rule controls the stock path, not the option premium. Sample size,
liquid-name selection, missing prints and an unresolved exit prevent inference
about population win rates or profitability. No sector/SMA or Qwen conclusions.

## Decision and next question

The corrected selection passed the coverage gate, not a trading-performance
gate. Keep both snapshots. A next experiment would freeze the same selection
on a wider sample and use historical quotes if testing execution assumptions
or a premium-based stop. No trading, app, or scoring changes.
