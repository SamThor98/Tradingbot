# 03 Temporal integrity and look-ahead elimination

Date: 2026-12-28

## Status

Partial. The replay path in `backtest.py` and the forensic, earnings, SEC and PIT-fundamental helpers now apply explicit as-of rules. Residual leaks remain in modules outside this assignment and in stored artifacts. No promotion claim is made. `signal_edge_ledger.json` still reports `plugin_live: regime_v2_only`.

## As-of rules now in force

- A replay decision is made at the signal session close (16:00 ET). A next-open fill happens at the next session open (09:30 ET).
- Date-only fundamentals, earnings announcements and SEC filings used by the replay must be dated strictly before the signal day.
- Forensic input without a qualifying filing is withheld. The candidate keeps trading with empty forensic fields, and `diagnostics.forensic_pit_unavailable` records each occurrence.
- `price_quality_excluded` stays a retrospective diagnostic. Entries are blocked only from `block_date` onward.

## Audit

| Dependency | Status | Evidence |
|---|---|---|
| OHLC observations in replay | as-of | backtest.py slices df.iloc[:idx+1]; next-open fills read only that session's open. |
| Final liquidation | leak fixed | backtest.py could liquidate a position filled on the last session at the following bar when the frame extended past end_date. Now clamped to the final replay session. |
| Exit-manager plan horizon | leak fixed | Exit-manager plans are now computed on bars through the final replay session only. |
| Weekly and monthly bars | as-of | core/horizon_strategies.py drops the incomplete trailing period and receives the replay session close as now. |
| Moving averages, ATR, volume averages | as-of | stage_analysis.add_indicators and stage2_mask are trailing. research/feature_engine.window_asof truncates at asof. |
| Forensic snapshots in backtest | leak fixed | backtest.py no longer calls compute_forensic_snapshot. sharadar_research.forensic_snapshot_asof uses ART rows filed strictly before the signal day. Missing input is withheld and counted in diagnostics.forensic_pit_unavailable. |
| Forensic history availability | residual | data/pit_forensic_art.json does not exist, so current replays carry no forensic values. Historical trades and research/feature_registry.json still label forensic_sloan pit_safe. |
| Sharadar PIT fundamentals join | leak fixed | research/pit_fundamentals.py anchors on signal_date when present, so a next-open trade does not see filings from the signal day. |
| Insider Form 4 windows | leak fixed | A ticker whose only Form 4 rows were in the future previously turned historical NaN into 0. Coverage now requires a filing before the decision. |
| Sharadar ART as-of lookup | leak fixed | sharadar_data.art_row_asof no longer falls back to calendardate or accepts undated rows. SharadarPITAdapter.fundamentals_asof excludes same-day filings, future daily rows, and 13F holdings inside the 45-day filing lag. |
| Conviction v3 fundamental book | leak fixed | research/conviction_entry.build_book_from_frames stamped a restated state with an earlier filing date. Each state now carries the filing day that produced it. |
| SEC filing availability in backtest | leak fixed | sec_enrichment.pit_business_from_filings now uses filings dated strictly before the signal day. |
| SEC companyfacts books | residual | research/sec_eps_book.py, sec_balance_book.py and conviction_entry.FundamentalBook expose a filing on its own filing date. Existing tests lock that contract. |
| Earnings announcements | leak fixed | earnings_signal.check_earnings_at_date drops fiscal-period-end rows (5,775 of 88,824 cached rows are Finnhub stock/earnings) and uses announcements strictly before the signal day. |
| Event-risk overlay | leak fixed | backtest_intelligence.evaluate_event_risk_for_backtest ignores earnings reported on or after the decision day. Production PEAD output carries neither days_since nor days_until, so the overlay is inert in replay. |
| Index membership in backtest | as-of | MembershipBook.allows gates each session. tickers_overlapping only seeds the fetch list. |
| Index membership coverage | residual | 1,087 EODHD spells have blank starts (pre-2012-04). Named presets and explicit watchlists use present-day constituents. scripts/run_multi_era_backtest_schwab_only.py passes today's watchlist as explicit tickers, bypassing PIT membership. |
| Corporate actions | residual | Replay consumes vendor-adjusted bars and applies no adjustment itself. The methodology is now stated in data_integrity.corporate_action_adjustment_note. Absolute price floors and share counts follow the adjusted basis. |
| Corporate-event listings | leak fixed | sharadar_research.qualifying_corporate_events accepts as_of, and historical Sharadar snapshots drop later actions and events. |
| Economic data releases | residual | research/fred_regime.py uses observations before asof but reads the current FRED vintage without realtime_start. Mode is off. |
| Revised historical estimates | residual | Cached EPS estimates are the vendor's current stored values with no vintage. SEC companyfacts books apply restatements from their own filing dates. |
| Market regime classification | leak fixed | Trade regime tags now use the signal day. Previously a next-open trade was tagged with the fill day's SPY close. |
| Regime series availability | residual | sector_regime_analysis.build_spy_regime_series returns nothing when the SPY frame has fewer than 200 bars. research/regime_context falls back to retrospective era labels when features are missing. |
| Analyst revisions | as-of | estimate_revisions is disabled and always None in PIT providers. Finnhub recommendations are dossier-only. |
| Data-quality screening | leak fixed | Entries were already blocked from the confirming bar. Each price_quality_excluded record is now labeled retrospective_full_window and diagnostic_only with block_date and block_reason. screen_price_quality accepts as_of. |
| Sector ETF price quality | diagnostic-only | Sector findings are recorded and do not gate entries. |
| Universe eligibility by history length | leak fixed | The 260-bar full-window floor admitted or dropped sessions 200-258 depending on later bars. Eligibility now matches REPLAY_MIN_BAR_INDEX, and sector series are kept whenever present. |
| Provider lineage on signals | leak fixed | A cache gap that starts after the signal day no longer relabels that signal's provider. |
| Sector classification | residual | sector_strength.get_ticker_sector_etf is a present-day map. Disclosed as data_integrity.sector_map_basis. |
| Execution clock | leak fixed | Each trade now carries execution_clock, decision_at and fill_at. execution_clock_status classifies unstamped books as non-comparable. |
| Stored and multi-era execution clocks | residual | Historical artifacts remain unstamped. The multi-era runner drops execution_clock and signal_date from chunk payloads and strips entry_fill before _simulate_portfolio_equity. |
| Aggregate portfolio equity | leak fixed | _simulate_portfolio_equity no longer releases a same-session exit before a next_open entry when entry_fill is supplied. |
| Liquid funding shadow | leak fixed | Funding features are anchored to signal_date. |
| MiroFish in replay | residual | engine_analysis.MarketSimulation adds present-day Yahoo headlines and uses a present-day LLM. diagnostics.mirofish_present_day_scored counts scored candidates. The multi-era runner sets BACKTEST_SKIP_MIROFISH. |
| Advisory and prob-rank models | residual | Features come from the as-of window, but the fitted artifacts may have been trained on later data. |
| Prediction-market snapshots | residual | HistoricalSnapshotProvider accepts snapshots without updated_ts. BACKTEST_ALLOW_NON_HISTORICAL_PM can enable a live provider. |
| Research snapshot generation | leak fixed | get_sharadar_research_snapshot with an explicit asof bypasses the ticker-only cache and filters insiders, holders, actions, events and history to asof. |
| Research feature joins on entry_date | residual | research/coverage.py, infer.attach_scores_to_trades, labels.strategy_label_frame_from_trades and scripts/analyze_scan_confidence.py join on entry_date, which for next_open is the fill session. |
| Walk-forward validation | residual | research/leakage.purge_gap_mask purges 40 calendar days for 40-session labels. research/open_research fits cutoffs on all other eras, including later ones. |
| Horizon replay | residual | research/horizon_replay.py books same-day exits before open entries, lets one candidate's same-bar stop fund the next open entry, and ignores simulate_end when it is not a calendar session. |
| Clean paper replay and locked research books | as-of | research/paper_book_clean_replay.py, three_minds.py, stage2_breakout*.py and invented_edge.py use trailing features, per-day membership and next-open fills. |
| Outcome diagnostics | diagnostic-only | MFE, MAE, OHLC paths, score-stack AUC and sector-regime summaries describe realized outcomes and do not feed entries. |

## Changed files

- `backtest.py`
- `backtest_intelligence.py`
- `sp1500_membership.py`
- `earnings_signal.py`
- `alphavantage_data.py`
- `sec_enrichment.py`
- `sharadar_data.py`
- `sharadar_research.py`
- `research/pit_fundamentals.py`
- `research/providers/sharadar_pit.py`
- `research/conviction_entry.py`
- `tests/test_omega2_temporal.py`

The PIT forensic helper lives in `sharadar_research.py` because `tests/test_sharadar_dashboard.py` forbids Sharadar references in `forensic_accounting.py`. No new config getter was needed.

## Evidence

- Required suite (`tests/test_next_open_clock.py`, `tests/test_no_lookahead.py`, `tests/test_backtest*.py`, `tests/test_wave3_membership.py`, `tests/test_omega2_temporal.py`): 257 passed. Log: `validation_artifacts/omega2/03_temporal_pytest.log`.
- Related earnings, SEC, Sharadar, PIT and membership tests: 226 passed, 1 failed. `tests/test_sec_filing_archive.py::test_backfill_refuses_a_placeholder_user_agent` exercises `backfill_filing_archive`, which this change did not touch. Log: `validation_artifacts/omega2/03_temporal_related_pytest.log`.
- `python -m ruff check` on the changed files passed. Formatting was applied only to modified regions.
- Machine-readable audit: `validation_artifacts/omega2/03_temporal_audit.json`.

## Limitations

- No historical backtest was rerun, so the profit-factor effect of these changes is unmeasured. Removing present-day forensic flags changes composite and rank scores, and the earnings rules remove some PEAD observations.
- Lowering the history floor from 260 bars to 201 admits short-lived series that were previously dropped.
- Optional PIT forensic history is read from `data/pit_forensic_art.json`, a JSON object of ticker to Sharadar ART rows. That file is not provisioned.
- The replay-level metamorphic tests stub the Stage 2 and VCP gates through the shared fixture. Indicator and Stage 2 causality is checked separately on the real functions.

## Required next action

1. Carry `execution_clock`, `signal_date` and `entry_fill` through `scripts/run_multi_era_backtest_schwab_only.py`, and apply per-session PIT membership there.
2. Re-key research feature and score joins from `entry_date` to `signal_date` for next-open trades.
3. Fix the ordering and `simulate_end` handling in `research/horizon_replay.py`.
4. Disable present-day news and LLM scoring for MiroFish in replay.
5. Provision PIT forensic history if forensic input is wanted in research, and correct the `forensic_sloan` registry flag.
6. Rerun the multi-era baseline under the stamped clock before comparing results.
