# 13a — Omega II integration

Date: 2026-12-28. Status: **complete**. No plugin mode, `.env` value, ledger, strategy threshold, or historical artifact was changed. No live order was placed. `signal_edge_ledger.json` still reports `plugin_live: regime_v2_only`.

## 1. `scripts/validate_all.py`

**Skipped steps.** Every result now has `status` (`pass`, `fail`, or `skipped`) and, when skipped, `skip_reason`. The console prints `SKIPPED: <step> (<reason>)` and the summary lists `skipped_steps`. Skips stay non-fatal, matching the release rule that data-integrity skips are non-fatal and must not be treated as a pass. A nonzero exit is always `fail`.

A step is skipped when it exits 0 and its output shows one of these:

- A leading JSON report with `skipped: true` or `status: "skipped"` (`validate_data_integrity`).
- A `SKIP:`, `SKIPPED:`, or `STALE_SCAN:` line (`compare_live_entry_shadow_to_offline`).
- A `PASS: ... skipped (...)` line (`validate_scoring_metrics`, `validate_hold_duration_guardrail`, `validate_regime_counterfactual_guardrail`).
- The missing-model message from `validate_advisory_model`.
- An unavailable last scan or a `skip`/`stale_scan` verdict in `entry_timing_experiment_status`.

Baseline comparison treats skips as their own state. A step that moves from pass to skipped appears in `newly_skipped`, and a step that moves from fail to skipped is not counted as recovered.

**Integrity window.** The default window is `max(420, ceil(DATA_INTEGRITY_MIN_HISTORY_BARS * 365 / 250) + 30)` calendar days, so 260 bars get 420 days. When no inputs or dates are configured and the recovered bundle exists, the bundle's frozen window is used, extended backward only if the configured bar count needs more. This keeps the behavior that `validate_data_integrity` previously applied only to a 365-day window. Configured dates are passed through unchanged.

**Authority discrepancies.** A new `inspect_effective_config` step runs `scripts/inspect_effective_config.py --json --strict`. Blockers are printed as `BLOCKER <id>: <detail>` and stored under `authority` on the step and the summary. An unreadable snapshot fails closed.

The step fails the gate with or without `--strict`. In `validate_all.py`, every failing step already fails the run, and `--strict` only decides whether the run aborts at the first failure. Gating authority discrepancies on `--strict` alone would make them weaker than every other blocker.

The step runs on the `local` and `server` profiles. It is omitted from `ci` and `container`, because a checkout without the operator `.env` reports `ledger_live_not_active:REGIME_V2_MODE`. Today the step fails on `unsigned_documented_live:PTS_52W_CAP_MODE` and `unsigned_live:QUALITY_GATES_MODE`, so the local release gate and the nightly validation will fail until the operator resolves both.

## 2. Multi-era runner callers

| Caller | New location |
|---|---|
| `scripts/phase1_overlay_sweep.py` | `validation_artifacts/phase1_omega2_temporal_v1`, with `_c<chunk>` and `_t<limit>` suffixes for non-default runs, or `--output-dir` |
| `webapp/tasks.phase2_stage1_for_user` | `<user artifact dir>/omega2_temporal_v1_c<chunk>`; the edge audit reads the same directory |
| `scripts/run_legacy_universe_sweep.py` | `validation_artifacts/legacy_universe_omega2_temporal_v1`, or `--output-dir` |
| `scripts/resume_signal_edge_after_auth.py` | Tag `<run-id>_omega2_temporal_v1` in `validation_artifacts` |

The directories are stable so an interrupted run can still resume. Both sweeps refuse to write to the historical `validation_artifacts` root. Phase 1 no longer accepts an artifact after exit 6 or one without the current contract.

The resume pipeline uses a new tag because its downstream analysis scripts only read `validation_artifacts`. Its edge audit runs only when a same-contract `stage2_only_aug` run exists and writes to a separate prefix.

The three scoring-sample scripts use `--single-chunk` and are unaffected.

## 3. Three-minds paper book

**Decision: keep the paper book's previous universe behavior.**

- The paper book is the locked forward record (`research/three_minds_paper.py`, `methodology_version: clean_replay_v1`). It is already recording, with a snapshot through 2026-12-24.
- The case fix is a real correction for the research loader, which declares that delisted names are included. The paper book, however, started from the universe behind the stored 14,476-code all-US result.
- On current data the fix adds 923 delisted `_old` codes and removes 18 codes through same-CIK deduplication. The latest recovered bar is 2026-06-11, so none of them can signal in the forward window.
- The SIC group index is cumulative and its Stage 2 flag looks back about 170 sessions. Recovered history can therefore still change forward group flags.

`run_three_minds_paper.py` now calls `prepare_us_all(ns, legacy_case=True)`, which uses the old case-sensitive lookup. `legacy_case` defaults to false, so the research loader keeps the fix.

## 4. SaaS position intel

`webapp/routes/tenant_position_intel.py` now uses the shared intel service.

- The context combines the tenant id, digests of the account and market refresh tokens, the subscription and credential scope, `research_config(SKILL_DIR)`, and `model_version()`.
- Both GET routes accept `hydrate`, `job_id`, and `subscriber` and delegate to `serve_intel`.
- Each job opens its own `SessionLocal()`, `tenant_skill_dir`, and `DualSchwabAuth(auto_refresh=False)`.
- `POST /api/position-intel/cancel` calls `get_service().cancel`.
- Jobs for one tenant run one at a time so they cannot race on the same refresh token. A job refuses to start if the brokerage session was relinked after the request, and follows a token refresh that an intel job performed.

The old module-level caches are gone. `tests/test_saas_dashboard_parity.py` resets the shared service and checks the scoped cache metadata.

## 5. Dashboard version warning

`validateRuntimeContract` compares the page's `window.appVersion` and embedded `backend_tree` with the server's `identity`. The tab rechecks `/api/runtime-contract` every 60 seconds while visible, when it becomes visible again, and when the live event stream reconnects. A mismatch shows one persistent toast asking the operator to reload, and is also logged. Servers that send no identity are ignored. SaaS `/api/runtime-contract` now includes `identity`.

## 6. SaaS order interlock

Overrides could reach SaaS order placement:

- `/api/challenger/run` runs a scan with env overrides inside the API process that approves orders.
- The onboarding paper order set `EXECUTION_SHADOW_MODE` on the shared process. Two overlapping paper orders could restore the wrong value and leave shadow mode off during a paper order.
- The Celery worker consumes both `scan` and `orders`, so `execute_order_for_user` could overlap a scan or backtest override.

Changes:

- `tenant_approve_trade` takes an order lease after the existing checks. An active override returns `blocked_by=env_override_interlock`, records an audit event, and leaves the trade pending. The kill switch is checked again inside the lease.
- The SaaS paper order uses an exclusive `EXECUTION_SHADOW_MODE=1` lease.
- Challenger scans, the onboarding scan, and worker scans and backtests run inside `research_env_scope`.
- `execute_order_for_user` takes the same lease.

**SaaS presets fail closed.** `POST /api/settings/profile` still saves the tenant's profile, mode, and automation choice, but no longer writes preset values into the shared process environment. Hosted scans and orders keep the platform settings. The response reports `runtime_applied: false` and an empty `runtime_overrides`, and the dashboard shows a notice after saving. The local dashboard preset behavior is unchanged.

Scoping was not chosen because the preset keys are read from both process env and the tenant `.env`, and applying them consistently would require changes across sizing, scans, and execution.

## 7. `control_legacy_aug`

This was a defect. `research/env_overrides/README.md` describes the profile as having plugins and later stack pins off, and the hosted copy left those five pins to the live defaults. The hosted profile now matches the JSON file exactly.

## 8. Provenance wiring

`app.js` passes `diagnostics: scanDiag` to `scanSurface` and `quoteHealth` from `/api/health/deep` to `renderHealthRibbonSummary`. If the probe payload lacks `as_of` or `fallback`, those fields come from the response provenance.

## Changed files

- `scripts/validate_all.py`
- `scripts/phase1_overlay_sweep.py`
- `scripts/run_legacy_universe_sweep.py`
- `scripts/resume_signal_edge_after_auth.py`
- `scripts/run_three_minds_us_all.py`
- `scripts/run_three_minds_paper.py`
- `webapp/routes/tenant_position_intel.py`
- `webapp/static/app.js`
- `webapp/tenant_dashboard.py`
- `webapp/main_saas.py`
- `webapp/tasks.py`
- `tests/test_omega2_integration.py` (new)
- `tests/test_saas_dashboard_parity.py`

## Evidence

- `python -m ruff check` on all changed Python files passed. Files that were formatted before remain formatted; `phase1_overlay_sweep.py`, `resume_signal_edge_after_auth.py`, `main_saas.py`, and `tasks.py` were already unformatted and were left in their existing style.
- `python -m mypy` found no issues in `validate_all.py`, `tenant_position_intel.py`, `run_three_minds_us_all.py`, `run_legacy_universe_sweep.py`, `tasks.py`, `resume_signal_edge_after_auth.py`, or the new test. The remaining errors in `phase1_overlay_sweep.py`, `tenant_dashboard.py`, and `main_saas.py` are on untouched lines.
- `tests/test_omega2_integration.py`: 27 passed (`validation_artifacts/omega2/13a_integration_new_pytest.log`).
- Related validation, sweep, SaaS, intel, cache, and three-minds tests: 208 passed (`validation_artifacts/omega2/13a_integration_pytest.log`).
- Dashboard contract and config tests: 115 passed (`validation_artifacts/omega2/13a_integration_contract_pytest.log`).
- The real `inspect_effective_config` step was run on its own and failed on the two known blockers (`validation_artifacts/omega2/13a_integration.json`).
- On `https://127.0.0.1:8182/`, a matching identity produced no warning and a stubbed changed identity produced one toast.
- Follow-up run covering the new integration tests, SaaS parity, route helpers, live execution, three-minds, provenance, intel, and dashboard contracts: 221 passed, 1 skipped (`validation_artifacts/omega2/13a_followup_pytest.log`). The skip needs Node.js, which was not on this shell's PATH.
- `ruff check` passed on the follow-up files, and `mypy` found no issues in the follow-up files other than `tenant_dashboard.py`.
- After the provenance wiring, the System summary showed the quote-based verdict and the scan boot text showed scan completion and the regime cutoff.

## Limitations

- `validate_all.py` itself was not run.
- No multi-era run was executed. Downstream readers such as `compare_exit_grace_smoke.py` and `phase2_edge_audit.py` still default to the historical directory.
- Changing entry fill or price source within an existing contract directory still exits 6; use a new `--output-dir`.
- SaaS presets are stored preferences only. The preset panel still labels them "Active preset parameters" because `panels/profile.js` was not edited.
- The hosted `pead_primary_aug` profile omits five `PEAD_*` keys from its JSON file, and `stage2_only_aug` does not pin the later stack off.
- The running dashboard serves the old backend until it is restarted.

## Required next action

1. Operator resolves the `QUALITY_GATES_MODE` and `PTS_52W_CAP_MODE` approvals before the next local release gate.
2. Restart the dashboard and confirm the version check against the new backend.
3. If the corrected us_all universe should reach the paper book, adopt it under a new methodology version.
4. Decide whether SaaS presets should be applied per tenant.
