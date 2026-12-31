# 30 — Runtime swarm: API performance evidence

Date: 2026-12-29. Status: **EVIDENCE ONLY / NOT COMPARABLE / NO PROMOTION**.

This pass is offline. The dashboard at `https://127.0.0.1:8182/` was not started, restarted, or benchmarked. No route, runtime, scanner, scoring, exit, quality-gate, plugin, `.env`, ledger, or protected UI file was edited. No live order, Schwab call, paid API, commit, stash, or branch switch occurred.

Ledger quotes, unchanged:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks `control_legacy` at PF mean **1.089** / worst era **0.903**. `breakout_vol_120` remains in `unranked_insufficient_sample` with null PF. Empty books are not a profit factor.
- Locked cycle-4 preregistration sha256 `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- Prospective amendment sha256 `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- Prospective evidence ledger sha256 `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

## What was built

Owned files only:

- `research/omega2_runtime_audit_swarm.py` — pure offline loader and comparator
- `tests/test_omega2_runtime_audit_swarm.py` — synthetic cases
- this report

The helper reads stored `omega2_runtime_bench/1` JSON. It checks tree, `runtime_content_hash`, asset version, build, workload profile, sample sizes, latency units (seconds), transfer bytes (`compressed_bytes`) versus decoded bytes, and endpoint names/paths. Missing or malformed numbers stay `null`. They are not coerced to zero. Slow p95/p99 and large payloads are evidence flags. The result always sets `promotion: false`, `causality: not_claimed`, and `improvement: not_claimed`.

Evidence thresholds used only as flags, not SLOs: warm p95 ≥ 0.250 s, warm p99 ≥ 0.500 s, decoded ≥ 100,000 bytes, transfer ≥ 50,000 bytes. Stored smoke runs have `n < 100`, so every warm `p99` is `null` with note `n<100; p99 not statistically meaningful`.

## Stored artifacts

| Artifact | sha256 | generated_at | profile | requests | tree / hash | asset_version | build |
|---|---|---|---|---:|---|---|---|
| `validation_artifacts/omega2/runtime_bench_stabilization_before.json` | `0ab079dd2df76b886913a98bdb87fa85622d18a8173b62490813d43e18e54e5f` | 2026-12-29T02:50:05.787254+00:00 | smoke | 185 / 185 HTTP 200 | `10b8abd137b1` | `39c02b887b7e-dirty-da4027a2bfd7` | `da4027a2bfd7` |
| `validation_artifacts/omega2/runtime_bench_stabilization_after.json` | `6b47601194ddd8fd52bbcff0498ca4eef05f757c8e855634368e9ba755a79f71` | 2026-12-29T02:59:27.522106+00:00 | smoke | 219 / 219 HTTP 200 | `10b8abd137b1` | `39c02b887b7e-dirty-338a76ab12cb` | `338a76ab12cb` |
| `validation_artifacts/omega2/runtime_bench_stabilization_current.json` | `7b58beba3b634998b28121ba05d457412fa262aadcaa32babf27c90a0fadf54b` | 2026-12-29T04:23:46.753558+00:00 | smoke | 221 / 221 HTTP 200 | `1cf92a7ec323` | `39c02b887b7e-dirty-5c4022089394` | `5c4022089394` |

All three used the same smoke sample config: `warm=5`, `heavy_warm=3`, `broker_warm=3`, `workers=4`, `concurrent_requests=28`, method GET, base URL `https://127.0.0.1:8182`. Identity schema `omega2`. `stable_during_run: true` on each file.

Command:

```powershell
python research/omega2_runtime_audit_swarm.py --stored-stabilization
```

## Comparability verdict

None of the three stored pairs is comparable. Deltas were therefore left `null`. Report 18 already warned that the before/after pair is an older identity and is not proof of improvement against the current tree. This helper adds a second blocker: before and after share backend tree `10b8abd137b1` but not asset version or build.

| Pair | Status | Blockers |
|---|---|---|
| before vs after | `NOT_COMPARABLE` | `asset_version` `39c02b887b7e-dirty-da4027a2bfd7` vs `39c02b887b7e-dirty-338a76ab12cb`; `build` `da4027a2bfd7` vs `338a76ab12cb` |
| after vs current | `NOT_COMPARABLE` | tree/hash `10b8abd137b1` vs `1cf92a7ec323`; asset version and build also differ |
| before vs current | `NOT_COMPARABLE` | same tree/hash, asset-version, and build mismatches |

Against expected current tree `1cf92a7ec323`, before and after are flagged `stale_identity`. Current is not stale against that stored tree. This pass did not recompute disk identity, so the stored current tree is not claimed to match the files now on disk.

Workload state also differs even where names match. Before/after `/api/scan/status` decoded **303 / 304** bytes with identity encoding. Current decoded **1,241,296** bytes and transferred **94,209** gzip bytes. That payload gap is recorded as a current-run size flag. It is not treated as a regression caused by a code change, because the runs are not comparable.

## Current stored smoke, evidence flags only

From `runtime_bench_stabilization_current.json`. Latencies are seconds in the JSON.

| Endpoint | warm n | p50 s | p95 s | p99 | decoded B | transfer B |
|---|---:|---:|---:|---|---:|---:|
| `/api/health` | 5 | 0.00694 | 0.00942 | null | 648 | 648 |
| `/` | 5 | 0.06998 | 0.43895 | null | 233,895 | 45,736 |
| `/api/config/effective` | 5 | 0.13450 | 0.25193 | null | 71,389 | 7,717 |
| `/api/scan/status` | 3 | 0.05360 | 0.05583 | null | 1,241,296 | 94,209 |
| `/api/backtest-hub?view=summary` | 5 | 0.01083 | 0.01434 | null | 54,824 | 7,913 |
| `/api/backtest-hub?view=full` | 5 | 0.03288 | 0.04185 | null | 482,466 | 24,789 |
| `/api/portfolio` | 3 | 0.30620 | 0.34764 | null | 6,130 | 1,367 |
| `/api/position-intel` | 5 | 0.26760 | 0.37708 | null | 7,014 | 1,800 |

Flags on that file: slow p95 on dashboard HTML, config/effective, portfolio, and position-intel; large decoded payloads on dashboard HTML, scan/status, and hub full; large transfer payload on scan/status. Intel background completion on the same file is **22.297 s**, `completed: true`, `final_status: complete`. Transfer totals: 1,801,250 compressed / 19,531,612 decoded. Duration 55.3 s.

Reports 14, 17, and 18 remain the narrative context: live HTTP numbers after restart were busy-machine measurements; report 18 recorded the same current scan/status size and said a same-profile after-bench was not run because the process was not restarted. This pass did not rerun those live checks.

## Static hot-path inspection

No runtime code was changed. Concrete bounded-response, pagination, or cache opportunities:

1. `webapp/main.py:3111-3146` — `GET /api/scan/status` defaults `view` to `full`. Idle responses load the stored last scan through `_load_isolated_last_scans` (`1985-2004`) and `_load_state` (`1929-1938`). Summary trimming already exists in `_scan_status_summary` (`3077-3108`) and is applied only when `view=summary` (`3144-3145`). Current stored bench decoded 1,241,296 bytes on the default path. Report 18 TestClient on then-current code recorded 2,495,890 full vs 55,396 summary; that TestClient figure was not remeasured here. Proposed fix: make pollers request `view=summary`, and keep the full blob opt-in.

2. `webapp/main.py:3149-3171` and `webapp/static/app.js:6157` — `GET /api/scan-lifecycle` also defaults to full. `_scan_lifecycle_payload` (`1075-1142`) copies `signals`, `shortlist_signals`, and full diagnostics when a scan is completed, failed, or idle. Polling already uses `?view=summary` at `app.js:4601` and `app.js:5304`. Completion then fetches the full lifecycle at `app.js:5367`. Failure refresh at `app.js:6157` still requests the unbounded path. Proposed fix: keep summary as the poll default and fetch full rows only when the table needs them.

3. `webapp/main.py:2821-2898` and `webapp/static/app.js:4075` — `GET /api/status` defaults to `full` and the dashboard polls it without `view=summary`. `_status_summary` (`3065-3074`) already drops last-scan signal and diagnostics blobs. Proposed fix: poll `/api/status?view=summary`.

4. `webapp/main.py:2765-2772` and `core/effective_config.py:985-997` — `/api/config/effective` rebuilds the inspector on every request, including `.env`, ledger, and promotion-ledger reads. Current stored warm p50 is 0.13450 s and decoded size is 71,389 bytes. Proposed fix: a short TTL cache keyed by inspected file mtimes, still fail-closed if a source cannot be read. Do not cache secrets.

5. `webapp/main.py:3878-3882` — `/api/portfolio` calls `get_account_status` on every GET. Current stored warm p50 is 0.30620 s. Proposed fix: a short display cache with an explicit `as_of`, and no reuse of that cache for order placement.

6. `webapp/main.py:3498-3502` and `3704-3720` — the hub cache is a single slot keyed by `limit` and `view`. Alternating `view=summary` and `view=full` invalidates the other view. Current stored first hub summary was 4.06295 s; forced hub summary miss was 1.13888 s. Proposed fix: two cache slots, one per view.

7. `webapp/tenant_dashboard.py:2601-2634` — SaaS `/api/scan/status` also defaults to `full` and returns the stored last scan. Proposed fix: the same summary default as local, after a tenant payload measurement.

8. `webapp/routes/position_intel.py:56` and `705-728` — Intel already has a 300 s cache and `hydrate=1` background mode. Current stored completion was 22.297 s. Proposed fix: keep hydrate for dashboard reads; do not treat completion time as an HTTP p95.

`GET /api/health` (`webapp/main.py:2198-2213`) includes identity, but the current stored decoded size is 648 bytes, so it is not a large-payload finding on this smoke. `/healthz` (`2217-2222`) already exists as a tiny liveness probe.

## Verification

- `python -m ruff check research/omega2_runtime_audit_swarm.py tests/test_omega2_runtime_audit_swarm.py` — pass
- `python -m ruff format` on those two files — reformatted, then check pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_omega2_runtime_audit_swarm.py` — **17 passed**
- `python research/omega2_runtime_audit_swarm.py --stored-stabilization` — all three pairs `NOT_COMPARABLE`, `promotion: false`

Full `validate_all.py`, live dashboard checks, and a new runtime bench were not run.

## Limitations

- Stored benches are smoke profiles with 3–5 warm samples. p99 is unmeasured on every endpoint.
- The live 8182 process was not inspected in this pass. Current stored numbers describe the process that wrote `runtime_bench_stabilization_current.json` at 2026-12-29T04:23:46Z, tree `1cf92a7ec323`.
- Disk identity was not recomputed. Later uncommitted work may have moved the tree since that bench.
- Scan/status size depends on the stored last scan. Before/after 303-byte bodies and the current 1.24 MB body are different observed payloads, not a controlled A/B.
- Static inspection proposes fixes. It does not measure the effect of those fixes.
- This report is not release approval and not promotion evidence.

## Required next action

1. After an operator-controlled restart, rerun the same smoke or full profile on one frozen tree/hash/asset version, then compare with this helper.
2. If poll payload size is still large, apply the summary-view and cache changes above in a separate authorized edit. Do not treat a later faster run as causal until identity, profile, sample size, units, and endpoints match.
3. Keep `plugin_live` at `regime_v2_only`. Plugin LIVE stays blocked.
