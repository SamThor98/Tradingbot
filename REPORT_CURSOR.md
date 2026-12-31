PASS

# WAVE 6 slice: perf

- Branch: `tb/w6-perf`
- Base: `origin/main` `f2f84843cc674cc44b88d47ea61aab3ce0c678ba`
- Implementation SHA: `36161c768008e8d7fedb31b9c265a9434f5389c7`
- Report commit SHA: `db0d00388920f67d2b3227b3960b54d25c951db1`
- Final commit SHA: `git rev-parse HEAD` on `tb/w6-perf` after this report stamp.
- Slice stayed inside owned files. `webapp/main.py` and `index.html` were not edited.

## Files changed

- `schwab_skill/webapp/perf_helpers.py` (new)
- `schwab_skill/webapp/static/modules/fetchCache.js` (new)
- `schwab_skill/tests/test_platform_perf_w6.py` (new)
- `schwab_skill/tests/js/fetchCache.test.mjs` (new)
- `REPORT_CURSOR.md` (this report)

## What landed

- Weak ETag + `Cache-Control: private, max-age=N` JSON helper with `If-None-Match` → 304.
- `ServerTimingMiddleware` / `install_server_timing` adding `Server-Timing: app;dur=<ms>` only.
- Thread-safe `BoundedTTLCache` with maxsize, TTL, LRU eviction.
- Client `cachedFetch` with in-flight GET dedupe, TTL, stale-while-revalidate, and `invalidateFetchCache(prefix)`.
- `observeLazyPanel(el, loadFn)` using `IntersectionObserver` with immediate fallback.
- Isolated ephemeral-port latency budgets for `/api/health`, `/api/os/home`, `/api/status`, and `/static/modules/fetchCache.js`.
- Optional Playwright DOMContentLoaded + duplicate-fetch check. Chromium launched in this run.

## Test commands and results

From `schwab_skill/`:

```
C:\TradingBot-laptop\venv\Scripts\python.exe -m pytest -q tests/test_platform_perf_w6.py
```

Result: `7 passed in 8.24s`

```
node --test tests/js/fetchCache.test.mjs
```

Result: `7 pass, 0 fail`

```
C:\TradingBot-laptop\venv\Scripts\python.exe -m ruff check webapp/perf_helpers.py tests/test_platform_perf_w6.py
```

Result: `All checks passed!`

```
C:\TradingBot-laptop\venv\Scripts\python.exe -m mypy webapp/perf_helpers.py tests/test_platform_perf_w6.py
```

Result: `Success: no issues found in 2 source files`

Latency probe bound `127.0.0.1` port 0, used a temp SQLite file, and did not create `schwab_skill/webapp/webapp.db`. Reserved ports 8000/8182/8183/8765 were not used.

## Proven issues

1. Live dashboard routes are not faster yet. This slice could not edit `webapp/main.py`, `webapp/static/modules/api.js`, or `index.html`. Helpers and `fetchCache.js` are unused until the hooks below land.
2. `webapp/main.py` `metrics_middleware` currently forces `Cache-Control: no-store` on every `/api/` response. Wiring `cached_json_response` without changing that middleware will overwrite the private max-age header.
3. `api.js` already dedupes concurrent identical GETs, but sequential GETs always refetch. `fetchCache.js` adds the missing TTL/SWR layer; it is not imported by `api.js` yet.
4. `schwab_skill/phase1_progress_signal_gate.json` is absent from this clone, so hash `9790c9b4...` could not be re-read. `signal_edge_ledger.json` sha256 remains `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`. Ledger `plugin_live` remains `regime_v2_only`. This slice did not recompute profit factor.

## Integration hooks (exact 1-line)

```
webapp/main.py: from webapp.perf_helpers import ServerTimingMiddleware, cached_json_response, BoundedTTLCache
webapp/main.py: app.add_middleware(ServerTimingMiddleware)
webapp/main.py: if request.url.path.startswith("/api/") and "Cache-Control" not in response.headers: response.headers["Cache-Control"] = "no-store"
webapp/static/modules/api.js: import { cachedFetch, invalidateFetchCache } from "./fetchCache.js";
webapp/static/modules/api.js: const res = await cachedFetch(path, { ...fetchOptions, credentials: fetchOptions.credentials ?? "same-origin", headers: authed, signal: controller.signal });
webapp/static/app.js: import { observeLazyPanel, invalidateFetchCache } from "./modules/fetchCache.js";
webapp/static/index.html: <script type="module" src="/static/modules/fetchCache.js"></script>
```

Read-only cached routes should `return cached_json_response(request, _ok(...), max_age=5)` and keep `Depends(require_api_key_if_set)` plus `ApiResponse(ok=True, data=...)`. Call `invalidateFetchCache("/api/")` after mutations and Refresh All.

## Sam decisions

None required for this slice. Integrator should decide which read-only `/api/` routes may leave `no-store` and use private max-age + ETag.
