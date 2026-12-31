# 84 — Deployment safety architecture (dashboard restart)

Date: 2026-12-29 Central. Branch: `dot/cio-evidence-readiness-20261229` (`.git/HEAD` = `refs/heads/dot/cio-evidence-readiness-20261229`). Status: **READ-ONLY AUDIT / FULLY SAFE 8182 RESTART NOT DEMONSTRABLE**.

This pass did not import `webapp.main`, did not start or stop any process, did not read `.env` or token files, did not call Schwab, and did not restart 8182 or 8183. Production files (`webapp/main.py`, `scripts/start_local_dashboard.py`, `main.py`, settings, scheduler, scanner, ledger, gate) were not edited.

Ledger quotes, unchanged on disk:

- `signal_edge_ledger.json`: `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.
- `phase1_progress_signal_gate.json` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

## Verdict

**A fully safe production dashboard restart is impossible to demonstrate on the current tree.** Operator approval of a dashboard-only restart does not change the control flow. `scripts/start_local_dashboard.py` launches `uvicorn webapp.main:app`. Importing that app reads `.env`, mutates SQLite job rows, and the lifespan always starts a second operator-desk / tradeable-brief clock. There is no source flag that turns those startup effects off.

What **is** demonstrable now:

- Isolated research preview at `http://127.0.0.1:8183/` is documented in `D:\TradingBot_cio_preview_20261229\DEPLOYMENT_ACCEPTANCE_20261229.md` as a separate process that does not import `webapp.main`. This pass did not re-probe that port (no process commands).
- Static source audit: `scripts/audit_dashboard_startup_static.py` → `validation_artifacts/omega2/dashboard_startup_static_audit.json`. Result: `fully_safe_8182_restart_demonstrable_now: false`, 11 blockers.

Until a later authorized code change lands and is tested, keep serving research from the isolated 8183 preview. Do not run the default launcher against 8182.

## Method

Read-only file and AST inspection of:

- `scripts/start_local_dashboard.py`
- `webapp/main.py` import path, module-level startup, `_lifespan`, route registration
- `webapp/db.py`, `webapp/local_auth.py`, `webapp/routes/operator_desk.py`
- `main.py` bot loop
- `operator_desk.py`, `core/tradeable_brief.py`, `core/ops_automation.py`, `config.py` getter **defaults only**
- Isolated preview notes under `D:\TradingBot_cio_preview_20261229\`

Commands run from `schwab_skill/`:

```text
python -m ruff check scripts/audit_dashboard_startup_static.py tests/test_audit_dashboard_startup_static.py
python -m ruff format --check scripts/audit_dashboard_startup_static.py tests/test_audit_dashboard_startup_static.py
python -m pytest -q tests/test_audit_dashboard_startup_static.py
python scripts/audit_dashboard_startup_static.py --json-out validation_artifacts/omega2/dashboard_startup_static_audit.json
```

Outcomes: ruff pass; format pass; pytest **3 passed**; audit JSON written. The auditor refuses to open `.env` / token paths (`tests/test_audit_dashboard_startup_static.py`).

Live `.env` values, live PIDs, and whether a scan or backtest is active **right now** were not measured.

## Launcher control flow

`scripts/start_local_dashboard.py` `main()` default sequence:

1. `sync_origin_main()` unless `--no-pull`. Fetches `origin/main`. Fast-forward runs only when HEAD is `main` or `master`. Current branch is `dot/cio-evidence-readiness-20261229`, so a default launch would fetch and then print that it is not fast-forwarding `main`. Fetch still happens.
2. `require_scan_studio()`.
3. `free_listen_port(args.port)` unless `--no-replace`. On Windows this `taskkill /F`s the PID listening on the port (default **8182**).
4. Optional `--signal-stack-*` / `--entry-timing-*` / `--multi-sleeve-rth-shadow` flags write `.env`. Those flags are off unless passed.
5. TLS cert reuse or create (`run_dual_auth_browser._make_cert`).
6. `_sync_callback_env(port)` unless `--no-sync-env`. Rewrites `SCHWAB_CALLBACK_URL` and `SCHWAB_MARKET_CALLBACK_URL` in `.env`.
7. `_run_alembic_once()` (`alembic upgrade head`).
8. `uvicorn webapp.main:app` with `WEBAPP_SKIP_ALEMBIC=1`.

Existing flags `--no-pull`, `--no-replace`, and `--no-sync-env` skip git fetch, port kill, and callback rewrite. They do **not** skip `webapp.main` import or lifespan. `--no-replace` also cannot load new Python into an already-bound 8182 process.

Default port comes from `LOCAL_WEB_PORT` or `8182`. This launcher has no 8183 mode.

## `webapp.main` import and lifespan

Import order that matters, from source:

1. `from config import bootstrap_dotenv_into_environ` then `bootstrap_dotenv_into_environ()` (`webapp/main.py` lines 35–37). This parses `.env` and fills unset `os.environ` keys. Process env still wins.
2. Top-level imports include `execution.place_order`, `schwab_auth.DualSchwabAuth`, `market_data` quote helpers, and the research/operator routers (lines 39–160, 480–499).
3. `Base.metadata.create_all(bind=engine)` (line 393). `webapp/db.py` builds the engine from `DATABASE_URL` or local SQLite `webapp/webapp.db`.
4. `_ensure_feature_store_table()` (lines 394–399).
5. `_run_alembic_upgrade_head_for_sqlite()` unless `WEBAPP_SKIP_ALEMBIC` is set (lines 359–372, 400). The launcher sets that skip for uvicorn; a bare import does not.
6. `_ensure_local_dashboard_user()` (lines 313–326, 401).
7. `_fail_orphaned_local_backtest_runs()` (lines 329–356, 402). Marks local `queued` and `running` `BacktestRun` rows **failed** with `"Server restarted before the backtest finished. Queue it again."`
8. `_validate_startup_configuration()` (lines 375–385, 403). Raises only in production-like env when `WEB_API_KEY` is missing.
9. `_bind_operator_desk_scan_status()` (lines 974–981).
10. FastAPI app with `lifespan=_lifespan` (lines 457–462). Auth middleware stays registered (`LocalOperatorAuthMiddleware`, line 475).

`_lifespan` (lines 407–454):

1. `_kick_next_local_backtest_locked` starts the oldest remaining `queued` local backtest on a daemon thread. Because import already failed queued rows, this kick starts a leftover queue only if the orphan-fail step skipped or failed.
2. `recover_interrupted_scan(SKILL_DIR)`. If `artifacts/ops_automation/active_scan.json` exists, it writes `interrupted_scan.json` and deletes the active marker. Docstring: **does not start a new scan**. A scan thread in the dying process is still lost.
3. Starts daemon thread `operator-desk-clock`. The thread immediately calls `tick_operator_desk` and `tick_tradeable_brief`, then waits 20 seconds, forever, until shutdown.

`place_order` is imported at module load. Lifespan source does not call it. Order placement is on request routes (approve path around line 5138; onboarding paper-order path around line 5450). Those routes stay reachable after restart.

## Clock coupling with the bot loop

`schwab_skill/main.py` is a separate scheduler. It already ticks the same two functions every minute:

- `_run_operator_desk_if_scheduled` → `tick_operator_desk` (lines 978–984, 1025)
- `_run_tradeable_brief_if_scheduled` → `tick_tradeable_brief` (lines 986–992, 1026)

Dashboard restart does not stop that loop. Dashboard lifespan starts a **second** clock for the same ticks.

Slot files are the only duplicate guard:

- Desk: `operator_desk_slot.txt`, grace `DESK_SLOT_GRACE_MINUTES = 180` after the scheduled weekday minute (`operator_desk.py` 1448, 1458–1477).
- Brief: `tradeable_brief_slot.txt`, exact weekday hour:minute only (`core/tradeable_brief.py` 66–71).

Both claim helpers **read then write**. They do not use exclusive create. Two clocks can observe the same missing or stale key.

Code defaults, not live values (this pass did not read `.env`):

| Getter | Code default | If the clock fires |
|---|---|---|
| `OPERATOR_DESK_MODE` | `off` | `tick_operator_desk` returns immediately |
| `OPERATOR_DESK_RUN_SCAN` | `True` | Desk POSTs `/api/scan` through `DashboardTools` |
| `OPERATOR_DESK_NOTIFY` | `True` | Desk can Discord-post |
| `OPERATOR_DESK_BASE_URL` | `https://127.0.0.1:8182` | Desk HTTP target |
| `TRADEABLE_BRIEF_ENABLED` | `True` | Brief can Discord-post from persisted last scan; it does not start a scan |

If live desk mode is not `off`, a dashboard restart inside the 180-minute weekday grace window can start a scan. A scan worker calls `run_scan` (`webapp/main.py` `_scan_worker` / `_run_dashboard_scan`). That is a market-data path, not an order path. This audit does not claim whether Schwab or a fallback would be used on a given scan.

Tradeable brief default-on means a restart is not notification-neutral unless a live override disables it. That override was not read.

## Request-time effects after a restart

These are not lifespan calls. They become reachable as soon as 8182 serves again:

- `GET /api/health` is public and does not probe Schwab (`webapp/main.py` 2198–2213; `local_auth.py` `PUBLIC_EXACT_PATHS`).
- Operator UI `app.js` fetches `/api/status` and `/api/health/deep`. Deep health calls `get_shared_auth()` and `get_current_quote_with_status("AAPL", ...)` (`webapp/main.py` 2661–2679). `DualSchwabAuth` session construction can start a refresh thread unless `SCHWAB_AUTO_REFRESH` disables it (`schwab_auth.py` 296–309).
- Private `/api/*` goes through `LocalOperatorAuthMiddleware`. If `WEB_API_KEY` is unset, `configured_operator_secret()` can create `.runtime/local_operator_key`. Auth is not bypassed; missing secret fails closed with 503.

A “restart 8182 and open the operator dashboard” sequence therefore cannot be certified Schwab-free from source alone.

## Route registration vs startup

`webapp.main` registers research, operator-desk, filing, book, and related routers at import (lines 480–499). Router modules inspected for this audit start threads on **request**, not at import (`research_desk.py`, `operator_desk.py` POST `/api/operator-desk/run`). Importing `webapp.main` still executes the module-level startup listed above, including dotenv bootstrap, before those routers can serve.

SaaS `webapp/main_saas.py` was out of scope.

## Why current flags are not a safe upgrade path

Even with `--no-pull --no-replace --no-sync-env`:

- `--no-replace` leaves the old 8182 process bound, so new Python routes still would not load.
- Replacing the listener still imports `webapp.main` and runs lifespan.
- No launcher or app flag skips orphan-backtest fail, scan-marker recovery, backtest kick, or `operator-desk-clock`.
- Stopping 8182 kills in-process scan and backtest daemon threads. Source has no handoff that keeps those jobs alive across process death.

Therefore a dashboard-only restart of the **current** production app cannot be shown to preserve active jobs, avoid a second clock, avoid `.env` reads, or avoid later Schwab quote probes.

## Future upgrade path (not implemented)

Requires a later explicit authorization. Defaults must stay equal to today’s behavior. Auth must stay fail-closed. No order-route changes.

### Smallest code separation

1. Move import/lifespan side effects into named helpers with **default-on** flags, for example:
   - `WEBAPP_STARTUP_FAIL_ORPHANED_BACKTESTS` default on
   - `WEBAPP_STARTUP_RECOVER_SCAN` default on
   - `WEBAPP_STARTUP_KICK_BACKTEST` default on
   - `WEBAPP_STARTUP_DESK_CLOCK` default on
2. Add launcher mode `--dashboard-reload` that **implies** `--no-pull` and `--no-sync-env`, refuses `--signal-stack-*` / `--entry-timing-*`, and sets the four flags off **only for that invocation**.
3. `--dashboard-reload` must **refuse to stop 8182** when `artifacts/ops_automation/active_scan.json` exists or local `BacktestRun` rows are `queued`/`running`. Skipping orphan-fail without that refuse would leave dead jobs labeled running.
4. Clock ownership: while `main.py` remains the scheduler of record, dashboard-reload must not start `operator-desk-clock`. Default launches keep today’s dual-clock behavior until a separate authorized change.
5. Do not add auth bypass, `WEB_ALLOW_UNSAFE_LOCAL_WRITES`, or public-path expansion.
6. Keep `place_order` routes unchanged.

Even after that split, opening the full operator UI can still hit `/api/health/deep`. A no-Schwab research view remains the isolated 8183 preview, or a later UI contract that does not call deep health.

### Tests to add with that change

Static (no app import):

- Default launcher source still calls `free_listen_port`, `_sync_callback_env`, and `uvicorn webapp.main:app`.
- Default `webapp/main.py` still calls dotenv bootstrap, orphan fail, scan recovery, backtest kick, and desk clock.
- `--dashboard-reload` source implies `--no-pull` and `--no-sync-env` and does not write `.env`.

Runtime, isolated temp DB / temp skill dir, no Schwab, no Discord:

- Default import still fails orphaned queued/running backtests.
- Dashboard-reload import with flags off does **not** fail those rows and does **not** start `operator-desk-clock`.
- Dashboard-reload refuses when an active-scan marker or queued/running backtest exists.
- `LocalOperatorAuthMiddleware` still 401/503 without a valid operator secret.
- `place_order` is still not invoked by lifespan.
- Bot-loop `main.py` schedule list is unchanged.

Do not use production 8182/8183, `.env`, or live tokens in those tests.

## Conditions required before any future 8182 restart

All of the following must be true. None of them is established by this pass:

1. Explicit operator authorization for that restart, separate from research-preview approval.
2. Either current unsafe startup is accepted in writing, or the code separation above is implemented, tested, and reviewed.
3. No active dashboard scan marker and no queued/running local backtest, measured without killing the process first.
4. Launcher invocation does not rewrite `.env`, does not change plugin modes, and does not fetch/merge git state.
5. Clock ownership is unambiguous: one owner, exclusive slot claim, no duplicate Discord/scan fire.
6. Auth remains required for private reads and writes.
7. Post-restart verification uses `/api/health` identity first. Deep health / quote probes are a separate Schwab authorization.
8. `main.py` bot loop is left running unless the operator separately authorizes a scheduler restart.

Until then, 8182 stays on the existing process.

## Rollback plan

**This pass:** only new files were added (`docs/apex/omega2/84_deployment_safety_architecture.md`, `scripts/audit_dashboard_startup_static.py`, `tests/test_audit_dashboard_startup_static.py`, `validation_artifacts/omega2/dashboard_startup_static_audit.json`). Rollback is deletion of those new files. No production backup was required because no existing file was edited.

**If someone runs the current default launcher anyway:** the old 8182 PID is force-killed. In-process scan/backtest threads die. Import marks queued/running backtests failed. Scan marker is rewritten if present. `.env` callback URLs may be rewritten. There is no source-supported undo of those mutations. Recovery is operator restore from whatever backups exist outside this pass; this audit did not create those backups.

**If a future authorized code change is applied:** copy each touched production file to a dated backup before edit, keep default flag values equal to current behavior, and if reload misbehaves stop only the new 8182 listener and start the previous tree with the previous default launcher flags. Do not reset git. Do not stash. Do not restart `main.py` as part of dashboard rollback unless separately authorized.

**Research viewing rollback:** keep using `http://127.0.0.1:8183/` and leave 8182 untouched.

## Limitations

- No live process, port, or job-state measurement.
- No `.env` read, so live `OPERATOR_DESK_MODE`, `TRADEABLE_BRIEF_ENABLED`, `WEB_API_KEY`, and callback URLs are unknown.
- Isolated 8183 acceptance is cited from the preview directory’s own report, not re-verified here.
- Static AST does not prove every transitive import side effect inside `execution`, `market_data`, or scanner modules. It does prove `webapp.main` import and lifespan as written.
- Slot-file races are identified from read-then-write source; they were not reproduced with concurrent processes.

## Required next action

Do not restart 8182. Continue research inspection on the isolated 8183 preview. A later authorized implementation pass may add the default-preserving startup split, refuse-if-busy reload, and tests listed above. Plugin LIVE stays `regime_v2_only`. No promotion.
