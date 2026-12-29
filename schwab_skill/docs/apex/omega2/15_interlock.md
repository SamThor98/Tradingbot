# Omega II 15 — Order env interlock (RT-03)

Date: 2026-12-28. Status: **fixed**. No plugin mode, `.env` value, ledger, or historical artifact was changed. No live order was placed. `signal_edge_ledger.json` still reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement.

## Finding

RT-03: the order interlock did not cover every path that can place or manage an order. While `temporary_env` held `EXIT_MANAGER_MODE=off`, `order_env_lease()` refused a new order, and `order_monitor._poll_order_status` still ran `run_exit_manager_sweep` under the research value. Challenger and onboarding scans, profile writes, plugin-mode reloads, meta-policy overlay swaps, and pending-trade sizing could also read or mutate process env outside the lease.

## Changes

Every live order, protective exit, and approval-time sizing read now sees the operator process environment. A research override cannot change an in-flight fill.

- `order_monitor.py` takes `order_env_lease()` before fill-time exit registration and `run_exit_manager_sweep`. If the lease is refused, the poll thread records the fill and starts a daemon retry. The sweep is deferred until the lease is granted. It is not skipped.
- `ChallengerRunner.run()` wraps champion and challenger scans in `research_env_scope("challenger_scan", ...)`.
- Local onboarding `test_scan` runs inside `research_env_scope("onboarding_scan")`.
- `apply_profile_to_runtime`, `set_plugin_mode` reload, and `apply_meta_policy_overlay` use the same interlock. Profile and plugin-mode writes refuse while an override or any order lease is active and return a clear message. The meta-policy overlay uses `temporary_env`, which waits for an order lease and registers `META_POLICY_MODE` / `UNCERTAINTY_MODE` so a concurrent lease refuses.
- `POST /api/trades/{id}/approve` still checks the kill switch, pending status, and typed-ticker confirmation first. Inside the existing lease it re-sizes an auto-sized pending trade with `get_position_size_usd` before `place_order`. An operator-specified qty is left unchanged.
- Existing guardrails are unchanged: typed-ticker confirmation, `confirm_live`, kill switch, exclusive paper-order lease, and `blocked_by=env_override_interlock`.

`env_overrides.operator_env_mutation_lease` refuses when `_active` or any `_leases` entry is present, then holds a lease for the write so a new override waits.

## Changed files

- `env_overrides.py`
- `order_monitor.py`
- `challenger_mode.py`
- `backtest_intelligence.py`
- `core/plugin_mode_workbench.py`
- `webapp/route_helpers.py`
- `webapp/main.py`
- `tests/test_omega2_interlock.py` (new)
- `docs/apex/omega2/15_interlock.md` (this report)

`execution.py` was not edited. The fill monitor lives in `order_monitor.py`. Frontend files, `backtest.py`, `config.py`, and `signal_scanner.py` were not edited.

## Evidence

Fill-monitor probe, stubbed broker and sweep, same shape as `%TEMP%\omega2_redteam\repro_final.py` `fill_monitor`:

```text
order_lease_refused: true
monitor_sweep_saw_during_override: null
monitor_sweep_saw_after: live
```

The sweep no longer observes `EXIT_MANAGER_MODE=off`. After the override ends, the deferred sweep reads the operator value `live`.

Commands, from `schwab_skill/`:

```powershell
python -m ruff check env_overrides.py order_monitor.py challenger_mode.py backtest_intelligence.py core/plugin_mode_workbench.py webapp/route_helpers.py webapp/main.py tests/test_omega2_interlock.py
python -m pytest -q tests/test_omega2_interlock.py tests/test_omega2_cache_versioning.py tests/test_route_helpers.py tests/test_plugin_mode_workbench.py tests/test_backtest_intelligence.py tests/test_temporary_env.py tests/test_onboarding_shadow_quote.py tests/test_scan_to_execute.py::TestPendingTradeFlow tests/test_scan_to_execute.py::TestKillSwitch tests/test_scan_to_execute.py::TestDeleteOperations --maxfail=0
```

- Ruff: passed.
- Related tests: 102 passed.
- Existing approval interlock tests: `test_saas_approval_refuses_during_override`, `test_saas_paper_order_uses_exclusive_lease`, `test_worker_order_task_refuses_during_override`, `test_approve_refuses_while_override_active`, `test_approve_holds_lease_during_place_order` — 5 passed.

Machine-readable probe: `validation_artifacts/omega2/interlock.json`.

## Limitations

- The dashboard was not restarted. Live HTML and the running fill-monitor thread were not exercised on `https://127.0.0.1:8182/`.
- `validate_all.py` was not run.
- Create-time pending-trade sizing can still run while a scan override is active. The live qty is recomputed inside the approval lease. Create is not refused, so a scan in flight does not block staging.
- `tests/test_scan_to_execute.py::TestScanEndpoint::test_async_scan_starts_job` can leave a real dashboard scan running after its `run_scan` patch ends. That scan holds `research_env_scope` and correctly refuses later approvals. Pending-trade tests pass when that async scan is not started first. This race predates RT-03; task 09 already refused approval during `dashboard_scan`.
- SaaS challenger already scoped its route. Wrapping `ChallengerRunner.run()` adds a nested scope there, which is safe.
- Profile and plugin-mode writes fail closed. They do not wait.

## Required next action

1. Keep plugin LIVE blocked. This interlock fix is not promotion evidence.
2. After the orchestrator restarts the dashboard, confirm `/api/runtime-identity` lists `challenger_scan` or `onboarding_scan` while those scans run, and that a live approval still requires typed-ticker confirmation.
3. Do not approve a live trade to test the interlock.
