# 100 — Relationship study route integration and operating-history review fix

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / DESCRIPTIVE / NOT QUALIFIED / NO PROMOTION / NOT ALPHA**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Pairwise correlations are descriptive contemporaneous measurements. They are not a ranking, hedge ratio, residual alpha, or causal claim.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_company_operating_history_route_integration.py`
- `tests/test_research_relationship_study_route_integration.py` (new)
- this report
- `validation_artifacts/omega2/report100_relationship_study_route.json`

Backup before this wave, SHA-256 matched:

`%TEMP%\omega2_relationship_route_20261230T042222Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `9e268d0bfa247bc351586b01f49e7423ae75fb530189ada641d200ed310dc5ae` | 90562 |
| `webapp/routes/tenant_research_desk.py` | `3a062a9949c0853dde8cd2bac7c79bb75c791ffb50cd693e6a634d79bb26cd44` | 50601 |
| `tests/test_research_company_operating_history_route_integration.py` | `684271d7de03ab04a8303c96aca5c575d1f52887890f835b44d7f4629c1dd7f2` | 24797 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `1d619e6be4cea1cb9e2a746cc9a1eacf370fd558c69e56f008abcfec3d9dc180` | 98400 |
| `webapp/routes/tenant_research_desk.py` | `d237eeed99899b0df076099b47d84295a5c2caba579222a42a48078e28136940` | 54042 |
| `tests/test_research_company_operating_history_route_integration.py` | `012c3a8d81568b3c951472116d0d66af21ed1efad8b476b118eb48a7e75dcc44` | 25970 |
| `tests/test_research_relationship_study_route_integration.py` | `58ec5f745b151e74ab2f8da6608fb9b1a4e609e020236892a2c4490423d66487` | 16202 |

`core/research_relationship_study.py` stayed at sha256 `198e0b5bf96efceaaf48914c3addc11a3d94ce1660e344cd588c2a83ba6bc3c5`. `core/research_company_operating_history.py` stayed at sha256 `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153`.

## Operating-history review fix

Independent review approved the operating-history route and asked to stop the redundant preflight `_reviewed_operating_history_pins_ok` that full-read submissions and ZIP members before a size check.

That helper is gone. The route now:

1. Rejects any query key other than `ticker` and `as_of` before filesystem work.
2. Validates ticker and cutoff before `operator_company_operating_history_scope()`.
3. Injects only `reviewed_live` plus the fixed compact, `companyfacts.zip`, and saved submissions directory. Callers cannot supply `source_profile`, `test_fixture`, or a path.
4. Trusts the reviewed core assemble, then checks response pins against `REVIEWED_PINS` without a second source read.
5. Closes non-`ok`/`partial` payloads so `quarter_count` stays `null`, not `0`.

Loopback/auth stays on the existing operator `Depends(_require_api_key_if_set)` router and tenant JWT.

Live isolated TestClient after the fix: AAPL `ok` 12 quarters / 60 receipts; NVDA `ok` 12 / 71; CVX `partial` 12 / 45. Extra `source_profile=test_fixture` returns `invalid` / `unexpected_query_parameter` with `quarter_count: null`.

## Relationship-study route contract

Exact authenticated operator GET:

`/api/research-desk/relationship-study?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29`

Query accepts only `tickers` and `as_of`. The server injects the fixed compact root. Callers cannot supply a directory or scope. Accepted names are only `AAPL`, `NVDA`, `CVX`, `CAT`, `WMT`, and `SPY`. The core wider 40-name allowlist is not exposed: route sanitize rewrites `universe.allowlist` / `accepted_universe` and the same fields under `renderer.universe`, and drops `liquid_issuers`.

Only reviewed names and cutoff `2026-12-29` proceed to filesystem. Other tickers return `rejected` / `ticker_not_reviewed`. Other or malformed cutoffs return `invalid`. Extra query keys return `unexpected_query_parameter` before scope I/O.

Tenant GET returns a static closed envelope before disk or core import: `unavailable` / `tenant_local_reads_forbidden`, `count: null`, empty pairs.

## Actual TestClient payloads

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets.

Five-name operator GET: status `ok`, reason `null`, tickers `AAPL NVDA CVX CAT WMT`, as-of `2026-12-29`, pair count **10**. Every raw / residual / down-market cell is `measured` with n=252 / 252 / 127.

| Pair | Raw Pearson | Residual Pearson | Down-market Pearson |
|---|---:|---:|---:|
| AAPL / NVDA | 0.11528998101267472 | -0.22303898026054242 | 0.09063378838920826 |
| AAPL / CVX | -0.11701177051518452 | -0.04155238149978943 | 0.18322845843851773 |
| AAPL / CAT | 0.060383388661323784 | -0.24244211261484094 | -0.10248083456605135 |
| AAPL / WMT | 0.1819068546975327 | 0.18391782468432563 | 0.15397806495377483 |
| NVDA / CVX | -0.13209233283571933 | 0.03750527103845526 | -0.020838892182324376 |
| NVDA / CAT | 0.46442216861206254 | 0.0014640004932324421 | 0.40917970135588766 |
| NVDA / WMT | -0.08246215475545135 | -0.14872057911616077 | -0.14976463088865677 |
| CVX / CAT | -0.10440994192282348 | 0.04951932972793622 | 0.05289971031937294 |
| CVX / WMT | 0.06841293519883201 | 0.07667176130879678 | 0.17660277617200346 |
| CAT / WMT | 0.01686535334977207 | -0.002440719162814855 | -0.05011747138959187 |

Six-name operator GET: status `partial` / `partial_coverage_or_unmeasured_pairs`, pair count **15**. The original 10 stock pairs are unchanged. Each SPY residual cell stays unknown: `value: null`, `status: constant_series`, `reason: near_constant_residual`. Raw and down-market SPY cells remain measured.

| Pair | Raw Pearson | Residual | SPY-down Pearson |
|---|---:|---|---:|
| AAPL / SPY | 0.3614694691860339 | null / `near_constant_residual` | 0.3253427897108928 |
| NVDA / SPY | 0.7188721959842713 | null / `near_constant_residual` | 0.6695642037479929 |
| CVX / SPY | -0.21913512914770297 | null / `near_constant_residual` | 0.13137275808260568 |
| CAT / SPY | 0.6449608674370052 | null / `near_constant_residual` | 0.4473173250031317 |
| WMT / SPY | 0.029040215111438335 | null / `near_constant_residual` | 0.010410849734291582 |

Rejected `AAPL,MSFT`: `rejected` / `ticker_not_reviewed`, empty pairs. Cutoff `2026-12-28`: `invalid` / `as_of_must_be_fixed_cutoff`. Extra `compact_dir`: `invalid` / `unexpected_query_parameter`. Tenant five-name GET: `unavailable` / `tenant_local_reads_forbidden`. Response identity matched requested tickers and as-of. Dumps contained no `MSFT`, no absolute path, and no `.env` / key names. `trade_rank`, `causal_claim`, `promotion`, and `alpha_claim` are false.

## Validation

From `schwab_skill/`:

- `python -m ruff check` and `python -m ruff format --check` on the four owned files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_company_operating_history_route_integration.py tests/test_research_relationship_study_route_integration.py tests/test_research_cached_screener_route_integration.py` — **30 passed**
- related route suites including watchlist/macro, CIO evidence, and terrain/valuation — **67 passed**

Covered: five-name 10 pairs, six-name SPY residual unknown, extra query, other ticker, invalid cutoff, tenant no-disk, auth guards, response identity, and no path/secret leak.

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Compact `close` is split-adjusted price, not certified total return.
- Accepted universe is the reviewed five names plus SPY, not the core wider liquid-issuer list.
- One 252-session window. Other windows were not scored.
- SPY residual stays unlabeled as zero.
- Live dashboard HTTP was not reloaded. Root later wires the renderer after final review.
- This pass did not edit the core loader or the renderer.

## Required next action

Root may wire the reviewed relationship-study renderer to the stable operator contract after final review. Keep plugin LIVE at `regime_v2_only`. Do not treat this matrix as a trade list, residual alpha, hedge, or promotion evidence.
