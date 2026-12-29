# 15 — Red-team research fixes (RT-01, RT-02, RT-05 harness, RT-09)

Date: 2026-12-28. Machine-readable output: `validation_artifacts/omega2/experiments_v2/summary.json`.

## Status

The four assigned findings are fixed in the owned files. The primary cell and the operator 2x2 were rerun on a new frozen snapshot of the current tree, using the preregistered sample (`sample_sha256` `2d3efc428052a0a257ec3f471f78cc7cb5dddabde2dc31569d3df1efd8756e39`, 1,201 tickers). **No result is promotion evidence.**

The primary cell `op_pit_next_open` measured PF mean **0.955** and worst-era PF **0.784** over 5,643 trades. None of the four operator cells clears PF mean ≥ 1.20 or worst-era PF ≥ 1.00.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement. The previous campaign primary cell on the pre-fix snapshot measured PF mean 0.9987 and worst-era PF 0.7803 over 8,751 trades. Those figures are not comparable one-for-one with this rerun: event-risk now blocks, identity and quality screens reject series, aliases that share a permanent id are collapsed, and rank-v2 uses the era-wide cross-section.

## RT-01 — Event-risk overlay in replay

`check_earnings_at_date` now returns `days_since_earnings` from the latest announcement strictly before the signal day. `days_until_earnings` stays null. The local earnings cache stores the vendor's current calendar (`date`, `actual_eps`, `estimate_eps`, `source`) and has no vintage proving a future date was publicly scheduled before a historical signal day. Replay therefore uses only past announcements. That limitation is recorded on the payload as `days_until_earnings_basis: unavailable_no_schedule_vintage`.

The backtest loads that payload whenever `EVENT_RISK_MODE` is not off, even if PEAD scoring is not required. `evaluate_event_risk_for_backtest` can now see a post-earnings distance and fire.

Evidence:

- `tests/test_omega2_redteam_research.py::test_event_risk_overlay_fires_from_past_earnings` — a report one day before the signal sets `days_since_earnings=1`, flags the live overlay, and increments `event_risk_live_blocked`.
- `test_future_announcement_does_not_leak_into_distance` — adding a later scheduled or reported row does not change `days_since_earnings` or invent `days_until_earnings`.
- Rerun `op_pit_next_open` diagnostics: `event_risk_live_blocked=555`, `event_risk_live_flagged=555`. The previous campaign recorded every live event-risk counter as 0.

The overlay now runs. It still cannot block the pre-earnings window in historical replay, because that date is not knowable from local point-in-time data.

## RT-02 — Research price identity and series quality

`research/price_source.py` resolves identity on the membership spell, not on the replay end date. Agreement with a reference series is measured on the security lifetime. A local file is accepted only when a reference series exists: Sharadar when that sidecar has the security, otherwise the matching `us_all` series. Unresolved identity is rejected. Tickers that share a permanent id are collapsed before the book is built (`ADS` kept as `BFH`). A split-adjusted path with an unreversed multi-session collapse is rejected as `unreversed_collapse` and counted in `data_integrity.research_price_source`.

The fixed-watchlist path now reads verified `us_all` history under the same reference rule.

Probe after the fix, same stores as the red team:

| Case | 2015-12-31 window | 2017-12-31 window |
|---|---|---|
| `NILE` | `identity_disagreement_runtime`, 0 rows | same reason, 0 rows |
| `TIVO` | `identity_unresolved`, 0 rows | later resolved spell loads `compact_eod:TIVO`; 2015-06-01 is not allowed |
| `RRD` | — | `unreversed_collapse`, 0 rows |
| `ACE` | — | `identity_unresolved`, 0 rows |

On the preregistered sample, `late_bull` PIT loaded 724 of 826 names. Fixed-watchlist `late_bull` loaded 596 of 689 names (311 from `us_all`); 93 still have no verified series. The previous campaign left 302 fixed-watchlist names without bars in that era. Coverage is better, and it is still incomplete. Membership attribution remains mixed with that residual gap.

Rerun `op_pit_next_open` history reasons include `unreversed_collapse: 6` and `duplicate_permanent_id` exclusions. Campaign trades no longer include `RRD`, `IO`, `REXX`, `WLTW`, `ICON_OLD`, `NILE`, or `ADS`.

## RT-05 — Harness rank cross-section and control overrides

The live scan ranks the full post-Stage-B cohort. The v2 harness therefore:

1. Runs a collect pass with `RANK_FILTER_V2_MODE=off` and records each day's `rank_score_v2`.
2. Computes one p76 threshold per session from the era-wide scores.
3. Re-runs each 120-ticker chunk with that external threshold.

`op_pit_next_open` `late_bull` chunk diagnostics record `rank_filter_v2_cross_section=full_universe`. Portfolio books remain independent 10-position books per chunk. That capacity split is unchanged.

`control_legacy` now applies every key in `research/env_overrides/control_legacy_aug.json`, including `BACKTEST_OHLC_PATH` and `BACKTEST_AUGMENTED_LOGGING`. Control cells were not rerun in this assignment.

Collect-pass candidate sets are generated with the rank filter off, so the later book path can differ from a single lockstep full-universe rank. The applied threshold is still the era-wide percentile, not the chunk-local one.

## RT-09 — Unmeasured profit factor

One rule: a book with no losing trades stores `null`, never `"inf"` or `0`. That era is unmeasured. Promotion and overlay gates refuse to pass while any required era is unmeasured.

Touched producers and gates: `backtest.py`, `scripts/run_multi_era_backtest_schwab_only.py`, `scripts/validate_pf_robustness.py`, `scripts/_strategy_gates.py`, `scripts/phase1_overlay_sweep.py`, `scripts/phase2_common.py`, `scripts/phase2_edge_audit.py`. `core/trading_os/metrics.py` already stored `null` and still does.

`tests/test_omega2_redteam_research.py` checks the two-era book of 1.3 and `"inf"` / `null`: robustness `sample_status` is `insufficient_sample`, phase-1 `passes_guardrails` is false, and the phase-2 verdict is `halt_insufficient_data`.

## Rerun

Snapshot: `%TEMP%\omega2_15_snapshot`. Code hash `321870e0e0755a1153d1521378bfa2d511b5e758a0b728137c234bb7ae33cbd4`. Output: `validation_artifacts/omega2/experiments_v2/`. Sample and operator manifests were copied from the previous campaign. Control and legacy-clock cells were not rerun.

| Cell | PF mean | Worst-era PF | Trades | Event-risk live blocks |
|---|---:|---:|---:|---:|
| `op_pit_next_open` | 0.955 | 0.784 | 5643 | 555 |
| `op_pit_same_close` | 0.974 | 0.773 | 5726 | 560 |
| `op_fixed_next_open` | 1.001 | 0.858 | 5740 | 761 |
| `op_fixed_same_close` | 1.036 | 0.890 | 5825 | 768 |

### Per era, `op_pit_next_open`

| Era | Trades | PF | Net return % | Max DD % |
|---|---:|---:|---:|---:|
| late_bull | 1457 | 1.113 | 3.75 | -23.05 |
| volatility_chop | 875 | 0.876 | -2.38 | -21.28 |
| crash_recovery | 1108 | 0.974 | 10.92 | -20.49 |
| bear_rates | 491 | 0.784 | -20.72 | -28.86 |
| recent_current | 1712 | 1.028 | 20.99 | -15.02 |

### 2x2 operator attribution

Effects are the change from `fixed_watchlist` to `pit_membership` and from `same_close` to `next_open_pending`.

| Metric | Fixed, same_close | PIT, same_close | Fixed, next_open | PIT, next_open | Membership (same_close / next_open) | Execution (fixed / PIT) |
|---|---:|---:|---:|---:|---|---|
| PF mean | 1.036 | 0.974 | 1.001 | 0.955 | -0.062 / -0.046 | -0.034 / -0.019 |
| Worst-era PF | 0.890 | 0.773 | 0.858 | 0.784 | -0.117 / -0.074 | -0.032 / +0.011 |

Fixed-watchlist `late_bull` still has 93 names with no verified bars. Do not treat the membership column as a clean PIT effect.

## Commands

```powershell
python -m pytest -q tests/test_omega2_redteam_research.py tests/test_omega2_temporal_residual.py tests/test_phase2_edge_audit.py
python validation_artifacts/omega2/experiments_v2/omega2_campaign.py preregister --skill %TEMP%\omega2_15_snapshot\schwab_skill --root validation_artifacts/omega2/experiments_v2
python validation_artifacts/omega2/experiments_v2/omega2_campaign.py execute --skill %TEMP%\omega2_15_snapshot\schwab_skill --root validation_artifacts/omega2/experiments_v2
```

`omega2_analysis.py` printed the four cell PF means and then stopped on the missing legacy-clock pair. `summary.json` was written from the runner artifacts.

Focused tests: 189 passed in the RT-01/02/09 set that includes temporal residual, PEAD, intelligence, phase-2 audit, and promotion-gate modules. Later focused rerun: 57 passed.

## Limitations

- Pre-earnings event risk is still unmeasured in replay.
- Sharadar prices are missing for many still-listed names; those files are accepted only when `us_all` agrees with compact.
- Fixed-watchlist coverage is improved and still short 93 names in `late_bull`.
- Rank collect uses a filter-off candidate path.
- Chunk books remain 10-position books.
- Control cells were not rerun.
- Earnings and sector inputs for historical-only names were not rebuilt.
- The 45.9% sample is unchanged.

## Required next action

1. Keep plugin LIVE blocked. This rerun does not clear the numeric floors, and the capped-replay re-audit is still unsigned.
2. Do not use the 2x2 membership column as a clean PIT attribution until the remaining fixed-watchlist gap is closed or separately bounded.
3. Rebuild a point-in-time earnings calendar if pre-earnings event risk must be measured in replay.
4. Rerun control cells on this tree if a control comparison is required.
