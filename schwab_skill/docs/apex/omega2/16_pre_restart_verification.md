# Omega II 16 — Pre-restart verification

Date: 2026-12-28. Status: **conditional**. Fast lint, typecheck, Node tests, and the known operator-script pytest pair are classified. The first full pytest run recorded 8 failures; after later isolation and a concurrent scan-idle wait, only the two `tests/test_price_cache_sync.py` failures still reproduce. The multi-era campaign was left running. `validate_all.py` was not started or killed. No plugin mode, `.env` value, ledger, or historical artifact was changed. No live order was placed. The dashboard was not restarted.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement.

## Status

| Check | Outcome |
|---|---|
| Hash vs `%TEMP%\omega2_baseline` | 1,090 unchanged, 123 changed, 72,155 added, 1 removed |
| `ruff check .` | pass |
| `ruff format --check` on 126 hashed Python files | 40 files would be reformatted; 39 left as operator/pre-existing hunks; 1 Omega II line wrapped |
| `validate_typecheck_ratchet.py` first run | FAIL, `current_errors=14 baseline_max=0` |
| `validate_typecheck_ratchet.py` after Omega II test fixes | PASS, `current_errors=0 baseline_max=0` |
| Full pytest `--ignore=tests/e2e` | 8 failed, 2,799 passed in 2,291.11s |
| Targeted rerun of those failures after isolation | 2 failed, 93 passed (price-cache pair only) |
| `node --test tests/js/*.test.mjs` | 232 passed, 0 failed |

## Concurrent processes

Left running:

- Multi-era campaign: `validation_artifacts\omega2\experiments_v2\omega2_campaign.py execute` (PIDs 3148 / 20860 at verification time)
- Local dashboard on `https://127.0.0.1:8182/`
- `main.py` bot loop

No `validate_all.py` process was visible when this pass started. A later `scripts/validate_data_integrity.py` process belonged to another agent and was not touched.

## 1. Changed files and ruff

Working directory: `d:\TradingBot\schwab_skill`.

Hash comparison against `%TEMP%\omega2_baseline` skipped `.venv`, caches, and `validation_artifacts`. Machine-readable list: `validation_artifacts/omega2/pre_restart_changed_files.json`. Python subset: `validation_artifacts/omega2/pre_restart_changed_py.txt` (126 files).

```powershell
.\.venv\Scripts\python.exe -m ruff check .
```

Exit 0. `All checks passed!` Log: `validation_artifacts/omega2/pre_restart_ruff_check.log`. Re-run after the Omega II edits also passed.

```powershell
.\.venv\Scripts\python.exe -m ruff format --check <126 hashed Python files>
```

Exit 1. `40 files would be reformatted, 86 files already formatted`. Log: `validation_artifacts/omega2/pre_restart_ruff_format.log`.

Every one of those 40 files already failed `ruff format --check` on the baseline copy (`validation_artifacts/omega2/pre_restart_ruff_format_files.json`). Format hunks were then compared with baseline diffs (`validation_artifacts/omega2/pre_restart_ruff_format_overlap.json`):

- 38 files: format issues sit only on lines unchanged since baseline. Left untouched.
- `challenger_mode.py`: overlap at the `self.compare(...)` argument wrap. That wrap is the baseline operator layout, re-indented by the Omega II `research_env_scope` block. Left untouched.
- `webapp/backtest_outcomes.py`: Omega II line `governed = any(...)` exceeded the formatter. Wrapped. Remaining format diffs in that file are pre-existing operator hunks and were left untouched.

New Omega II Python files were already formatted.

## 2. Typecheck ratchet

```powershell
.\.venv\Scripts\python.exe scripts/validate_typecheck_ratchet.py
```

First run, exit 1. Log: `validation_artifacts/omega2/pre_restart_typecheck_ratchet.log`.

```
Found 14 errors in 3 files (checked 332 source files)
typecheck_ratchet: current_errors=14 baseline_max=0
FAIL: mypy error count exceeded ratchet baseline
```

All 14 errors were in new Omega II tests, absent from the baseline:

- `tests/test_omega2_cache_versioning.py` (2)
- `tests/test_omega2_interlock.py` (9)
- `tests/test_omega2_properties.py` (3)

Fixes, tests only:

- Narrow the runtime-identity regex match before `.group(1)`.
- Replace `list.append(...) or ...` lambdas with typed stubs.
- Drop unused `type: ignore[method-assign]` comments and type the observed maps as `dict[str, Any]`.
- Annotate frame walks as `FrameType | None` and `open_rows` as `list[tuple[Any, float]]`.

Second run, exit 0. Log: `validation_artifacts/omega2/pre_restart_typecheck_ratchet_after_fix.log`. A later confirmation also passed: `current_errors=0 baseline_max=0`, 337 source files.

## 3. Full pytest

Node was prepended from `C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers`.

```powershell
$env:PATH = "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers;$env:PATH"
.\.venv\Scripts\python.exe -m pytest -q --override-ini addopts= -p no:cacheprovider --tb=short --ignore=tests/e2e
```

Exit 1. Recorded to `validation_artifacts/omega2/full_pytest_pre_restart.log` (converted from PowerShell UTF-16 to UTF-8 after the run).

```
FAILED tests/test_omega3_approval_classes.py::test_missing_api_key_is_authorization
FAILED tests/test_omega3_config_authority.py::test_unsigned_operator_overrides_remain_blockers
FAILED tests/test_omega3_pit_hard_mode.py::test_appending_future_fundamentals_cannot_alter_prior_attach
FAILED tests/test_price_cache_sync.py::test_refresh_writes_compact_and_syncs_existing_cache
FAILED tests/test_price_cache_sync.py::test_refresh_dry_run_leaves_compact_and_cache_untouched
FAILED tests/test_scan_to_execute.py::TestPendingTradeFlow::test_approve_trade_success
FAILED tests/test_scan_to_execute.py::TestPendingTradeFlow::test_approve_execution_failure
FAILED tests/test_scan_to_execute.py::TestPendingTradeFlow::test_approve_already_executed_fails
8 failed, 2799 passed, 60 warnings in 2291.11s (0:38:11)
```

## 4. Failure classification

| Test | Full-suite observation | Isolation / later rerun | Cause | Action |
|---|---|---|---|---|
| `test_price_cache_sync.py` (2) | `refresh_backtest_bars` has no `run_refresh` | still fails | Predates Omega II. Operator script replaced the HEAD helper. Baseline fails. | Left failing. Operator script not edited. |
| `TestPendingTradeFlow` (3) | approval refused: `dashboard_scan, temporary_env`, key `SIGNAL_TOP_N` | `TestPendingTradeFlow` alone passed; whole file later 32 passed | Omega II interlock made a leftover async scan visible. `/api/scan` always sets `SIGNAL_TOP_N`. | Concurrent agent added `_wait_for_scan_idle` in `tests/test_scan_to_execute.py` after the full suite. This pass did not edit that file. |
| `test_omega3_approval_classes.py::test_missing_api_key_is_authorization` | expected 401/403, got 200 | passed | Omega III test, not in baseline. Did not reproduce. | Report only. |
| `test_omega3_config_authority.py::test_unsigned_operator_overrides_remain_blockers` | `execution_authority.enforced` was false | passed | Omega III test. Did not reproduce. | Report only. |
| `test_omega3_pit_hard_mode.py::test_appending_future_fundamentals_cannot_alter_prior_attach` | `KeyError: 'roa'`; traceback line numbers did not match the file on disk | passed | Concurrent Omega III edit during the 38-minute suite is the likely cause. Current `attach_fundamentals_asof` still requires `roa`. | Report only. `research/pit_fundamentals.py` was not edited. |

No failure required an edit in the concurrent-owned set: `research/price_source.py`, `backtest.py`, `backtest_intelligence.py`, `earnings_signal.py`, `scripts/run_multi_era_backtest_schwab_only.py`, phase2 scripts, `core/trading_os/metrics.py`, `scripts/validate_pf_robustness.py`, `scripts/phase1_overlay_sweep.py`.

Follow-up command after the scan-idle wait landed:

```powershell
.\.venv\Scripts\python.exe -m pytest -q --override-ini addopts= -p no:cacheprovider --tb=short tests/test_omega3_approval_classes.py tests/test_omega3_config_authority.py tests/test_omega3_pit_hard_mode.py tests/test_price_cache_sync.py tests/test_scan_to_execute.py::TestPendingTradeFlow tests/test_omega2_cache_versioning.py tests/test_omega2_interlock.py tests/test_omega2_properties.py
```

```
2 failed, 93 passed, 2 warnings in 179.01s
```

The two remaining failures are the known operator-script pair.

## 5. Node tests

```powershell
$env:PATH = "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers;$env:PATH"
node --test tests/js/*.test.mjs
```

Exit 0. Log: `validation_artifacts/omega2/pre_restart_node_test.log`.

```
ℹ tests 232
ℹ pass 232
ℹ fail 0
```

## Files edited in this pass

- `webapp/backtest_outcomes.py` — wrap the Omega II `governed = any(...)` line
- `tests/test_omega2_cache_versioning.py` — mypy
- `tests/test_omega2_interlock.py` — mypy
- `tests/test_omega2_properties.py` — mypy
- `docs/apex/omega2/16_pre_restart_verification.md` — this report

## Limitations

- The working tree moved during the 38-minute pytest run. Omega III tests appeared, and `tests/test_scan_to_execute.py` gained a scan-idle wait after the full suite finished.
- Full pytest was not repeated after the typecheck and scan-idle fixes. The recorded full-suite log is the pre-restart snapshot requested in the assignment.
- `validate_all.py` was not run.
- `ruff format --check` still fails on 40 hashed files because operator-owned and baseline hunks were preserved.
- The two price-cache tests remain open for an operator decision.

## Required next action

1. Keep plugin LIVE at `regime_v2_only`. This verification is not promotion evidence.
2. Leave the two `tests/test_price_cache_sync.py` failures until the operator decides the fate of `scripts/refresh_backtest_bars.py`.
3. After the campaign finishes, re-run full pytest if a single green log is required for restart.
4. Do not restart the dashboard from this pass. The orchestrator owns that restart on `https://127.0.0.1:8182/`.
