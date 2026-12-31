# 98 — Company operating history route integration

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / LIMITED DESCRIPTIVE / NOT QUALIFIED / NO PROMOTION / NOT ALPHA**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Operating history is limited descriptive research. It is not a trade recommendation.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_company_operating_history_route_integration.py` (new)
- this report
- `validation_artifacts/omega2/report98_company_operating_history_route.json`

Backup before edits, SHA-256 matched:

`%TEMP%\omega2_company_operating_history_route_20261230T041820Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `34d2473635308069b6ff6b86bc7b423b7c969601f407bb220ad79dfbc0fb2ceb` | 79205 |
| `webapp/routes/tenant_research_desk.py` | `dec9ae7a402a362c3b3aed1a1fb5d3a1e476620751c32ed73a84e32cc62f5fa8` | 48051 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `9e268d0bfa247bc351586b01f49e7423ae75fb530189ada641d200ed310dc5ae` | 90562 |
| `webapp/routes/tenant_research_desk.py` | `3a062a9949c0853dde8cd2bac7c79bb75c791ffb50cd693e6a634d79bb26cd44` | 50601 |
| `tests/test_research_company_operating_history_route_integration.py` | `684271d7de03ab04a8303c96aca5c575d1f52887890f835b44d7f4629c1dd7f2` | 24797 |

`core/research_company_operating_history.py` stayed at sha256 `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153`.

## Route contract

Exact authenticated operator GET:

`/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29`

Query accepts only `ticker` and `as_of`. The server injects `source_profile=reviewed_live` plus the fixed compact CIK map, `companyfacts.zip`, and saved official submissions directory. Callers cannot override scope, paths, or profile. `test_fixture` is not accepted.

Only `AAPL` / `NVDA` / `CVX` and cutoff `2026-12-29` proceed to filesystem. Malformed `as_of` returns `as_of: null`. Unsupported or malicious tickers return `ticker: null`. Closed payloads keep `quarters` and `receipts` empty and `quarter_count: null`.

Tenant GET returns a static closed envelope before disk or core import: `unavailable` / `tenant_local_reads_forbidden`.

## Actual TestClient payloads

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets.

| Ticker | Status | Quarters | Receipts | Latest end | Latest revenue raw | Latest net income raw | Companyfacts SHA-256 | Submissions SHA-256 |
|---|---|---:|---:|---|---:|---:|---|---|
| AAPL | ok | 12 | 60 | 2026-09-26 | 114477000000 | 30711000000 | `f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad` | `221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6` |
| NVDA | ok | 12 | 71 | 2026-10-25 | 115844000000 | 65287000000 | `7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66` | `eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71` |
| CVX | partial | 12 | 45 | 2026-09-30 | unknown / conflict | 9924000000 | `43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336` | `de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76` |

Totals: **36** quarter rows and **176** receipts. All four flags `pit_certified`, `pit_eligible`, `backtest_eligible`, and `promotion` are false. `recommendation` is null.

Date-only `filed` and exact `accepted_at` stay distinct. Live AAPL receipt `0000320193-24-000081` filed `2024-08-02`, accepted `2024-08-01T22:03:34.000Z`. NVDA `0001045810-23-000175` filed Monday `2023-08-28`, accepted Friday `2023-08-25T23:36:34.000Z`. Neither clock is PIT or backtest eligible.

Three Q4 rounding residuals reproduced, method not switched:

| Period | Driver | Annual-minus-3Q raw | Residual |
|---|---|---:|---:|
| NVDA Q4 ending 2024-01-28 | net income | 12286000000 | 1000000 |
| NVDA Q4 ending 2024-01-28 | operating income | 13615000000 | 1000000 |
| NVDA Q4 ending 2025-01-26 | operating income | 24033000000 | -1000000 |

CVX revenue stays unknown on all 12 quarters because same-period aliases conflict.

## Validation

From `schwab_skill/`:

- `python -m ruff check` and `python -m ruff format --check` on the three owned files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_company_operating_history_route_integration.py` — **11 passed**
- related route suites including cached-screener, watchlist/macro, CIO evidence, and terrain/valuation — **58 passed**

Covered: three 12-quarter cases, CVX revenue unknown, source pins, tenant no-disk, missing scope, hash mismatch, unsupported ticker/cutoff, malformed no-echo, auth guards, and no fake zero `quarter_count`.

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Latest-vintage companyfacts plus current submissions are not certified PIT and are not backtest eligible.
- CVX revenue remains unmeasured while alias values conflict.
- Live dashboard HTTP was not reloaded. UI owner mounts after this contract is stable.
- This pass did not edit the core loader or the renderer.

## Required next action

UI owner may mount the stable operator contract. Keep plugin LIVE at `regime_v2_only`. Do not treat filing date, acceptance time, or these quarters as PIT, eligibility, or a trade recommendation.
