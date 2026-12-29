# 17 — Red-team recheck

Date: 2026-12-28. Recheck of RT-01 through RT-15 from `14_red_team.md` against the current tree. RT-05's v2 campaign and RT-12 were excluded because they are still in progress. Specialist fix reports were read and not trusted. Every verdict below comes from an independent probe.

Read-only. The only repository writes are this report and two evidence files under `validation_artifacts/omega2/redteam/`. The dashboard was checked with GET requests only. No order was placed. `validate_all.py` and the full pytest suite were not run.

Probe scripts: `%TEMP%\omega2_recheck\recheck.py` and `%TEMP%\omega2_recheck\price_recheck.py`. Evidence: `validation_artifacts/omega2/redteam/recheck_17.json` and `price_recheck_17.json`.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement.

## Summary

| Finding | Verdict |
|---|---|
| RT-01 event-risk replay | Closed for the post-earnings window. Pre-earnings blocking is still absent in replay (see NR-02). |
| RT-02 research price source | Closed for the reported defects. One residual window dependence remains (NR-03). |
| RT-03 order interlock | Closed for the dashboard paths tested. The Discord confirm path is still outside the lease (NR-01). |
| RT-04 data-integrity gate | Closed. |
| RT-05 experiment comparison | Not rechecked. The v2 campaign is still running. |
| RT-06 Stage 2b readiness | Closed. |
| RT-07 artifact registry | Closed for the reconstruction rules. The rebuilt registry is already stale (NR-04). |
| RT-08 provenance staleness | Closed. |
| RT-09 profit-factor gates | Closed in the gates named. The artifact registry still averages past an unmeasured era (NR-05). |
| RT-10 position intel | Closed. |
| RT-11 runtime identity | Closed. |
| RT-12 visual closure | Not rechecked. Being remeasured. |
| RT-13 regression report | Still open. |
| RT-14 portfolio concentration | Closed. |
| RT-15 hosted PEAD preset | Closed. |

## RT-01 — Event-risk replay

Reproduction: `recheck.py`, section `rt01_event_risk`. An earnings frame with a report on 2024-03-28 and a later row on 2024-04-03 was served through `check_earnings_at_date`, then passed to `evaluate_event_risk_for_backtest` in live mode.

Observed: `days_since_earnings` is 1 on 2024-03-29 and 2 on 2024-03-30, and the live overlay blocks both entries. On 2024-04-01 the distance is 4 and the entry is allowed. The report day itself returns no distance, so a same-day announcement is not visible. A row whose source is not in `FISCAL_PERIOD_SOURCES` still produced a distance; the filter only drops `stock/earnings` and `alphavantage/EARNINGS_fiscal_end`.

`days_until_earnings` is always null in replay, with basis `unavailable_no_schedule_vintage`. The live policy `evaluate_event_risk_policy` blocks on the nearest earnings date in either direction, using `EVENT_BLOCK_EARNINGS_DAYS` (default 2, "within +/-N days"). Replay now models only the days after a report. See NR-02.

Verdict: closed for the defect reported in RT-01. The overlay is no longer inert.

## RT-02 — Research price source

Reproduction: `price_recheck.py`, then a follow-up comparison of overlapping bars for every ticker whose result changed when the replay end date moved.

Observed:

- `RRD`, `IO`, `REXX`, and `ICON_OLD` are rejected with `unreversed_collapse`. `NILE` is rejected with `identity_disagreement_runtime` for every window tested. `AA` and `ACE` are rejected with `identity_unresolved`.
- Across five eras, 3,401 point-in-time names loaded from the compact store, 101 from `us_all`, and 147 from the Sharadar sidecar. Six series were rejected as collapsed. No loaded duplicate permanent id remained. `collapse_universe` dropped 44 aliases in `crash_recovery`, including `ADS` in favor of `BFH`.
- The fixed-watchlist path now reads `us_all`. In `late_bull`, 311 of 689 names loaded from `us_all`, and the missing count fell from 302 to 93.
- The collapse detector leaves a synthetic one-day spike, a synthetic crash that stays down, and the COVID-era series for `CCL`, `NCLH`, `RCL`, `OXY`, `M`, `AAL`, and `UAL` loaded. Genuine moves larger than 50% remain in 17 loaded series, including `GME` in January 2021.
- Window dependence: 20 tickers changed result when the end date moved past the era midpoint, excluding names whose membership starts after the midpoint. For every case where both windows returned bars, the overlapping closes agreed within a price ratio of 0.9998 to 1.0003 and a maximum daily-return difference of 0.00035. The source label changed, and the prices did not. `SBNY`, `GK`, `MDRX`, and `OMI` returned no bars for a window ending 2016-07-01 and returned Sharadar bars starting 2016-12-28 for a longer window, because the sidecar starts on 2016-12-28. That is a coverage start, not a rewritten history.
- `TIVO` returned `identity_unresolved` for a window ending 2016-07-01 and loaded `compact_eod:TIVO` for a window ending 2017-06-30. The 2016 window overlaps only the earlier spell, whose identity is ambiguous. See NR-03.

Verdict: closed for the defects reported in RT-02.

## RT-03 — Order interlock

Reproduction: `recheck.py`, section `rt03_interlock`.

Observed: while `temporary_env` held `EXIT_MANAGER_MODE=off`, the order lease and the operator mutation lease were both refused, and the fill monitor made no sweep call. After the override ended, the deferred sweep ran and read `EXIT_MANAGER_MODE=live`. A profile apply during an override was refused, the override value stayed in place, and the operator value `live` returned afterward. During a meta-policy overlay, an order lease was refused. A mutation lease was refused while an order lease was held. `ChallengerRunner.run` now enters `research_env_scope("challenger_scan")`, and the local onboarding scan enters `research_env_scope("onboarding_scan")`. Approval re-sizes an auto-sized pending trade inside the lease.

`tests/test_scan_to_execute.py::TestPendingTradeFlow` passed 10 of 10 alone, and 11 of 11 when run directly after `test_async_scan_starts_job`. The three approval failures in `validation_artifacts/omega2/full_pytest_pre_restart.log` did not reproduce in that order.

Still outside the lease: `discord_confirm.py` calls `place_order` from the confirm bot with no `order_env_lease`. See NR-01.

Verdict: closed for the dashboard paths in RT-03.

## RT-04 — Data-integrity gate

Reproduction: `recheck.py`, section `rt04_integrity`.

Observed: the refreshed bundle window is 2025-11-03 through 2026-12-28, the manifest hash matches the PM file, and the bundle holds 9,536 Polymarket rows with no synthetic rows. A tampered copy of the bundle was refused. An explicit 365-day window ending today is no longer classified as the implicit window. `validate_all` passes `--implicit-window` only for the implicit request, and `_bundle_window` refuses a manifest whose hash does not match.

Verdict: closed. The breadth limitation recorded in `16_integrity_refresh.md` remains: the seven mega-cap technology names carry the pass.

## RT-06 — Stage 2b readiness

Reproduction: `recheck.py`, section `rt06_stage2b`.

Observed: the evidence log holds 234 rows, 2 of them with a corrected denominator. Readiness is false with 0 pass scans, and the stored `ready` flag is false. Five legacy pass rows no longer qualify. Five pass rows with a corrected denominator of 5 and 2 enforceable candidates do not qualify.

Verdict: closed.

## RT-07 — Artifact registry

Reproduction: `recheck.py`, section `rt07_registry`.

Observed: a `same_close` stamp whose sampled fills disagree resolves to `unknown` with basis `conflict`. A sample of 5 trades for a book of 50 resolves to `unknown` with basis `truncated_sample`. A sample that covers the book still verifies as `same_close`. Every dashboard row with a trade sample records a trade count, so the coverage rule applies to them. The registry written at 2026-12-29T00:00:33Z classifies 60 artifacts as `verified_same_close`, down from 1,124, with 0 ranking-eligible and 0 promotion-eligible.

The registry's methodology id is `1a6ed7af7f14`. The current backtest methodology id is `1685862fafea`. See NR-04.

Verdict: closed for the reconstruction rules.

## RT-08 — Provenance staleness

Reproduction: `recheck.py`, section `rt08_provenance`, evaluated at 2026-12-28 19:00 ET.

Observed: a bar dated 2026-12-28 and retrieved at 15:00 UTC is `stale`, with the reason naming the partial session and the last completed bar 2026-12-24, and `is_stale` is true. A scan with no recorded cutoff is `unknown` and `is_stale` is true. A bar retrieved after the close is `fresh`. `tests/test_cockpit_contracts.py` again requires a missing stamp to be stale.

Verdict: closed.

## RT-09 — Profit-factor gates

Reproduction: `recheck.py`, section `rt09_pf`.

Observed: `backtest.py` and the multi-era runner now store a null profit factor when a book has no losing trades. `validate_pf_robustness` treats both `"inf"` and null as unmeasured and reports `insufficient_sample`. `phase1_overlay_sweep` lists the `"inf"` era and the null era in `unmeasured_eras` and fails `passes_guardrails`.

`core/artifact_registry._metrics` still averages only the finite era values. A two-era book with profit factors 1.3 and null returned PF mean 1.3, worst-era PF 1.3, and no empty-era count. See NR-05.

Verdict: closed for the gates named in RT-09.

## RT-10 — Position intel

Reproduction: `recheck.py`, section `rt10_intel`.

Observed: the account identity is unchanged when only the access token rotates, and it changes when the refresh token changes. A refresh request did not join an in-flight non-refresh job. It ran afterward, was pollable by its own job id, and returned the refreshed payload. With three workers, operator A ran 2 jobs at once, and operator B's job completed while A still held the queue.

Verdict: closed.

## RT-11 — Runtime identity

Reproduction: `recheck.py`, section `rt11_identity`, and GET `/`.

Observed: the backtest methodology includes `research/price_source.py` and `research/runtime.py`. The scan methodology includes `webapp/scan_payload.py`. Effective modes resolve without the process variable: `QUALITY_GATES_MODE` is `soft` with or without `QUALITY_GATES_MODE` in `os.environ`. The restarted dashboard serves `/` with no unreplaced `__*__` token and a JSON import map. The health tree `10b8abd137b1` matches `build_runtime_identity()` on the current files. Unauthenticated GET requests to `/api/runtime-identity`, `/api/config/effective`, `/api/position-intel`, `/api/runtime-contract`, and `/api/cockpit` returned 401.

Verdict: closed.

## RT-13 — Regression report

Observed: `07_regression.md` is unchanged since 16:50 and still reports 2,545 passed and 2 failed. The later log `validation_artifacts/omega2/full_pytest_pre_restart.log` reports 8 failed and 2,799 passed. The failures are three `test_omega3_*` tests, the two pre-existing `test_price_cache_sync.py` tests, and three `TestPendingTradeFlow` approval tests. The approval failures did not reproduce in a targeted rerun.

Verdict: still open. No current report accounts for the latest full-suite result.

## RT-14 — Portfolio concentration

Reproduction: `recheck.py`, section `rt14_concentration`.

Observed: a book of one unvalued position and two valued positions reported HHI 6250, top position 75%, `unvalued_position_count` 1, and `complete` false. The missing value is no longer treated as a zero weight.

Verdict: closed.

## RT-15 — Hosted PEAD preset

Reproduction: `recheck.py`, section `rt15_presets`.

Observed: the hosted `pead_primary_aug` profile in `webapp/tasks.py` matches `research/env_overrides/pead_primary_aug.json` on every key.

Verdict: closed. The dashboard notice after a hosted save was not rechecked in the browser.

## New findings

### NR-01 — P2 — Task 15

**The Discord confirm bot places orders without the order lease.**

Reproduction: read `discord_confirm.py` around the approval handler, and `main.py` where `start_confirm_bot` is called.

Observed: the confirm handler calls `place_order` in a worker thread with no `order_env_lease`. `place_order` runs `run_exit_manager_sweep` before submitting the order, and the fill monitor it starts now takes the lease. The order submission itself does not. A dashboard scan or backtest override active at that moment can change the modes and sizing inputs the order reads.

Expected: every live order path in the local process holds the order lease, or refuses while an override is active.

Proposed fix: wrap the Discord approval's `place_order` call in `order_env_lease()` and reply with the refusal when the lease is refused.

### NR-02 — P2 — Task 03

**Replay event risk cannot block the days before an earnings report.**

Reproduction: `recheck.py`, section `rt01_event_risk`. On 2024-04-01, two days before the 2024-04-03 row, the replay distance was 6 days since the prior report and the entry was allowed.

Observed: `pit_earnings_distances` leaves `days_until_earnings` unset in replay. The live policy blocks within `EVENT_BLOCK_EARNINGS_DAYS` before or after a report. A replay under live event risk therefore applies only the post-report half of the rule, and entries in the two sessions before a report are not blocked or downsized.

Expected: either a point-in-time schedule source supports the pre-report window, or the replay diagnostics and any experiment label state that replay event risk covers only the post-report window.

Proposed fix: record `event_risk_pre_report_unmodelled` in replay diagnostics, and keep campaign labels from describing replay event risk as equivalent to the live rule until a dated schedule source exists.

### NR-03 — P3 — Task 03b

**A ticker can be excluded or loaded depending on whether the replay window reaches its next spell.**

Reproduction: `ResearchPriceSource.history("TIVO", "2013-11-07", end, replay_start="2015-01-01")` with `end` of 2016-07-01 and 2017-06-30.

Observed: the earlier `TIVO` spell has an ambiguous identity. A window that ends before the later resolved spell returns `identity_unresolved`. A window that reaches the later spell loads the compact series from 2015-07-16. The loaded bars do not depend on future prices, but whether the name is in the book does depend on the window end.

Expected: eligibility for a spell depends on that spell's own identity, and the reason is recorded when a later spell changes the outcome.

Proposed fix: resolve and load each spell independently, and record `identity_unresolved` per spell rather than per window.

### NR-04 — P3 — Task 06

**The rebuilt artifact registry no longer matches the current code.**

Reproduction: compare `current_backtest_methodology_id` in `validation_artifacts/omega2/artifact_registry.json` with `methodology_id("backtest")`.

Observed: the registry records `1a6ed7af7f14`. The current id is `1685862fafea`.

Expected: the registry used for any label is rebuilt after the last code change.

Proposed fix: rebuild the registry on the final tree before the dashboard labels are treated as current.

### NR-05 — P2 — Task 06 / 08

**The artifact registry averages past an era whose profit factor is unmeasured.**

Reproduction: `core.artifact_registry._metrics({"results": [{"era": "a", "profit_factor_net": 1.3, "total_trades": 100}, {"era": "b", "profit_factor_net": None, "total_trades": 100}]})`.

Observed: the result is PF mean 1.3, worst-era PF 1.3, and `failed_eras` 0. The era with trades and a null profit factor is dropped from the mean and is not counted as empty, so the promotion blocker for empty eras does not fire.

Expected: an era with trades and no measured profit factor makes the book's mean and worst-era PF unmeasured, as the phase-1 and robustness gates now do.

Proposed fix: when any era has trades and a null or non-finite profit factor, set `pf_mean` and `worst_era_pf` to null and add an `unmeasured eras` promotion blocker.

## Limitations

- The v2 campaign and the visual remeasurement were not examined.
- Price-source probes read the local compact, `us_all`, and Sharadar stores.
- The fill-monitor, intel, and event-risk probes stubbed broker, provider, or cache inputs.
- The Discord path was inspected in source and not exercised, because exercising it would place an order.

## Required next action

1. Fix NR-01 and NR-05 before the next release gate.
2. Record the replay event-risk limitation from NR-02 in diagnostics and campaign labels.
3. Rebuild the artifact registry on the final tree.
4. Update the regression record with the latest full-suite result.
5. Keep plugin LIVE blocked.
