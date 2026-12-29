# Omega II 09 — Cache and runtime coherence

Date: 2026-12-28. Status: **implemented, awaiting dashboard restart and browser verification**. No plugin mode, `.env` value, ledger, or historical artifact was changed. No live order was placed.

## Findings

- `app_version()` returned the git SHA `39c02b887b7e` and cached it for the process. Working-tree JavaScript edits kept the same `?v=` value.
- Only entry points in `index.html` were versioned. Nested relative imports loaded bare URLs.
- The one-entry import map sat after six inline module scripts. `governmentNews.js` and `jobHeartbeat.js` were loaded twice: once by `index.html` with `?v=` and once by `app.js` without it.
- `_runtime_tree_fingerprint()` covered eight Python files, so edits to `signal_scanner.py`, `config.py`, `execution.py`, and most of `core/` left `tree` unchanged.
- No CSS `@import`, no service worker, and no asset manifest existed. Browser storage holds UI preferences and session state. `api.js` only coalesces in-flight GETs.
- `/api/*` responses already carry `Cache-Control: no-store`. The backtest-hub disk snapshot was keyed on the eight-file hash. Retest and government-news disk snapshots have no code version.
- `core/trading_os/provenance.code_version` records the git SHA only.

## Content identity

`webapp/runtime_identity.py` hashes the backend source once per process: top-level `*.py`, `alembic/`, `core/`, `research/`, `webapp/`, and three policy files. Tests, scripts, and runtime caches are excluded.

| Field | Meaning |
|---|---|
| `revision` | Deploy env value or `git rev-parse --short=12 HEAD` |
| `backend_tree` | SHA-256 over backend paths and contents |
| `source_state` | `committed`, `working_tree`, or `unknown` when git is unavailable |
| `source_identity` | `<rev>@<tree>` when committed, `<rev>+dirty.<tree>` for working-tree source |
| `assets_tree` | SHA-256 over static asset paths and contents |
| `build` | Combined backend and asset identity |
| `asset_version` | `<rev>[-dirty\|-unverified]-<build>`, used in every `?v=` |

`/api/health` keeps `revision`, `tree`, and `uncommitted`. `tree` is now the full backend hash.

## Static assets

`webapp/static_assets.py` keeps an in-memory manifest. Rendering HTML runs a stat scan and rehashes only changed files. Static requests and API headers reuse the cached manifest.

- `index.html` now has a generated import map in `<head>` before any module script. Every `/static/*.js` module maps to the same versioned URL that the HTML entry points use, so each ES module has one identity.
- HTML served directly under `/static/` is rendered with the same version. Bare CSS and JS references on `legal.html` and `connect-schwab-guide.html` are versioned at serve time.
- Local CSS `@import` targets are rewritten to versioned URLs when a stylesheet has them.
- JS, CSS, HTML, and JSON keep `Cache-Control: no-cache, must-revalidate`. Immutable caching was avoided because a file can change between HTML render and asset fetch.
- SaaS picks up the same asset behavior through `static_assets.py`.

## Frontend and backend compatibility

The page embeds its identity in `#runtimeIdentity` and `window.appVersion`. `/api/health`, `/api/public-config`, and `/api/runtime-contract` return the same `identity`. Every `/api/*` response carries `X-Runtime-Tree`, `X-Runtime-Build`, `X-Asset-Version`, and `X-UI-Contract`. A backend-only change also changes the asset version.

Authenticated `GET /api/runtime-identity` returns the manifest, methodology ids, and active env overrides. `?check_drift=1` compares the loaded backend with disk and reports `restart_required`.

## Snapshot methodology

New snapshots store a `methodology` stamp with kind, `methodology_id`, backend tree, revision, source state, a mode-config digest, override key names and digest, and labels.

- `last_scan` and its isolated copies get a scan stamp. New `ScanResult` rows get `methodology_id`.
- New local backtest results get a backtest stamp with `execution_clock` and `entry_fill`.
- The hub disk snapshot gets a hub stamp.

Reads describe methodology without rewriting storage. `/api/scan/status` adds `last_scan_methodology`, and `/api/backtest-runs/{id}` adds `methodology_status`. Values are `current`, `superseded`, or `unstamped`. A mismatched hub snapshot is ignored and left on disk. Invalidation only clears in-memory caches.

## Configuration route

`GET /api/config/effective` is wired as proposed in `04_config.md` behind `require_api_key_if_set` and `LocalOperatorAuthMiddleware`.

## Order interlock

`env_overrides.py` registers every non-empty `temporary_env` call before changing `os.environ`.

- `POST /api/trades/{id}/approve` keeps the kill switch, status, and typed-ticker checks first. It then takes an order lease. An active override refuses the approval with `blocked_by=env_override_interlock`, names the override source and keys, and leaves the trade pending.
- While a lease is held, new overrides wait. The kill switch is checked again inside the lease.
- Dashboard scans and local backtests run inside `research_env_scope`. This covers `backtest._override_env` and the `backtest_intelligence` env swap, which bypass `temporary_env`.
- The onboarding paper order takes an exclusive lease that sets `EXECUTION_SHADOW_MODE=1` and refuses while an override is active.
- Overlapping overrides on one key now restore the original value even when they exit out of order.

Every dashboard scan sets `SIGNAL_TOP_N=0`, so live approval is refused for the duration of a scan or local backtest.

## Changed files

- `webapp/main.py`
- `webapp/static_assets.py`
- `webapp/runtime_identity.py` (new)
- `webapp/static/index.html` (import map and identity block)
- `env_overrides.py`
- `tests/test_omega2_cache_versioning.py` (new)

## Evidence

- `python -m ruff check` and `python -m ruff format --check` on the five Python files: passed.
- `python -m mypy webapp/runtime_identity.py webapp/static_assets.py env_overrides.py`: no issues.
- Related tests: 138 passed, 3 pre-existing failures. Covered `test_static_router`, `test_main_auth_guards`, `test_wave3_local_auth`, `test_scan_to_execute`, `test_scan_catalog`, `test_scan_detail_chart_ui`, `test_onboarding_shadow_quote`, `test_last_scan_isolation`, `test_backtest_hub_api`, `test_wave4_hub_compact`, `test_temporary_env`, `test_omega2_cache_versioning`, `test_omega2_effective_config`, `test_web_safe_routes`.
- HTML contract tests: 136 passed.
- `tests/test_static_router.py::test_app_js_sse_uses_builder_for_api_key_compat` fails because `app.js` does not contain `new EventSource(buildSseUrl())`. The pre-Omega-II baseline has the same content.
- Two `test_scan_detail_chart_ui.py` SRI failures come from the vendored chart file, which matches the baseline byte for byte.
- Runs used a temporary pytest plugin outside the repo that stubbed `write_live_entry_shadow_compare_report`, active-scan markers, experiment harvest, desk and brief ticks, and redirected the audit log.
- Identity capture took about 0.15 s for 417 backend files. The first manifest took about 0.02 s and a refresh about 0.01 s.
- Artifact: `validation_artifacts/omega2/cache_versioning.json`.

## Browser verification after restart

1. Open `https://127.0.0.1:8182/` with DevTools open and reload normally.
2. Confirm the console has no import-map or module-loading errors and the dashboard finishes booting.
3. In the console, run `window.appVersion` and `JSON.parse(document.getElementById("runtimeIdentity").textContent)`. Both must show the same `asset_version`, shaped like `39c02b887b7e-dirty-<12 hex>`.
4. Inspect the Network panel filtered to `.js`. Every `/static/` JS request must end in `?v=<asset_version>`, and no path may appear both with and without the query. Check `panels/governmentNews.js`, `panels/jobHeartbeat.js`, and `panels/scanStudio.js`.
5. Run `performance.getEntriesByType("resource").map(e => e.name).filter(n => n.includes("/static/") && n.includes(".js") && !n.includes("?v=" + window.appVersion))`. The result must be empty.
6. Fetch `/api/health` and confirm `data.identity.asset_version` equals `window.appVersion` and the `X-Asset-Version` header matches.
7. Confirm `/api/runtime-contract` reports the same identity and no "App version mismatch" appears.
8. Open Scan studio, the government news and job heartbeat panels, and the Backtest hub to confirm panels render.
9. With an operator session, open `/api/config/effective` and `/api/runtime-identity?check_drift=1`. `backend_drift.restart_required` should be false. Without credentials both must return 401.
10. Do not approve a live trade to test the interlock. `/api/runtime-identity` shows `active_env_overrides` while a scan or backtest runs.

## Limitations

- `app.js` does not yet compare the page identity with later API responses, so a tab left open across a restart is not warned.
- Browsers without import-map support fall back to bare nested URLs, which still revalidate.
- Existing snapshots remain `unstamped`. `core/trading_os/provenance.py`, retest and government-news snapshots, and offline research artifacts were outside this assignment.
- The interlock covers the local dashboard process. SaaS approval and the separate `main.py` bot loop are unchanged. Profile saves and plugin-mode writes are persistent operator changes and are not treated as overrides.
- `validate_all.py` was not run because it rewrites shared artifacts.

## Required next action

1. Orchestrator restarts the dashboard and performs the browser verification above.
2. The `app.js` owner extends `validateRuntimeContract` to compare `window.appVersion` with `identity.asset_version`.
3. The Trading OS owner records `source_identity` alongside `code_version`.
