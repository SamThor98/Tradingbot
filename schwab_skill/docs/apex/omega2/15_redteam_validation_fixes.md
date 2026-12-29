# 15 — Red-team validation fixes

Date: 2026-12-28. Fixes for RT-04, RT-06, RT-07, RT-10, RT-11, RT-14, and RT-15 from `14_red_team.md`. Plugin modes, `.env`, the promotion ledger, and historical research artifacts were left unchanged. No live order was placed. The dashboard was not restarted.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement.

## Status

The seven assigned findings are fixed in code. Related tests passed: **201 passed**. The artifact registry was rebuilt on the current tree. Stage 2b readiness now fails closed on the stored evidence log because none of the 233 rows carry the corrected denominator.

## RT-04 — Data-integrity gate

`load_default_inputs` now refuses the recovered bundle unless `pm_sha256` matches the PM file. The bundle window is substituted only when `--implicit-window` is set. `validate_all` sets that flag only when it requested the implicit rolling window; configured dates and explicit CLI windows stay as requested. An explicit 365-day window that ends today is no longer treated as implicit.

When the implicit window is anchored to the bundle, the JSON and markdown reports record `anchored: true`. If the bundle end date is behind the latest completed session, the step is marked `status: stale`, `passed: false`, and exits 1.

Current bundle: hash matches, window ends 2026-12-24, latest completed session is 2026-12-28. An implicit `validate_all` integrity step on this tree is therefore stale until the bundle is refreshed.

## RT-06 — Stage 2b readiness

Readiness ignores evidence rows that lack a corrected `compare_denominator` and gates on the enforceable count (`enforceable_stage_a_candidates`, or denominator minus blocked). Loading the evidence log recomputes `stage2b` instead of trusting a stored `ready: true`.

Live log after the change: `ready: false`, `pass_scans: 0`, 233 records, 0 corrected rows. New scans must write the corrected denominator before Stage 2b can qualify.

## RT-07 — Artifact registry

A stored trade sample must cover the book's trade count before a stamp or fill reconstruction can verify the clock. A truncated dashboard sample is `truncated_sample` / `clock_unstamped`. Sampled fills that disagree with `execution_clock` override the stamp and resolve as `conflict`.

Registry rebuilt with `python scripts/artifact_registry.py build`:

| Field | Value |
|---|---|
| `generated_at` | 2026-12-29T00:00:33.880619+00:00 |
| `current_backtest_methodology_id` | `1a6ed7af7f14` |
| `verified_same_close` | 60 (was 1,124) |
| `clock_unstamped` | 1,395 |
| truncated-sample clocks | 1,084 |
| ranking / promotion eligible | 0 / 0 |

## RT-10 — Position intel

Local account context now keys on the decrypted `id_token` subject, else the refresh token, and does not hash encrypted token-file bytes. Access-token rotation no longer changes the polling identity. A refresh request does not join an in-flight non-refresh job. Each operator may occupy at most `job_workers - 1` workers when more than one worker exists, so one tenant cannot fill the pool.

`webapp/routes/position_intel.py` was edited because the local account fingerprint lives there.

## RT-11 — Runtime identity

Backtest methodology now includes `research/price_source.py`, `research/runtime.py`, and the research modules those files import. Scan methodology includes `webapp/scan_payload.py` and the research modules the scanner imports. `mode_config_id` hashes effective modes from process env, then `.env`, then config getters.

Current ids: backtest `1a6ed7af7f14`, scan `13083a505e81`, mode config `21889305dd1b`. Effective `QUALITY_GATES_MODE` is `soft`; `REGIME_V2_MODE` is `live`.

## RT-14 — Portfolio concentration

Null market values are excluded from concentration weights. The dashboard risk payload now includes `unvalued_position_count` and `complete`. The portfolio provider records `unvalued_count` on `ConcentrationStats`. A book with one priced position and one unvalued position no longer treats the missing value as a zero weight.

## RT-15 — Hosted PEAD preset

Hosted `pead_primary_aug` now copies `PEAD_LOOKBACK_DAYS`, `PEAD_WARM_HISTORY_YEARS`, `PEAD_MIN_HISTORY_ROWS`, `PEAD_YF_HISTORY_FALLBACK`, and `PEAD_CACHE_HOURS` from `research/env_overrides/pead_primary_aug.json`. After a hosted save (`runtime_applied: false`), `app.js` replaces the success notice with the hosted-scope message.

## Evidence

Commands, from `schwab_skill/`:

- `.\.venv\Scripts\python.exe -m ruff check` on the touched Python files: passed
- `.\.venv\Scripts\python.exe -m pytest -q --override-ini addopts= tests/test_omega2_redteam_validation.py tests/test_omega2_data_coverage.py tests/test_omega2_artifact_registry.py tests/test_omega2_intel.py tests/test_omega2_cache_versioning.py tests/test_omega2_integration.py tests/test_entry_timing_live_compare.py tests/test_omega2_stage2b.py tests/test_data_integrity_gate.py tests/test_cockpit_contracts.py tests/test_omega2_prop_metrics.py`: 201 passed
- `.\.venv\Scripts\python.exe scripts/artifact_registry.py build`

Artifacts:

- `validation_artifacts/omega2/artifact_registry.json`
- `validation_artifacts/omega2/redteam_validation_fixes.json`

## Limitations

- Full `validate_all.py --profile local --strict --skip-backtest` was not run. The implicit integrity step is expected to fail stale while the bundle ends on 2026-12-24.
- The live dashboard process was not restarted, so import-map and identity placeholders on the running server were not rechecked.
- Existing related tests that encoded the old contracts were updated so the new fail-closed rules could land.
- RT-01, RT-02, RT-03, RT-05, RT-08, RT-09, RT-12, and RT-13 were out of scope.

## Required next action

1. Refresh the PM bundle through the latest completed session, or configure an explicit integrity window, before treating the data-integrity gate as current.
2. Re-run live Stage 2b scans so evidence rows store the corrected denominator.
3. Keep plugin LIVE blocked. Ranking and promotion eligibility remain 0.
4. Restart the dashboard before treating runtime identity or the import map as live.
