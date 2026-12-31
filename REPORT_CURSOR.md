PASS

# WAVE 6 reviewer: r_signallab_perf

- Branch: `tb/w6-r-signallab-perf`
- Base: `origin/main` `f2f84843cc674cc44b88d47ea61aab3ce0c678ba`
- Reviewed merges: `tb/w6-signallab` (`77bcd0b`) + `tb/w6-perf` (`d7f3744`)
- Signal Lab fix SHA: `9d6484a`
- Perf fix SHA: `3ed72a0b654539fd8cf87d9d0c5fd19cfa079199`
- Report commit SHA: `daac8bc3d70f2e7ed02eec12a13ebb51e6d3e55a`
- Final commit SHA: `git rev-parse HEAD` on this branch after the report stamp.
- `webapp/main.py` and `index.html` were not edited.

## Files changed

- `schwab_skill/core/signal_lab.py`
- `schwab_skill/webapp/routes/signal_lab.py`
- `schwab_skill/webapp/static/modules/signalLab.js`
- `schwab_skill/webapp/perf_helpers.py`
- `schwab_skill/webapp/static/modules/fetchCache.js`
- `schwab_skill/tests/test_signal_lab.py`
- `schwab_skill/tests/test_platform_perf_w6.py`
- `schwab_skill/tests/js/signalLab.test.mjs`
- `schwab_skill/tests/js/fetchCache.test.mjs`
- `REPORT_CURSOR.md` (this report)

## Findings and fixes

### Signal Lab

1. **Lookahead / PIT.** Proved on the synthetic AAA fixture that a signal on date `t` enters at the next session open, not the event close. `forward_window_return` uses `open[t+1]` and `close[t+horizon]`. Event-close entry would have been a different return; the regression now asserts that inequality. Entry rule remains `next_open_after_event_close`.
2. **Overlapping events inflated n.** `high_52w` used `close >= prior 252-session max` with `onset=False`. On the synthetic AAA tape that fired 118 times, including every flat day after the 252-session lookback filled. `volume_breakout` and `gap_up` were also non-onset. All price signals and AND combinations now emit onset-only events.
3. **Candidate label on a losing signal.** `_ci_excludes_zero` treated a strictly negative CI as a candidate. Candidate now requires a strictly positive 20-session excess-vs-SPY interval in both dev and holdout, n ≥ 30, and a non-mixed window. Verdict stays `candidate` or `inconclusive`. The word edge is still forbidden.
4. **Dev / holdout.** Default window remains 2012-2019; 2020+ is labeled holdout in API honesty and in the Lab result HTML. Mixed windows cannot become candidates.
5. **Multiple testing / n / survivorship.** Session counter, Bonferroni alpha, BH note, n < 30, and survivorship flag remain in the payload. The UI now also prints session tests, Bonferroni alpha, BH note, and holdout start.
6. **`POST /api/signal-lab/run` validation.** Invalid dates used to fall through or become a generic failure. Unknown universes were treated as `cached`. Client `cache_dir` could point at `C:\Windows`. Dates are validated first, unknown universes return `ok=false`, and client `cache_dir` is ignored.
7. **Result cache stamp.** Only the first 12 tickers were stamped, and mtime was whole seconds. The stamp now covers every requested ticker and uses `st_mtime_ns`. Adapter extras are part of the cache key. Cached honesty uses 20-session n, not raw event count.
8. **Windows workers.** Default `SIGNAL_LAB_WORKERS=2` used `ProcessPoolExecutor`. From a worker thread that spawn cost ~9s for two tiny scans. On Windows the lab now uses `ThreadPoolExecutor`. Timeout shuts the pool down with `cancel_futures=True` instead of waiting past the deadline. `workers=2` completed in pytest.
9. **Auth.** Router still uses `Depends(require_api_key_if_set)` and `ApiResponse`. Unauthenticated GET `/api/signal-lab/signals` is 401 once the pytest TestClient default `X-API-Key` is removed.

### Perf helpers and fetch cache

1. **ETag / 304.** `cached_json_response` already set weak ETag and `Cache-Control: private`. It now also sets `Vary: Authorization, Cookie, X-API-Key` on 200 and 304 so a shared cache cannot reuse another operator's body.
2. **`BoundedTTLCache`.** Existing tests still show LRU bounds, TTL expiry, and threaded access. No change required.
3. **`fetchCache.js`.** Concurrent GET dedupe worked. Non-OK responses were already uncached. Two real bugs: `invalidateFetchCache` dropped the in-flight map entry but the completing request restashed the old body; `X-Request-ID` in the cache key would have defeated dedupe once `api.js` is wired. Invalidation now bumps a per-key epoch, and request IDs are ignored in the key. The SWR unit test is no longer timing-racy.
4. **`Server-Timing`.** Still duration-only.

## Test commands and results

From `schwab_skill/`:

```
C:\TradingBot-laptop\venv\Scripts\python.exe -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_signal_lab.py tests/test_platform_perf_w6.py tests/test_static_router.py
```

Result: `29 passed in 36.36s`

```
node --test tests/js/signalLab.test.mjs tests/js/fetchCache.test.mjs
```

Result: `13 pass, 0 fail`

```
C:\TradingBot-laptop\venv\Scripts\python.exe -m ruff check core/signal_lab.py webapp/routes/signal_lab.py webapp/perf_helpers.py tests/test_signal_lab.py tests/test_platform_perf_w6.py
```

Result: `All checks passed!`

```
C:\TradingBot-laptop\venv\Scripts\python.exe -m mypy core/signal_lab.py webapp/routes/signal_lab.py webapp/perf_helpers.py tests/test_signal_lab.py tests/test_platform_perf_w6.py
```

Result: `Success: no issues found in 5 source files`

Reserved ports 8000/8182/8183/8765 were not used. Tests did not read `schwab_skill/.env`. Checkout `webapp/webapp.db` was not created.

## Proven issues still open

1. Perf helpers are still unused on live dashboard routes. This reviewer did not edit `webapp/main.py` or `api.js`. `metrics_middleware` still forces `Cache-Control: no-store` on `/api/`.
2. Adapter streams stay `no data yet` until flags and local sources exist.
3. `schwab_skill/phase1_progress_signal_gate.json` is absent. Ledger sha256 remains `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`. `plugin_live` remains `regime_v2_only`. This review did not recompute profit factor.
4. SaaS/`main_saas.py` is still unwired for Signal Lab.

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

Read-only cached routes should `return cached_json_response(request, _ok(...), max_age=5)` and keep `Depends(require_api_key_if_set)` plus `ApiResponse(ok=True, data=...)`. Call `invalidateFetchCache("/api/")` after mutations and Refresh All. Signal Lab routes are already included from `webapp/main.py`.

## Sam decisions

None required to keep this review branch. Integrator still decides which read-only `/api/` routes may leave `no-store` and use private max-age + ETag.
