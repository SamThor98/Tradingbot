# Stage 2 v4 forward paper tracker

Research only. No orders, no broker calls, no notifications, no Discord. Nothing here touches Schwab trading code.

## Rules (locked in commit 49941de)

Stage 2 v3 minus the 12% clean-base rule. Everything else is as locked in v3 (`research/stage2_v4_config.py` has the
full list): 60% bases, no extension cap, catalyst stand-in (5%+ gap-up or 8%+ close on >= 3x the 50-day volume within 20
sessions up to the breakout), 10-day base-high recency, all-US $10M/day universe, half at breakout + half on retest,
same stops and exits. v4 was never scored on development or holdout data; the forward record starts 2026-12-11.

**One deviation from the request.** Tranche A fills at the **next open** after the breakout day (as in every v3
backtest), not at the breakout close. The tracker runs after the close, so a close fill cannot be reached, and a
close fill would not match the locked rules. The signal-day close is recorded for reference.

## Daily command

Run on weekdays at **6:30 PM CT or later** (EODHD's bulk file for 2026-12-10 matched the per-ticker final bars at about
6:30 PM CT):

    cd /workspace/tb_v3smid/schwab_skill && /workspace/tbvenv/bin/python scripts/run_forward_paper.py

It processes every missed session since the last recorded one, so a skipped day is caught up on the next run. It is
idempotent: running it again for the same day appends nothing and makes no EODHD calls. Exit code 2 means the day's bulk
file is not ready, or the day is a market holiday that is not in the built-in list; nothing is recorded in that case.
For an unlisted holiday run with `--closed YYYY-MM-DD`.

EODHD calls per session: 3 (bulk bars, bulk splits, VIX), about 201 of the 100,000 daily API credits.

## Mirror the ledger to the Windows dashboard

The canonical tracker runs on the box. The Windows System page reads the mirror
\`D:\TradingBot\data\stage2_forward_paper\ledger\`. Every successful daily run must be mirrored immediately afterward,
including runs that caught up earlier sessions. A successful box run does not update the dashboard by itself.

1. On the box: \`python3 /workspace/stage2_forward_sync/pack.py\`. This writes \`/workspace/stage2_forward_sync/stage2_ledger.zip\`.
2. Copy that archive to the desktop, for example \`C:\Users\Sam Thoresen\tb_xfer\stage2_ledger.zip\`.
3. On the desktop, from \`D:\TradingBot\schwab_skill\`:
   \`python scripts/install_stage2_forward_ledger.py "C:\Users\Sam Thoresen\tb_xfer\stage2_ledger.zip"\`
4. Verify \`/api/job-heartbeat\` reports \`forward_tracker\` as \`ok\` for the session.

The installer verifies hashes, backs up the previous mirror, refuses to rewrite existing history, and is idempotent.
If the desktop is offline, retry this transfer; do not rerun the tracker into a different root.
Do not publish the research ledger to the public repository.

The Schwab bar refresh (\`scripts/refresh_backtest_bars.py\`) retries transient network errors. If it is still incomplete,
it exits nonzero so the Windows task "TradingBot Backtest Data Refresh" restarts it.

## Files (`/workspace/tb_forward_paper/`)

| path | content |
|---|---|
| `ledger/signals.csv` | one row per new v4 signal (first seen), with stop, base high/low, tailwind path |
| `ledger/events.csv` | `retest_signal`, `retest_cancelled`, `fill_a`, `fill_b`, `no_entry`, `exit` (price, shares, pnl, R, exit kind, hold days) |
| `ledger/positions.csv` | daily snapshot: `pending_entry`, `open`, `data_gap` with entry fill, last close, mark R |
| `ledger/runs.csv`, `warnings.csv` | one row per run (config hash, git commit, counts); data warnings and conflicts |
| `ledger/config_lock.json` | rule hash written on the first forward run; a changed config is refused afterward |
| `dry_run/` | same files for `--dry-run`; never part of the forward record |
| `data/bars/YYYY-MM-DD.parquet`, `data/splits.csv`, `data/sessions.csv` | daily overlay on the immutable us_all base |
| `data/static/` | snapshot of universe, SIC/sector map, fundamentals, so the run does not depend on `/tmp` |
| `data/etf_base/` | SPY/QQQ/VIX and sector ETF base (through 2026-12-09; later bars come from EODHD) |

The ledger is append-only. Every row has a natural key (`system`, `symbol`, `signal_date`, `event`); a key already present
is skipped, and a key whose price now differs is written to `warnings.csv` as a `conflict` instead of being overwritten.
R is on the combined position, net of 15 bps per side. The engine does not log the +2R one-third sale as its own event;
`had_partial` on the position or exit row says it happened.

## How it works

Each run rebuilds signals for the whole forward window (2026-12-11 to the as-of day) and replays them through the clean
replay engine (next-open fills, 0.75% risk, 6% heat cap, 5 new names a day by dollar volume, one-third at +2R then a
trail under the 50-day, gap stops). Fills and exits are therefore the same code the backtests used. A name whose bars
stop for 7 days or less is held as `data_gap` rather than closed.

## Adding the second system ("buy strength after news")

Define a locked spec dataclass and a `signal_fn(ctx, spec, window) -> SignalResult`, then `register_system(ForwardSystem(...))`
in `research/stage2_forward.py`. It reuses the bar store, replay engine and ledger; every ledger row carries the system
name, and the config lock is per system. Run it with `--system <name>`.

## If EODHD is canceled (around Jan 5)

The bulk call is the only paid dependency. Options, in order:

1. **Schwab daily bars from the PC refresh** through `--bars-csv`
   (`--as-of D --bars-csv bars.csv [--splits-csv splits.csv] [--vix O H L C]`, csv columns `code,date,open,high,low,close,volume`).
   This covers only about 1,491 tickers (the S&P 1500). What that loses:
   * about 96% of Sam's Fidelity winner profit and roughly 30% of the v2/v3 backtest trades were in names outside the
     S&P 1500. Those names get no new signals and no bar updates;
   * a held name that stops getting bars is marked `data_gap` for 7 days and then the engine closes it at its last close,
     which is a false exit. Before the cutoff, close or hand-track every open position outside the covered set;
   * the SIC group Stage 2 index is built from all universe members, so with about 1,500 names the group breadth and the
     "5 or more members" test degrade and tailwind flags change;
   * splits must be supplied by hand (`--splits-csv`), and VIX comes from `--vix`;
   * fundamentals stay frozen at the 2026-12-06 SEC snapshot (missing data drops a name) until a new snapshot is built.
2. Another end-of-day bulk source with all-US raw OHLCV and splits. The store only needs rows `code,date,open,high,low,close,volume`
   per session, so swapping the fetcher is a small change.

The token is read from `/home/box/secrets/eodhd/api_token.txt` at call time; it is never logged, printed, or written to the
ledger, the call log (`data/eodhd_calls.csv` has timestamp, status, path), or this repo.

## Known limits

* Fundamentals and SIC are a static snapshot (SEC extract built 2026-12-06). Filings after it are not seen, so a name
  that turns profitable later is judged on stale data. A refresh is a separate job.
* IPOs and new tickers after the snapshot are not in the universe (they would need 252 bars anyway).
* A split EODHD publishes late, or a bad print, can corrupt a bar. The tracker flags split-like one-day moves with no
  recorded split in `warnings.csv` and drops that name from that day's signals.
* The earlier backtests screened out a few known distribution events; the forward tracker does not.
