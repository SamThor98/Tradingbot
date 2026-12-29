# 14 — Independent red team

Date: 2026-12-28. Read-only review of the integrated Omega II tree. Specialist reports were not treated as evidence. Reproduction scripts and machine-readable outputs are under `%TEMP%\omega2_redteam\` and `validation_artifacts/omega2/redteam/`.

The campaign is finished. `validation_artifacts/omega2/experiments/campaign.log` ends with all eight cells aggregated, and `02_multi_era.md` reports the results. The frozen snapshot at `%TEMP%\omega2_02_snapshot` was not modified. `validate_all.py` and the full pytest suite were not run. The dashboard was not restarted.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement. The campaign primary cell `op_pit_next_open` measured PF mean 0.9987 and worst-era PF 0.7803. None of those figures is promotion evidence.

## Status

The integrated system is not correct enough to treat as a closed release. Several specialist claims hold under independent reproduction, and several do not. The findings below are the defects that survived that check.

## Checks that held

- `core/tls_get.py` keeps `CERT_REQUIRED` and hostname checks. A self-signed local certificate was rejected, and the shared context was unchanged afterward (`repro_misc.json`, `tls`).
- The Stage 2b denominator change is legitimate for live enforcement. Horizon-only and PEAD-only admits are exempt in `signal_scanner.py`, and the old 231/1142 rate counted them. The corrected 231/237 rate still fails the band. Breakout confirmation remains off unless the `breakout_confirm` strategy is selected (`repro_misc.json`, `stage2b`; `repro_final.json`, `breakout`).
- `validate_data_integrity` substitutes the bundle window only for the implicit rolling window. Configured dates and explicit input files keep their own window. A skipped run now records `passed: false`.
- SaaS presets no longer write into the shared process environment. The hosted `control_legacy_aug` profile now matches `research/env_overrides/control_legacy_aug.json`.
- A freshly rendered dashboard page loads 128 modules, all versioned, with no duplicate module identity (`importmap_browser.json`). The running process still serves the literal `__ASSET_IMPORT_MAP__` placeholder because it has not been restarted.
- On the campaign's next-open trades, reconstructing same-close from `entry_price == entry_price_ref` produced no false same-close call in windows of 3, 5, or 10 trades (`evidence2.json`, `registry`).
- New API routes checked without credentials returned 401.

## Findings

### RT-01 — P1 — Task 03 / 02

**Event-risk overlay is inert in replay, and the operator stack is labeled as if it were live.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_final.py
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\evidence2.py
```

Observed: `check_earnings_at_date` returns `earnings_date`, `had_recent_earnings`, and surprise fields. It does not return `days_since_earnings` or `days_until_earnings`. `evaluate_event_risk_for_backtest` reads only those two fields, so the new guard that ignores a report on or after the decision day never runs. In `op_pit_next_open`, all 8,751 trades carry `event_risk_action=block` and `event_risk_size_multiplier=1.0`, and every `event_risk_live_*` counter is 0. `preregistration.json` and `02_multi_era.md` describe `EVENT_RISK_MODE` as live for `operator_stack`.

Expected: a live event-risk mode either blocks or downsizes entries near an earnings date that was known before the signal, or the experiment label says the overlay did not run.

Proposed fix: populate the distance fields from the point-in-time earnings payload, or stop describing the replay as event-risk live. Rerun the operator cells after the overlay can fire.

### RT-02 — P1 — Task 03b / 02

**`research/price_source.py` chooses a series from the replay end date, and corrupted series still enter trades.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\price_probe.py
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\price_probe2.py
```

Observed:

- `NILE` resolved to `NILE1` (Blue Nile). For the window ending 2015-12-31 the source loaded `compact_eod:NILE`, whose 2015 closes are about 80,000. For the window ending 2017-12-31 the same dates were rejected as `identity_disagreement_runtime`, because the Sharadar series for `NILE1` only overlaps the later window.
- `TIVO` was `identity_unresolved` when the window ended in 2015, and loaded `compact_eod:TIVO` when the window ended in 2017.
- `RRD` closes move from 45.39 on 2015-12-16 to 0.545 on 2015-12-17 and back to 14.45 on 2016-01-04. `screen_price_quality` keeps `RRD`, `IO`, `REXX`, `WLTW`, and `ICON_OLD`. Campaign trades include `RRD`, `IO`, `ICON_OLD`, and `WLTW`.
- `_fixed_history` reads only the compact store. In `late_bull`, 302 of 689 fixed-watchlist names had no bars, and 174 of those have `us_all` history. `02_multi_era.md` discloses this gap.
- `ADS` and `BFH` share one permanent id and overlap for 559 days in `crash_recovery`. One signal date was traded under both tickers.
- Nine late-bull names, including `AA` and `ACE`, were loaded from the compact store with identity unresolved.

Expected: one security and one series for a ticker, independent of how far the replay later extends, and a series that fails a corporate-action check does not produce trades. A fixed-watchlist cell used for membership attribution should see the same available history as the point-in-time cell.

Proposed fix: resolve identity on the membership spell, not on the replay window. Require a reference series before accepting a local file. Reject a series whose split-adjusted path contains an unreversed multi-session collapse. Use verified `us_all` history on the fixed path before comparing fixed and point-in-time cells. Collapse aliases that share a permanent id before the book is built.

### RT-03 — P1 — Task 09 / 04

**The order interlock does not cover every path that can place or manage an order.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_final.py
```

Observed: while `temporary_env` held `EXIT_MANAGER_MODE=off`, `order_env_lease()` refused a new order, and `order_monitor._poll_order_status` still ran `run_exit_manager_sweep` and observed `EXIT_MANAGER_MODE=off`. The fill monitor is started from `execution.place_order` and does not take a lease.

Other paths that mutate or read process env outside the lease:

- `POST /api/challenger/run` calls `ChallengerRunner.run()`, which scans with env overrides and does not enter `research_env_scope`. The SaaS challenger route does.
- The local onboarding scan at `webapp/main.py` calls `run_scan` with no scope.
- `apply_profile_to_runtime` writes preset keys straight into `os.environ`. A profile saved during an override was restored to the override's value, and a profile applied inside an order lease changed `EVENT_RISK_MODE` to `shadow`.
- `core/plugin_mode_workbench.py` reloads a plugin mode from `.env` with no lease.
- `backtest_intelligence.apply_meta_policy_overlay` swaps `META_POLICY_MODE` and `UNCERTAINTY_MODE` directly.
- `create_pending_trade` sizes the order with `get_position_size_usd` before approval. A dashboard backtest can override `BACKTEST_POSITION_SIZE_PCT` and related keys while that sizing runs.

Expected: every live order, protective exit, and sizing read sees the operator's process env, and a research override cannot change a fill that is already in flight.

Proposed fix: take `order_env_lease()` inside the fill monitor before the exit sweep, and refuse the sweep when the lease is refused. Put challenger and onboarding scans inside `research_env_scope`. Route profile, plugin-mode, and meta-policy writes through the same interlock. Size a pending trade again inside the approval lease.

### RT-04 — P1 — Task 05 / 13a

**The data-integrity gate now passes on a frozen bundle that does not measure the current window.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_misc.py
```

Observed: the bundle window is 2025-10-30 through 2026-12-24. Prediction-market coverage on that window is 367/840 = 43.69%, above the 25% floor. The seven mega-cap technology names supply most of the matches. `validate_all` anchors the gate to that frozen window whenever no dates are configured, so later sessions are never tested. `load_default_inputs` does not check `pm_sha256`. `is_rolling_default_window` also treats an explicit `--start-date` / `--end-date` pair that happens to span 365 days and end today as the implicit window, and replaces it with the bundle window. The only previous local PM file was synthetic and is now rejected, which is an improvement. The replacement gate can still pass while current coverage is unmeasured.

Expected: a release gate either measures the requested window or fails closed. A frozen bundle is acceptable only when the report says the gate is anchored and the hash matches.

Proposed fix: verify `pm_sha256` before loading the bundle. Substitute the bundle window only when `validate_all` itself requested the implicit window. Fail, or mark the step stale, when the bundle end date is behind the latest completed session.

### RT-05 — P1 — Task 02

**The experiment comparison is not a measurement of the current tree, and several cells are not comparable with each other.**

Reproduction: read `validation_artifacts/omega2/experiments/preregistration.json`, `analysis.json`, and `fixed_watchlist_coverage_gap.json`. Diff the snapshot against the working tree.

Observed:

- The snapshot was taken at 16:51. Current `backtest.py`, `signal_scanner.py`, `sector_strength.py`, and the multi-era runner differ from that snapshot. `02_multi_era.md` says the results describe the frozen snapshot. They do not describe the code now on disk.
- Fixed-watchlist cells lose 302 names in `late_bull` because the research source does not read `us_all`. The 2x2 membership effect is therefore mixed with a coverage gap. The report discloses this and still publishes the attribution.
- Each 120-ticker chunk applies `rank_filter_v2` to its own cross-section. Drop rates vary by chunk, about 0.19 to 0.46 in the sampled eras. A full-universe rank filter would not make the same cuts.
- In `op_pit_next_open` `late_bull`, earnings history was available for 297 of 697 queried names. `02_multi_era.md` reports 10 of 512 historical-only names and sector maps for 1 of those names. The campaign coverage counters agree that historical-only inputs are nearly absent.
- `control_legacy` keeps the current `QUALITY_GATES_MODE=soft`. The September control comparison is marked `comparable: false`.
- The legacy clock is an in-memory rewrite of `_run_backtest_core`. It is a useful isolation check, and it is not the historical runner.

Expected: a comparison used to judge Omega II runs the final tree, uses the same price coverage on both sides of a membership contrast, and does not treat a chunk-local rank filter as the live book.

Proposed fix: rerun the primary cell on the final tree after RT-01 and RT-02. Do not use the fixed-watchlist cells for membership attribution until the fixed path can read the same history. Record the chunk-local rank filter as a limitation of the profit factor, not as the live ranking rule.

### RT-06 — P2 — Task 01

**Stage 2b readiness still rests on evidence rows scored with the old denominator.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_misc.py
```

Observed: the live scan snapshot recomputes to 231/237 = 97.5% and fails. The evidence log still reports `ready: true` with 83 pass scans. None of the 232 stored rows carries the corrected `compare_denominator`. A synthetic scan with 2 enforceable names and 298 exempt admits passed the comparator and satisfied readiness, because readiness still requires `stage_a_candidates >= 10` rather than an enforceable sample.

Expected: readiness uses the same denominator as the current comparator, and a thin enforceable sample cannot qualify because research admits filled the old count.

Proposed fix: recompute stored evidence rows, or ignore rows that lack the corrected denominator. Gate readiness on the enforceable count.

### RT-07 — P2 — Task 06

**`verified_same_close` is a reconstruction from a short trade sample, and the stored registry is stale.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\registry_probe.py
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\evidence2.py
```

Observed: the registry written at 22:53 UTC classifies 1,124 artifacts as `verified_same_close`. 1,099 of those rest on fewer than 10 trades. Dashboard books store 3 or 5 sample trades, and 1,050 of the same-close samples are shorter than the book's trade count. A stamp of `execution_clock=same_close` is accepted even when the sampled fills disagree with that stamp. The registry methodology id is `e3c2058b6dd8`; the current backtest methodology id is `e13b2e264e88`. Ranking and promotion eligibility are both 0, so the class is not currently promoting a book.

Expected: `verified` means the stored execution record supports the clock for the trades that produced the result. A registry used after later code changes is rebuilt first.

Proposed fix: require the sample to cover the book, or refuse verification when the sample is truncated. Let contradictory fills override a stamp. Rebuild the registry on the final tree before any dashboard label is treated as current.

### RT-08 — P2 — Task 07 / 11

**A regression test was rewritten so that missing market provenance is no longer stale.**

Reproduction: read `tests/test_cockpit_contracts.py` against `%TEMP%\omega2_baseline`. Then run the provenance section of `repro_misc.py`.

Observed: the previous test required a missing scan stamp to be stale. The new test requires `is_stale is False` and `freshness_state == "unknown"`. A scan from 2026-11-01 with no cutoff is `unknown` and not stale. Separately, a 2026-12-28 diagnostic captured at 15:00 UTC, before the close, is labeled `fresh` with the reason "Daily bar 2026-12-28 covers the latest completed session," while the cutoff records `bar_complete: false` and `last_completed_bar: 2026-12-24`.

Expected: unknown provenance stays distinguishable from fresh provenance, and a partial session bar is not described as the latest completed session.

Proposed fix: keep the old stale contract for a missing stamp, or make every consumer treat `unknown` as not fresh. Drive the fresh/stale verdict from `last_completed_bar` when `bar_complete` is false.

### RT-09 — P2 — Task 08

**Profit factor still has two incompatible meanings, and one gate can pass after dropping an unmeasured era.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_final.py
```

Observed: `backtest.py` and the multi-era runner store `"inf"` when a book has no losing trades. `validate_pf_robustness._aggregate` then reports `pf_net_mean: Infinity` and `sample_status: measured`. `phase1_overlay_sweep._summarise_per_era` drops an `"inf"` era from the mean. On a two-era book of 1.3 and `"inf"`, it returned PF mean 1.3, an empty `unmeasured_eras` list, and `passes_guardrails: true`. `core/trading_os/metrics.py` returns `None` for the same all-win book. `phase2_common.profit_factor` returns infinity and the edge audit skips that era.

Expected: one rule for a book with no losses, and a promotion or overlay gate that cannot pass while an era is unmeasured.

Proposed fix: store a null profit factor when there are no losses, and treat that era as unmeasured in every gate. Do not average infinity into a mean.

### RT-10 — P2 — Task 10

**Position-intel polling can lose a job when the token file changes, and one tenant can occupy the worker pool.**

Reproduction:

```powershell
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_misc.py
.venv\Scripts\python.exe $env:TEMP\omega2_redteam\repro_final.py
```

Observed: a job submitted under one account fingerprint was not found after the fingerprint changed, which is what a token refresh outside that job does. The local dashboard auth session refreshes on its own timer, and `10_intel.md` discloses that an external refresh orphans the polling identity. A refresh request joined an in-flight non-refresh job. While tenant A held all three workers, tenant B's job stayed `queued`. Cache keys themselves stayed separated by context.

Expected: a poll continues across a refresh of the same brokerage session, a refresh request does not return a non-refresh result, and one tenant cannot hold every worker.

Proposed fix: key the local account context on the refresh token or the account id, not on the encrypted file bytes. Do not join a refresh request to a non-refresh job. Reserve one worker, or queue per tenant.

### RT-11 — P2 — Task 09

**Runtime identity does not cover the code that a backtest stamp claims to describe.**

Reproduction: the `identity` section of `repro_misc.py`.

Observed: the backtest methodology file list excludes `research/price_source.py` and `research/runtime.py`. The scan list excludes `webapp/scan_payload.py`. `mode_config_id` hashes `os.environ` only, so a mode that lives in `.env` and was never copied into the process is recorded as blank. The running dashboard still serves `__ASSET_IMPORT_MAP__` and `__RUNTIME_IDENTITY_JSON__`. A freshly rendered page does not.

Expected: a methodology stamp changes when the research price source or the scan payload code changes, and the mode hash matches the configuration the run actually used.

Proposed fix: include the research and scan modules that the replay imports. Hash the effective configuration, not only the process environment. Restart the dashboard before treating the import map as live.

### RT-12 — P2 — Task 12

**The visual closure was measured on a server and a static tree that have since changed.**

Reproduction: compare `validation_artifacts/omega2/visual_matrix_followup.json` (`generated` with runtime tree `c854c6c6814d`, file time 17:16) with `webapp/static/app.js` (17:17) and the later static edits.

Observed: the follow-up matrix covered 80 of 160 combinations. It recorded the import-map parse error, 20 combinations with body overflow, 8 provenance truncations, light-theme contrast failures, and 37 combinations with a stale marker. `12_visual.md` marks the work fixed pending restart. The running process still serves the unreplaced import-map token, so the browser path that operators use has not been remeasured.

Expected: the visual claim is rechecked on the restarted dashboard and the final static tree, across the full width set.

Proposed fix: after the orchestrator restarts the dashboard, rerun the full matrix and treat any remaining overflow, contrast, or import-map error as open.

### RT-13 — P2 — Task 07

**The regression report's suite count does not match the stored full-suite log.**

Reproduction: read `docs/apex/omega2/07_regression.md` and the tail of `validation_artifacts/omega2/full_pytest.log`.

Observed: the report says 2,545 passed and 2 failed. The log ends `2 failed, 2739 passed, 60 warnings, 30 errors`. The 30 errors are `tests/e2e/test_route_contract.py` setup failures because the Playwright headless shell is not installed. The two remaining failures are the pre-existing `test_price_cache_sync.py` cases. Most test edits restore isolation or update a fixture to the new clock stamp. The cockpit provenance assertion in RT-08 is the edit that weakens a contract.

Expected: a closure report quotes the suite that was actually run, and an environment error is not omitted from the status line.

Proposed fix: install the Playwright browser or exclude the e2e module explicitly, then rerun and correct the report. Restore the stale-provenance assertion or document the new contract in the test name and the consumer code.

### RT-14 — P3 — Task 08

**Portfolio concentration treats a missing market value as zero.**

Reproduction: the `portfolio_missing` section of `repro_final.py`.

Observed: a book with one priced position and one position whose market value is missing reported HHI 10000, top position 100%, and position count 2. Day P/L stayed null when every value was missing. The dashboard day-P/L renderer now treats null as unavailable.

Expected: a missing market value is excluded from concentration, or the concentration result is marked incomplete.

Proposed fix: skip null market values when computing weights, and surface the count of positions that could not be valued.

### RT-15 — P3 — Task 13a

**The SaaS preset change is safe for execution, and the hosted PEAD profile is still incomplete.**

Reproduction: compare `webapp/tasks.py` hosted profiles with `research/env_overrides/*.json`.

Observed: saving a SaaS preset no longer changes the process environment used by hosted scans and orders. `control_legacy_aug` now matches its JSON file. Hosted `pead_primary_aug` still omits `PEAD_MIN_HISTORY_ROWS`, `PEAD_CACHE_HOURS`, `PEAD_WARM_HISTORY_YEARS`, `PEAD_LOOKBACK_DAYS`, and `PEAD_YF_HISTORY_FALLBACK`. The profile panel can still announce "Preset applied" before the hosted-scope notice.

Expected: a hosted research profile matches the file it claims to copy, and the confirmation text matches `runtime_applied: false`.

Proposed fix: copy the missing PEAD keys into the hosted profile, and make the success message use the hosted notice.

## Limitations

- The dashboard process was left running, so live HTML, SSE, and order paths were inspected in source and in isolated probes, not through a restarted server.
- The campaign snapshot was read and not rerun. Post-snapshot code changes were measured by diff, not by a new multi-era replay.
- Price-source probes used the local compact, `us_all`, and Sharadar stores. Those stores are ignored by git and can change.
- No live order was placed. The fill-monitor probe stubbed the broker response and the exit sweep.

## Required next action

1. Fix RT-01 through RT-05 before any Omega II result is compared with the ledger or used in a release gate.
2. Rebuild the artifact registry and recompute Stage 2b evidence after those fixes.
3. Restart the dashboard, then rerun the visual matrix and the import-map check.
4. Keep plugin LIVE blocked. The campaign primary cell does not clear PF mean 1.20 or worst-era PF 1.00, and the capped-replay re-audit is still unsigned.
