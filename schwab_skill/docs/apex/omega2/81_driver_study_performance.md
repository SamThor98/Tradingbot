# 81 — Driver study performance and cache identity

Date: 2026-12-29 Central. Status: **IMPLEMENTED LOCALLY / NOT DEPLOYED / NOT PROMOTED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty work was preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No plugin mode, `.env`, ledger, phase gate, scanner, scoring, backtest, exit, quality-gate, order, Schwab, paid-data, or scheduler change.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This pass does not score a trading book.

Protected hashes, unchanged:

| File | SHA-256 |
|---|---|
| `signal_edge_ledger.json` | `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` |
| `phase1_progress_signal_gate.json` | `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` |

## Owned files

- `core/driver_study_service.py`
- `core/driver_study_cache.py` (new)
- `tests/test_driver_study_cache.py` (new)
- this report

Not edited: routes, panels, `core/driver_studies.py`, `core/driver_study_sources.py`, `core/driver_study_delivery.py`, `core/industry_study.py`, compact cache files, scanner, scoring, backtest, exits, quality gates, `.env`, ledgers.

Backups of pre-edit bytes:

| Backup | Path |
|---|---|
| Original service before this pass | `%TEMP%\omega2_driver_study_perf_20261230T032845Z` |
| Service/cache/test before red-team repair | `%TEMP%\omega2_driver_study_perf_redteam_20261230T033136Z` |
| Service/cache/test/report before identity-None fail-closed | `%TEMP%\omega2_driver_study_identity_none_20261230T033832Z` |

| File | Pre-pass SHA-256 | Bytes |
|---|---|---|
| `core/driver_study_service.py` | `ac7934bef1808f3ae802b360e1018c3aa213da8f93c268048deebd494a51c269` | 35941 |

End hashes:

| File | SHA-256 | Bytes |
|---|---|---|
| `core/driver_study_service.py` | `513597b9f54ee2a231984d7051d89b20b03b2756ce5dbd76df9585f251793ad8` | 41098 |
| `core/driver_study_cache.py` | `65e7871257443f6ba6ccd23ef07efc211f38334c7cc0c0ba8ba504142eb11da4` | 11344 |
| `tests/test_driver_study_cache.py` | `6fa72d88df6c0d424972469af256905c4a52de440046a9b88239c439cee66513` | 27557 |

## Why

Root measured isolated preview cold `/driver-studies` at about 14.68 s and 280 KB, and `/industry` at about 3.54 s. Report 72 already recorded cold daily assembly near 14 s before summary serialization. The previous service cache used a 45-second TTL, a shallow copy, and no source-file identity. That could return a stale payload after a local file change and could recompute on every concurrent miss.

This pass profiles the actual local compact cache offline and replaces the TTL map with bounded in-memory single-flight memoization. Rolling OLS stays in `core/driver_studies.py`, which this pass does not own, so first-request compute cost is unchanged. Warm and concurrent repeats reuse a completed payload only when cutoff, parameters, resolved root, canonical selected path, and SHA-256 still match.

## Offline profile, actual compact cache

Guards: `socket` blocked, `.env` opens blocked, no dashboard start, read-only `D:\TradingBot\data\eodhd\compact`, `as_of=2026-12-29`.

Load and model split, one process, after imports:

| Step | Result |
|---|---|
| USO load | unavailable, 0.004 s |
| XLE / SPY / CVX / XOM / CAT / GE / WMT loads | 0.13–0.26 s each |
| Daily `run_driver_study` per name | 0.95–1.99 s, n=4016, rolling=3957 |
| Weekly `run_driver_study` per name | 0.25–0.47 s, n=833, rolling=808 |
| Monthly sector load, 11 ETFs | 1.92 s |
| SHA-256 of driver source set | 0.024 s |
| Deep copy of full daily payload | 0.162 s |

The cold daily cost is the five rolling studies, not parquet I/O. Efficient recomputation of those windows would require editing the engine, which is outside this ownership.

## Cache contract after red-team repair

`build_driver_study_payload` and `build_industry_study_payload` keep the same public arguments and successful payload fields. `use_cache=False` still bypasses the memo.

Cache key includes:

- study kind and request parameters (`frequency` or industry dataset/signal/lookback/skip/costs/`from`/`through`)
- inclusive `as_of` cutoff
- resolved compact-root identity
- for each allowlisted symbol the assembler actually reads: canonical selected relative path and SHA-256

Driver identity reads only `USO`, `XLE`, `SPY`, `CVX`, `XOM`, `CAT`, `GE`, `WMT`. COP/EOG/VLO/DAL stay off the identity because they are not allowlisted and are not loaded. Industry identity reads `SPY` plus the 11 sector SPDRs.

Canonical path matters. The adapter prefers `eod_extra` over `eod`. The same bytes copied into `eod_extra/CVX.parquet` change identity from `eod/CVX.parquet` to `eod_extra/CVX.parquet` and force a miss. Basename-only identity is not used.

Completed LRU is bounded at 8 entries. Distinct in-flight keys are also bounded at 8. A waiter joins the existing flight for the same key. Extra distinct keys wait for a slot, then fail closed with `inflight_key_bound` if the bound holds.

If a compact dir is present and hashing or path resolution fails, the service returns `source_identity_unavailable` with no measurements. It does not compute. Missing individual files remain a stable null receipt `(ticker, None, None)` and are not treated as identity failure. An empty or absent compact-dir scope still follows the existing unavailable compute path.

If source identity changes during compute, the mixed payload is discarded. Compute retries at most twice. If a retry finds identity unavailable, or identity is unavailable after compute, leader and waiters receive `source_identity_unavailable` and no measurements. If identity stays available but keeps changing, the fail-closed reason is `source_identity_changed_during_compute`. Nothing unverified is stored.

Identity checks detect an observed change between the before and after receipts. They do not certify an immutable snapshot and do not claim ABA safety if files change and later return to the same bytes.

Only deterministic complete payloads are stored: driver `status=="ok"` with `compute.bound_hit` false and no transient unreadable/budget reasons; industry `ok==true` and `status=="ok"`. Bound-hit, `local_cache_unreadable`, unknown, partial, invalid, and fail-closed results are returned and not cached.

Returned payloads are deep-copied so a caller mutation cannot poison the memo.

## Actual timing and exact payload comparison

Same guards and compact root. Frozen source identity at measurement time:

Driver root `D:\TradingBot\data\eodhd\compact`

| Ticker | Canonical path | SHA-256 |
|---|---|---|
| USO | missing | missing |
| XLE | `eod_extra/XLE.parquet` | `22c32145501b05de620a7f95bd25bb9f849e29960453e590f8513e077815ce1d` |
| SPY | `eod_extra/SPY.parquet` | `f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94` |
| CVX | `eod/CVX.parquet` | `e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7` |
| XOM | `eod/XOM.parquet` | `c2eb80097e97d6dfe86e2027c74954f222ca92b546022e184054fd021ac76ed7` |
| CAT | `eod/CAT.parquet` | `c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8` |
| GE | `eod/GE.parquet` | `af20936560a126725807119da91f9a4aec4023c047b8d39b8c25b4ad7cf77ccb` |
| WMT | `eod/WMT.parquet` | `c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f` |

Industry files, all under `eod_extra/`:

| Ticker | SHA-256 |
|---|---|
| SPY | `f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94` |
| XLB | `895009b0d634a9a5e7e99d95900063134e4a5f3cfed30a2389e5b8e87274ad35` |
| XLC | `52a7af142bb6b1b8fd6550295d081188905ab993b5371d71e579db71b2e49ef5` |
| XLE | `22c32145501b05de620a7f95bd25bb9f849e29960453e590f8513e077815ce1d` |
| XLF | `4bc3e4492125b8ab99a68bc4a01046db9c53643092f7d9c3381f0887b7c1bd3f` |
| XLI | `93a626b398a430952bdd5cdc8c98f385a6595dc82bba4a15ee951fb3005725e8` |
| XLK | `f580f58f8bdce08ae3593c0a2d73e6c0c3d2ecc7e98bed34be545086765782e4` |
| XLP | `04cce0f4a1420e90880691e21997401ff0cc7a142fb02a202bd802e9c29c0f77` |
| XLRE | `7b302ed566c5fc031867c3bc1b7f06cbeda930bcabce06b7520475f89905760c` |
| XLU | `0540c5a05f153defca45f58cb5c827062057c89c82eb39d3c1b81727c8061f6d` |
| XLV | `4600ac56c5d037a4881f95042d4f8c361a4f5f13b6f341e95fe76cd5276945ca` |
| XLY | `74d12770a7be240c970963a484bd2028286d607e850c6d012a5c88c134e3807c` |

Identity was unchanged after the reads. Coefficients below are measurements of those frozen files, not a promotion input.

| Run | Cold s | Warm s | Uncached s | Warm equals cold | Stable warm equals uncached |
|---|---:|---:|---:|---|---|
| daily | 7.9058 | 0.1600 | 6.4710 | yes, exact `==` | yes, after dropping `compute.elapsed_sec` |
| weekly | 2.5491 | 0.0650 | 2.6038 | yes, exact `==` | yes, after dropping `compute.elapsed_sec` |
| industry 12-1 | 2.2874 | 0.0276 | 2.2728 | yes, exact `==` | yes, exact `==` |

`compute.elapsed_sec` is a wall-clock field, so an uncached recompute cannot match it. Every other JSON field matched.

Daily `deliver_driver_study_payload(..., view="full")` preserved every rolling row: 4,987,693 bytes full / 306,382 bytes summary. Full rolling counts stayed 3957 per name. Summary display counts were CVX 235, XOM 234, CAT 229, GE 228, WMT 238. Headline exposures, stock percent per 1% XLE move: CVX 0.86781977, XOM 0.85466191, CAT 0.29710577, GE 0.19740896, WMT -0.06658886; n=4016; sample 2011-01-04 to 2026-12-29.

Weekly full export 1,026,290 bytes / summary 284,300. n=833, rolling 808, sample 2011-01-14 to 2026-12-24. Daily n and weekly n stayed on separate keys.

Industry full 804,834 bytes / summary 33,189. Ending net equity `0.8834003081789282`, CAGR `-0.008323157723829855`, max drawdown `0.2071862406766294`, 178 months. Full export kept 178 months. Summary ending equity matched. `frequency=hourly` stayed `invalid` / `invalid_frequency`.

These are offline service timings, not a live 8182/8183 HTTP claim. Preview 14.68 s was not remeasured because this pass did not restart or call those processes.

## Validation

From `schwab_skill/`:

```text
python -m ruff check core/driver_study_cache.py core/driver_study_service.py tests/test_driver_study_cache.py
python -m ruff format --check core/driver_study_cache.py core/driver_study_service.py tests/test_driver_study_cache.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_cache.py tests/test_driver_study_service.py
$env:DRIVER_STUDY_ACTUAL_CACHE='1'; python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_cache.py::test_actual_compact_daily_weekly_industry_cache_match
```

Results:

- ruff check — pass
- ruff format --check — pass
- default cache + service suite — **24 passed, 1 skipped** in 22.51 s. The actual compact regression is opt-in and skipped unless `DRIVER_STUDY_ACTUAL_CACHE=1`.
- explicit actual compact regression — **1 passed** in 20.23 s
- post-fix actual remeasure — warm daily equals cold; CVX/XOM/CAT/GE/WMT coefficients and industry ending equity unchanged on the same source hashes

Covered: allowlisted identity symbols only, warm/cold/uncached match, full export rolling preservation, source mutation, same-bytes `eod_extra` path priority, daily/weekly/`as_of` isolation, industry lookback isolation, invalid inputs, concurrent single-flight with join timeout, mid-compute mutation, bound-hit and unreadable non-caching, caller mutation isolation, completed and in-flight bounds, present compact-dir identity `None` fail-closed, identity good→changed→`None` with no measurements, and missing compact-dir scope remaining on the unavailable compute path.

## Limitations

- First-request daily assembly is still about 6–8 s offline because rolling OLS lives in the unowned engine.
- Warm daily is about 0.16 s because identity rehashes the source files and the 5 MB payload is deep-copied.
- Live 8182/8183 were not restarted, so the running processes still have the old TTL cache until an authorized restart.
- Compact closes remain split-adjusted price, not dividend total return. XLE is an energy-equity proxy, not WTI spot. Associations are not alpha.
- Cache identity detects observed before/after change. It is not an immutable snapshot certification and does not claim ABA safety.

## Required next action

Keep the files uncommitted. After a separately authorized dashboard restart, verify Research Drivers and Industry on the correct runtime with daily/weekly and industry parameters, summary versus `view=full` export, and that a second identical request is the warm path. Do not promote. Plugin LIVE stays `regime_v2_only`.
