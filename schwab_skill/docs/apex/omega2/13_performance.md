# Omega II 13 — Operational performance

Date: 2026-12-28. Status: **harness complete and smoke-tested; portfolio fix applied and awaiting dashboard restart**. No plugin mode, `.env` value, ledger, or historical artifact was changed. The dashboard was not restarted and no live order was placed.

## Rerun command

From `schwab_skill/`, after the dashboard restart:

```powershell
python scripts/omega2_runtime_bench.py --out validation_artifacts/omega2/runtime_bench_post.json
```

To also capture the observed time to the first healthy response, start this before restarting the dashboard:

```powershell
python scripts/omega2_runtime_bench.py --await-startup 180 --out validation_artifacts/omega2/runtime_bench_post.json
```

The smoke recorded here was:

```powershell
python scripts/omega2_runtime_bench.py --smoke --out validation_artifacts/omega2/runtime_bench_pre.json
```

## Harness

`scripts/omega2_runtime_bench.py` talks only to `https://127.0.0.1:8182` and can only send GET requests. It authenticates with the local operator secret in the `X-API-Key` header, resolved through `webapp/local_auth.py` without creating a key file. The secret is redacted from error text and never stored. The TLS connection is pinned to `localhost.pem`. Response payloads are not stored.

| Measure | What is recorded |
|---|---|
| Runtime identity | Exact `/api/health` `tree` as `runtime_content_hash`, plus `revision`, `identity`, and the `X-Runtime-*` headers |
| Startup | Process creation time to `/api/health` `started_at`, launcher time, and the observed first healthy response with `--await-startup` |
| Cache miss | First request per endpoint, classified as `miss`, `miss_background`, `hit`, `stale_while_revalidate`, or `uncached`; settle time for stale caches; forced hub misses by alternating the single-slot hub view |
| Warm | 60 samples per cheap endpoint, 20 for the 2.5 MB `/api/scan/status`, 10 for broker-backed `/api/portfolio` |
| Concurrency | Mixed workload with 8 workers and 200 requests, a 4-way portfolio burst, and health-only and hub-only loads |
| Background completion | `GET /api/position-intel?hydrate=1`, then polls `job_id` every 0.1 s until complete, with per-section ready times |
| Errors | HTTP status counts, transport failures, and `ok=false` envelopes |
| Transfer | Compressed bytes on the wire and decoded bytes for every request |
| Resources | Server CPU and RSS sampled every 0.25 s, overall and per phase |

Each run uses a fresh `X-User` actor, so the scoped Intel cache starts cold on the Omega II backend. If Intel is already complete, the harness forces one `refresh=1` job. On a legacy backend that ignores `hydrate=1`, the result is labeled `legacy_sync`. `/api/runtime-identity` and `/api/config/effective` are included only when `/api/health` reports `identity`. The harness exits 1 when any request fails.

## Smoke results

Artifact: `validation_artifacts/omega2/runtime_bench_pre.json`, recorded 2026-12-28T22:48:41Z against PID 18992.

- Runtime content hash: `c854c6c6814d` (revision `39c02b8`, legacy identity).
- Startup: 1.83 s from process creation to `started_at`; 3.30 s from the launcher start.
- Requests: 147, all HTTP 200, with no transport or envelope errors. An unauthenticated private read returned 401.
- Transfer: 2.52 MB compressed and 30.07 MB decoded in total.
- Server resources over 17.2 s: 18.6 CPU seconds (108% of one core, peak 212%), RSS 372 MB to 421 MB, peak 444 MB. The server was already using 67% of one core during the idle window.

| Endpoint | First ms | First cache state | Warm p50 ms | Warm p95 ms | Compressed B | Decoded B |
|---|---:|---|---:|---:|---:|---:|
| health | 1.8 | uncached | 1.8 | 2.5 | 239 | 239 |
| dashboard_html | 12.6 | uncached | 12.0 | 155.7 | 44,045 | 219,853 |
| public_config | 2.1 | uncached | 2.1 | 6.8 | 442 | 899 |
| runtime_contract | 1.7 | uncached | 1.3 | 1.6 | 189 | 189 |
| scan_status | 114.1 | uncached | 104.4 | 195.2 | 191,507 | 2,553,212 |
| hub_summary | 81.2 | stale | 4.3 | 4.8 | 8,273 | 57,682 |
| hub_full | 537.8 | miss | 14.2 | 15.2 | 25,158 | 429,975 |
| cockpit_market | 206.7 | uncached | 24.9 | 133.5 | 1,602 | 4,589 |
| government_news | 2.7 | hit | 4.2 | 5.6 | 1,430 | 3,296 |
| retest_status | 4.2 | stale | 4.8 | 7.2 | 763 | 6,613 |
| deep_health | 5.8 | stale | 3.1 | 3.9 | 3,174 | 26,304 |
| portfolio | 595.9 | uncached | 638.8 | 714.4 | 1,368 | 6,134 |
| position_intel | 12.3 | hit | 4.2 | 10.3 | 1,205 | 3,703 |

- Forced hub misses took 473 ms for summary and 714 ms for full.
- Stale hub summary and deep health settled in 0.66 s and 0.70 s. Retest status was still stale after the 5 s smoke window.
- Intel answered `hydrate=1` synchronously from its legacy cache in 12 ms, so this smoke observed no research completion.
- The mixed load (4 workers, 28 requests) reached 75 requests/s with p50 28.7 ms and p95 105.5 ms. Two concurrent portfolio reads took about 0.55 s each.

## Portfolio retrieval

`validation_artifacts/omega2/portfolio_profile.json` holds the in-process profile of the `/api/portfolio` pipeline on the live account (1 account, 9 positions).

| Stage | Warm p50 |
|---|---:|
| `execution.get_account_status` | 514 ms |
| `record_equity_snapshot` | 1.1 ms |
| `annotate_portfolio_protection` | 0.4 ms |
| `build_portfolio_summary` | 0.1 ms |
| `PortfolioProvider.normalize_account` | 0.1 ms |
| Serialization and gzip | 0.2 ms |

The cost is the single Schwab `GET /trader/v1/accounts?fields=positions` call. Each call used `requests.get`, which builds a new TLS context and reparses the CA bundle. That setup took about 160–180 ms per call. The remaining time is the broker's response.

### Applied fix

`core/tls_get.py` adds `tls_get`, and `get_account_status` in `execution.py` now uses it for its three GET calls. `tls_get` opens and closes one session per call, as `requests.get` does, and shares only a process-wide verifying `SSLContext`.

- No portfolio data, credential, cookie, header, or socket is shared between calls.
- Certificate and hostname verification stay required. The adapter refuses any unverified or client-certificate request.
- Custom CA bundles (`REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`), proxies, plain HTTP, and a patched `requests.get` all take the stock `requests.get` path.
- Order placement and every other call in `execution.py` are unchanged.

Interleaved live measurements of `get_account_status` (n=10 each):

| Path | p50 | Mean | Min | Max |
|---|---:|---:|---:|---:|
| Before (`requests.get`) | 498.7 ms | 520.5 ms | 448.1 ms | 634.9 ms |
| After (`tls_get`) | 308.4 ms | 319.9 ms | 272.4 ms | 460.7 ms |

Connection pooling was measured separately and saved only about 20 ms more, so it was left out. Every caller of `get_account_status`, including Intel and cockpit portfolio, gets the same saving.

## Changed files

- `scripts/omega2_runtime_bench.py` (new)
- `core/tls_get.py` (new)
- `execution.py` (only `get_account_status`; existing uncommitted hunks preserved)
- `tests/test_omega2_performance.py` (new)

## Evidence

- `python -m ruff check` on the four Python files: clean. `python -m ruff format` on the three new files: clean. `execution.py` was not reformatted because it has many pre-existing format differences.
- `python -m mypy scripts/omega2_runtime_bench.py core/tls_get.py tests/test_omega2_performance.py`: no issues.
- `python -m pytest -q tests/test_omega2_performance.py tests/test_guardrails.py tests/test_protective_orders.py tests/test_circuit_breaker.py tests/test_weekly_holdings.py tests/test_retest_status.py tests/test_book_api.py`: 56 passed, including 13 new cases.
- Artifacts: `validation_artifacts/omega2/runtime_bench_pre.json`, `validation_artifacts/omega2/portfolio_profile.json`.

## Limitations

- The smoke used 3–5 warm samples while the dashboard and machine were busy, so its latencies are indicative only.
- Without `--await-startup`, startup is a lower bound that ends at module import.
- The Intel polling path was verified with a unit test only, because the running server predates `hydrate=1`.
- Per-endpoint CPU includes unrelated background work in the server process.
- GET requests still trigger the server's normal side effects: the daily equity snapshot, background cache refreshes, and the hub disk snapshot. The harness leaves the hub snapshot on the summary view.
- The portfolio fix does not reduce the broker's own response time. The backtest summary was not changed.
- `validate_all.py` was not run because it rewrites shared artifacts.

## Required next action

1. Restart the dashboard and run the rerun command above.
2. Confirm `runtime_identity.identity_schema` is `omega2`, `background_completion.position_intel` reports `background` mode with `completed: true`, and `errors.failures` is empty.
3. Compare `endpoints.portfolio.warm.p50` with the pre-fix value.
4. Follow up on `/api/scan/status`, which returns 2.5 MB decoded per call.
