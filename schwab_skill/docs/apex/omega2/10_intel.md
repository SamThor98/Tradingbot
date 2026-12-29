# 10 — Intel performance and cache isolation

## Status

Complete for the local dashboard. Position Intel now hydrates immediately, runs research in deduplicated background jobs, and stores results only under a fully scoped cache key. SaaS still uses its own per-user cache in `webapp/routes/tenant_position_intel.py`; the patch to adopt this service is described below.

## Latency

Measured in-process with FastAPI `TestClient` on the Intel router against live Schwab data for 7 equity positions. Full numbers are in `validation_artifacts/omega2/intel_perf.json`.

| Measure | Before | After |
|---|---:|---:|
| Cold initial response | 12,155 ms | 29 ms |
| Cold research complete | 12,155 ms | 3,379 ms |
| First conviction rows | 12,155 ms | 1,456 ms |
| Warm cache hit (p50) | 3.8 ms | 4.1 ms |
| Forced refresh complete | 10,808 ms | 6,544 ms |
| Unheld lookup complete (SPY) | 3,565 ms | 1,485 ms |
| Held lookup after portfolio load | not measured | 651 ms |

Cold breakdown:

| Stage | Before | After |
|---|---:|---:|
| Input validation | <0.001 ms | <0.001 ms |
| Context resolution | — | 0.54 ms |
| Account retrieval | 792 ms | 574 ms |
| History provider calls (sum) | 4,867 ms | 4,704 ms |
| Chain provider calls (sum) | 4,986 ms | 6,088 ms |
| Feature calculations | 33 ms | 42 ms |
| Model inference (GARCH) | 1,445 ms | 150 ms |
| Serialization | 0.05 ms | 0.05 ms |
| Cache hydration | 0.03 ms | 0.15 ms |
| Frontend rendering | 5.4 ms | 5.8 ms |

Provider latency dominated the old path because every history and chain request ran one after another. The first GARCH fit also paid for importing `arch`. After the change, provider calls overlap and `arch` loads while the account request is in flight. On identical captured inputs, the new pipeline and the feature-cache path produced output identical to the baseline.

## Changes

- `webapp/position_intel_service.py` (new): `IntelContext`, `IntelCacheKey`, bounded LRU caches, a scoped input and feature cache, and the background job manager.
- `core/position_intel.py`: optional concurrent, incremental execution with cancellation and feature memoization. Default calls stay sequential.
- `webapp/routes/position_intel.py`: context resolution, source timestamps, cache status, hydration and cancellation endpoints.
- `webapp/static/panels/positionIntel.js`: immediate workspace hydration, per-section progress, polling, cancellation, and stale labeling.
- `tests/test_position_intel.py`, `tests/test_omega2_intel.py`: updated and new coverage.

### Request flow

`GET /api/position-intel` and `GET /api/position-intel/lookup` keep their synchronous contract. Adding `hydrate=1` returns at once with a `research` object. The client polls the same endpoint with `job_id`. `POST /api/position-intel/cancel?request_id=&job_id=&subscriber=` releases one subscriber and cancels the job when nobody else is waiting.

Responses add `meta.cache`, `meta.sources`, `meta.timings_ms`, `meta.request_id`, `meta.model_version`, `meta.scope_id`, `overview`, and `research`. `meta.sources` carries the account fetch time, the last daily bar, the latest chain quote time, provider names, and per-security detail.

### Isolation

Cache keys combine operator or tenant identity, account context, security, data timestamp, research configuration, model version, and permission scope. Local identity is a salted HMAC of the operator secret, actor, and bearer token. Account context fingerprints the encrypted token files. A job follows a token refresh only when that job performed the refresh itself. Jobs can be polled or cancelled only from the context that created them. Direct callers of `compute_position_intel_payload` without a context bypass the shared caches.

### Bounds

| Resource | Default | Env override |
|---|---:|---|
| Job workers | 3 | `POSITION_INTEL_JOB_WORKERS` |
| Queued and running jobs | 16 | `POSITION_INTEL_MAX_JOBS` |
| Provider workers | 6 | `POSITION_INTEL_PROVIDER_WORKERS` |
| Payload cache entries | 128 (32 MiB) | `POSITION_INTEL_CACHE_ENTRIES` |
| Input reuse window | 120 s | `POSITION_INTEL_INPUT_TTL_SEC` |

The input cache holds at most 96 entries or 96 MiB, and the feature cache holds 512 rows. `refresh=1` refetches provider inputs. Stale payloads are served for up to one hour and are always labeled `stale` with their original `computed_at`.

## Evidence

- `python -m ruff check` and `python -m ruff format --check` on the touched Python files: clean.
- `python -m mypy tests/test_omega2_intel.py webapp/position_intel_service.py webapp/routes/position_intel.py`: no issues.
- `python -m pytest -q tests/test_omega2_intel.py tests/test_position_intel.py tests/test_landing_trust_contract.py tests/test_wave5_xss_html_sinks.py tests/test_saas_dashboard_parity.py`: 71 passed, including 26 new cases.
- Frontend behavior was exercised in Chromium on the `https://127.0.0.1:8182` origin with a stubbed API: legacy payloads render, sections fill independently, stale refresh is labeled, and cancel and lookup supersession release the right job.

## Limitations

- Each latency figure is a single live run. Back-to-back refreshes slow down because the Schwab market-data rate limiter (110 requests/min, burst 10) paces the provider calls.
- Cancellation is cooperative. Provider requests already in flight finish in the background.
- A token refresh by another process invalidates the cache and orphans an in-flight job's polling identity.
- Caches and jobs are per process.
- The new env overrides are read in the service module because `config.py` was outside this assignment.
- The running dashboard still serves the old backend until it is restarted. The new frontend accepts that legacy response.

## Required next action

1. Restart the local dashboard and confirm the Intel tab at `https://127.0.0.1:8182/?screen=intel`.
2. Adopt the service in `webapp/routes/tenant_position_intel.py`:
   - Build `IntelContext(operator=digest("tenant", user.id), account=digest("tenant-account", credential refresh-token digest), permission_scope=<tenant plan or role>, research_config=research_config(SKILL_DIR), model_version=model_version())`. Do not use `account_context()` there, because tenant skill dirs are ephemeral.
   - Accept the `hydrate`, `job_id`, and `subscriber` query parameters and delegate to `serve_intel(context, security, compute, ...)`.
   - Have `compute` open its own `SessionLocal()` and enter `tenant_skill_dir` and `DualSchwabAuth(auto_refresh=False)` inside the job, since the request session closes when the response returns.
   - Add `POST /api/position-intel/cancel` that calls `get_service().cancel(context, ...)`.
   - Remove the module-level `_cache`, `_compute_locks`, and `_lookup_cache`, and update `tests/test_saas_dashboard_parity.py` to reset the service.
3. Move the `POSITION_INTEL_*` overrides into `config.py` and list the cancel endpoint in `wiki/local-dashboard-endpoints.md`.
