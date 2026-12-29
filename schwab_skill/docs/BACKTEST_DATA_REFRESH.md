# Backtest data refresh

Keeps `D:\TradingBot\data\eodhd\compact\` current without EODHD and feeds the Stage 2 v4 forward paper tracker on the box.

## Daily bars: `scripts/refresh_backtest_bars.py`
- Task: **TradingBot Backtest Data Refresh**, weekdays 5:30 PM CT, `.venv\Scripts\pythonw.exe scripts\refresh_backtest_bars.py`.
  Runs only while Sam is logged in (a missed run is caught up by the next one).
- Universe (about 3,030): active S&P 400/500/600 spells (`membership_spells.csv`), active Russell 3000 holdings
  (`membership_russell3000.csv`, from iShares IWV), `refresh/extra_universe.csv` (the tracker's liquid names in neither index,
  generated on the box by `scripts/export_tracker_universe.py`), the 11 sector ETFs, SPY, QQQ and VIX (`$VIX`).
- Source: Schwab market data, read-only, through `market_data.get_daily_history_with_meta` (`SCHWAB_ONLY_DATA=true`, no yfinance
  fallback). One call per ticker that is behind the last completed session, throttled to 90 requests per minute
  (`SCHWAB_MARKET_MAX_RPM`; the client also retries 429/5xx with backoff). A full pull is about 35 minutes (one call per
  ticker), so it finishes near 6:05 PM CT; `--deadline 18:20` stops starting calls after 6:20 PM and the rest is picked up the
  next run. Existing files are processed first and first-time backfills last. Measured: 1,359 first-time backfills (history to
  2011-01-01) plus 174 appends took 18 minutes on 2026-12-11.
- Never refreshes OAuth tokens (the running bot owns the single-use refresh token); it re-reads `tokens_market.enc`. It aborts
  after 15 consecutive failures and says so in `status.json`.
- Files: S&P names in `eod\<CODE>.parquet`, every other name in `eod_extra\<CODE>.parquet` (so `eod\` stays the S&P set).
  Only dates after a file's last bar are appended, with a 10-day overlap fetched for checking. Idempotent, atomic writes.
- Overlap check (close vs stored): a clean split (the same ratio on every pre-split day, seen twice or with a post-split day) is
  re-adjusted in the file, original kept in `refresh/readjust_backups/`, ratio written to `refresh/splits_detected.csv` and to
  the export's `splits.csv`. A constant dollar difference before an ex-date is a Schwab special-dividend back-adjustment: stored raw
  bars stay, new bars are appended, the case goes to `refresh/dividend_adjustments.csv`. Anything else over 2% is flagged in
  `refresh/readjust_flags.json` and not appended (today's Schwab bar is still exported). Open flags on 2026-12-11: LB and NU
  (the stored S&P-era file is a different security under the same ticker; ticker reuse).
- Price basis: open/high/low/close split-adjusted, not dividend-adjusted; new bars have `adjusted_close = close`.
- Outputs in `compact/refresh/`: `status.json` (last run, universe by source, tickers updated, failures, flags, splits, dividend
  adjustments, stale actives, export manifest, runtime), `refresh.log`, `readjust_flags.json`, `symbol_overrides.json`
  (BRK-B to BRK/B), `splits_detected.csv`, `dividend_adjustments.csv`.

## Tracker export
After the pull the script writes `compact/export/<session>/` and `C:\Users\Sam Thoresen\tb_export\<session>.zip`:
- `bars.csv`: `code,date,open,high,low,close,volume` (the tracker's `--bars-csv` format, EODHD-style codes such as BRK-B)
- `splits.csv`: `code,ratio` (new shares per old; the tracker's `--splits-csv`)
- `vix.json`: `{"open","high","low","close"}` (the tracker's `--vix O H L C`)
- `manifest.json`: rows, universe size, missing count, sha256 of `bars.csv`
The last 5 sessions are re-exported when missing, and `tb_export` keeps 10 sessions. `tb_export` is inside the home folder, which
is the only place `CopyToBox` can reach. The box side (6:45 PM routine) copies `<date>.zip` to `/workspace/uploads/tb_export/`,
runs `scripts/ingest_schwab_export.py`, then `scripts/run_forward_paper.py`. Cutover to this export: **2027-01-08**
(see `docs/STAGE2_V4_FORWARD_PAPER.md` on the tracker branch).

## Membership: `scripts/check_index_membership.py`
- Task: **TradingBot Backtest Membership Check**, Saturdays 10:00 AM CT.
- S&P 500/400/600: compares the Wikipedia lists with active spells, opens and closes spells in `membership_spells.csv`,
  `membership_sp1500.csv`, `membership_sp500.csv`, `membership_sp400_sp600.csv`, `sector_map.csv` (backups in
  `refresh/backups/<timestamp>/`), and appends to `membership_changes_log.csv`. Guards: expected list sizes, at most 25 changes
  per index unless `--reconcile`. Members whose bars stop for more than 14 days are closed at their last bar
  (`refresh/closed_stale.json`).
- Russell 3000: downloads iShares IWV `latest-holdings.csv`, keeps US-listed common stock (Asset Class Equity, Location United
  States, NYSE/NASDAQ/NYSE American/Cboe), normalizes tickers (`BRK B` to `BRK-B`), and diffs against
  `membership_russell3000.csv` (`ticker,start_date,end_date,index,name`; blank start = member from the first snapshot, blank end
  = current; membership on date D means start <= D and (end blank or D < end)). The first run on 2026-12-11 created the
  baseline (2,511 names, holdings as of 2026-12-09). Adds and drops go to `membership_changes_log.csv` with the holdings date,
  and every download is kept as `refresh/iwv_snapshots/IWV_<holdings date>.csv` (with weights). Guards: 2,000 to 3,300 names;
  more than 450 changes in a week (the June reconstitution can be large) is not applied unless `--reconcile`.
  The S&P 1500 list is kept as before.

## Manual runs
`.venv\Scripts\python.exe scripts\refresh_backtest_bars.py [--tickers AAPL MSFT] [--dry-run] [--no-export] [--no-deadline]`
`.venv\Scripts\python.exe scripts\check_index_membership.py --dry-run`
Tests: `.venv\Scripts\python.exe -m pytest tests\test_backtest_data_refresh.py`
