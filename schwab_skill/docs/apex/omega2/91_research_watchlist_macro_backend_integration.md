# 91 — Watchlist market data and macro sources backend integration

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / RESEARCH-ONLY / NOT QUALIFIED / NO PROMOTION / NOT ALPHA**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Compact closes and latest-vintage FRED prints are delayed diagnostics.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_cio_evidence_readiness_integration.py`
- `tests/test_research_watchlist_macro_route_integration.py` (new)
- this report
- `validation_artifacts/omega2/report91_watchlist_macro_backend.json`

Backup before edits, SHA-256 matched:

`%TEMP%\omega2_watchlist_macro_backend_20261230T035118Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `webapp/routes/research_desk.py` | `4cea272f5f32076c866e541b2b0d69b4e880fd775524803562896e12edd44bcb` | 66101 |
| `webapp/routes/tenant_research_desk.py` | `fdace479511e267f5c6f504f097cc8edabdd170343f95582659398523c19ef62` | 43694 |
| `tests/test_research_cio_evidence_readiness_integration.py` | `1492dd590002162a2af169ac2d708654815e93e7e2193b81e0618d817553e0b5` | 20542 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---|
| `webapp/routes/research_desk.py` | `ca3ea0cba9e42e819a5a7766f47d537b71d4a4c3433f07cabe25fe5594e67b04` | 74683 |
| `webapp/routes/tenant_research_desk.py` | `ab87bba0d826b7f75034a66e20a3ecf98dacb1f6d9461287dfe9b9fb44b96516` | 46417 |
| `tests/test_research_cio_evidence_readiness_integration.py` | `a2577b3962c03fc083b265ac2ec0d8767faa24ac5dbf55e61dd06c9e1a437a96` | 22157 |
| `tests/test_research_watchlist_macro_route_integration.py` | `b6893f641116c66344f6c25c8f99823aa243d260c92b8e601a4240290d690095` | 19984 |

Left unread for edit. Final tests waited until these hashes stopped moving:

| File | SHA-256 |
|---|---|
| `core/research_watchlist_market_data.py` | `b34809031bae54a9bcbdd474d8d178e9e327e9d233b09cb3b722ae46e9297a24` |
| `core/research_macro_sources.py` | `d384722e8e1b9de03815aa03c69a8cf99a963dc3692e8dbd0613d401ccf5af76` |
| `core/industry_total_return_evidence.py` | `1fed3d8c0eb1b447634a1878a16d10affdc53c3fbea0b7f3433ec46b94d98fb2` |
| `core/research_data_repair_readiness.py` | `50854a5edd1126259e359b40b3e0b189a80b9863bc23305be7db44c5579d9f2d` |
| `research/edge_prospective_readiness_audit.py` | `aa57b8813e9516a8c0b0c35f5609061ab16d9d51f42649f1a4d101d24585916e` |

Existing six routes remain registered on both routers: `driver-studies`, `industry-study`, `foundations`, `source-coverage`, `market-terrain`, `valuation-prefill`. Report 88 routes remain: `industry-total-return-evidence`, `data-repair-readiness`, `prospective-readiness-audit`.

## HTTP envelope

Every response uses `ApiResponse`:

```json
{"ok": true, "data": { }, "error": null}
```

Frontend reads `data.status`, `data.authorized`, and `data.authorization`. Diagnostic fail-closed states still return `ok: true` with the closed `data` object. Unexpected exceptions return `ok: false` and `error: "<endpoint> failed."`.

Shared `data` flags:

| Field | Operator success | Tenant |
|---|---|---|
| `audience` | `operator` | `tenant` |
| `authorized` | `true` | `false` |
| `authorization` | `operator` | `not_authorized` |
| `research_only` | `true` | `true` |
| `read_only` | `true` | `true` |
| `promotion` | `false` | `false` |
| `alpha_claim` | `false` | `false` |
| `profitability_claim` | `false` | `false` |
| `qualification` | `false` | `false` |

Operator routes inherit router auth `Depends(require_api_key_if_set)`. Tenant routes require `Depends(get_current_user)`. Neither new route accepts a path, directory, file, notes, holdings, body, or evidence-scope query. `fixture_mode` is not passed.

## Operator routes

### `GET /api/research-desk/watchlist-market-data?tickers=AAPL,NVDA&as_of=YYYY-MM-DD`

Requires explicit `tickers` and exact `as_of`. No today default. Tickers are split on commas, stripped, uppercased, de-duplicated, and kept in first-seen order. Unique count above 24 is `ticker_cap_exceeded`. The route injects only the verified compact root from `operator_watchlist_compact_scope()`: `<repo>/data/eodhd/compact`, matching `TRUSTED_COMPACT_ROOT`, plain directory, `eod` present. Notes, holdings, and request bodies are not read.

Success identity: `as_of` equals the requested cutoff, `tickers` equals the normalized ordered list, and `rows[].ticker` matches that list.

Actual direct payload, independently reread from compact parquet at cutoff `2026-12-29`:

| Ticker | Close | Close date | Relpath | SHA-256 |
|---|---:|---|---|---|
| AAPL | 343.40 | 2026-12-29 | `eod/AAPL.parquet` | `314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93` |
| NVDA | 140.11 | 2026-12-29 | `eod/NVDA.parquet` | `8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7` |
| CVX | 215.13 | 2026-12-29 | `eod/CVX.parquet` | `e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7` |

All three rows: `missing=false`, `stale=false`, `price_basis=split_adjusted_close`. `status=ok`. Compact close is price-only, not certified total return.

Success `data` keys: `schema_id`, `as_of`, `audience`, `authorized`, `authorization`, `status`, `reason`, `tickers`, `count`, `measured_count`, `benchmark`, `rows`, `price_only`, `places_order`, `caveats`, `research_only`, `read_only`, `promotion`, `alpha_claim`, `profitability_claim`, `qualification`.

`schema_id=research_watchlist_market_data_v1`. Invalid cutoff `2026-12-29T00:00:00` returns `status=invalid`, `reason=invalid_as_of`, `rows=[]`. `ZZZZ` and `BRK.B` stay `price_file_missing` with `close=null`. Missing compact root returns `status=unavailable`, `reason=compact_dir_unverified`, `authorized=false`.

### `GET /api/research-desk/macro-sources?as_of=YYYY-MM-DD`

Requires exact `as_of`. Injects only `operator_macro_evidence_scope()` → verified `D:/TradingBot_macro_evidence_20261229`. No runtime network. Live operator reads use reviewed FRED receipts; `fixture_mode` is omitted.

Actual direct payload at cutoff `2026-12-29`, independently reread from the isolated CSVs:

| Series | Level | Observation | CSV SHA-256 | Stale vs cutoff |
|---|---:|---|---|---|
| DGS10 | 5.04 | 2026-12-28 | `015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531` | true |
| DGS2 | 4.85 | 2026-12-28 | `821b8e86cb4a40ae6f56c2febf0936bd6d34ff76f518370389c21bf398cba2f7` | true |
| DCOILWTICO | 86.64 | 2026-12-22 | `1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff` | true |
| DTWEXBGS | 125.3748 | 2026-12-24 | `ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1` | true |

`retrieved_at=2026-12-30T03:36:56.907914Z`. `vintage=latest_vintage_non_pit`. `fetches=false`. Caveats state latest-vintage prints are not point-in-time. Observation date is not the retrieval clock. WTI is not USO, DGS10 is not TLT, DTWEXBGS is not UUP.

Success `data` keys: `schema_id`, `as_of`, `audience`, `authorized`, `authorization`, `status`, `reason`, `vintage`, `retrieved_at`, `retrieval_date`, `observation_vs_retrieval`, `license_tag`, `license_url`, `series`, `measured_count`, `series_count`, `stale_series`, `missing_imputed`, `fetches`, `abspath_omitted`, `caveats`, `not_equivalent_to`, `places_order`, `causal_claim`, `research_only`, `read_only`, `promotion`, `alpha_claim`, `profitability_claim`, `qualification`.

`schema_id=research_macro_sources_v1`, `status=ok`. Invalid cutoff returns `status=invalid`, `reason=invalid_as_of`, `series=[]`. Missing evidence dir returns `status=unavailable`, `reason=evidence_dir_unverified`.

## Tenant counterparts

Tenant routes call the assemblers with `audience="tenant"` and no scope. They do not call `operator_watchlist_compact_scope` or `operator_macro_evidence_scope`.

| Route | `status` | `reason` | Rows / series |
|---|---|---|---|
| watchlist-market-data | `unavailable` | `tenant_local_reads_forbidden` | `rows=[]`, `tickers=[]` |
| macro-sources | `unavailable` | `tenant_local_reads_forbidden` | `series=[]` |

Tenant payloads keep the same `status` / `authorized` / `authorization` envelope. AAPL/NVDA/CVX closes and FRED prints are absent.

## Evidence endpoint recheck after reports 85/82

Direct operator payloads after the report 85/82 corrections:

| Endpoint | Actual |
|---|---|
| industry-total-return-evidence | `status=diagnostic_not_qualified_no_promotion`; **34** ordered ranked-book list changes, **29** membership/weight changes, **5** order-only months `2024-06-30`, `2026-05-31`, `2026-06-30`, `2026-07-31`, `2026-11-30` |
| data-repair-readiness | `NOT_QUALIFIED` / `NOT_CERTIFIED`; hash checks **33 passed / 0 failed / 0 missing / 33 hashed / 33 verified**; frozen blank starts **1087**; candidate V2 rows **3705**; candidate V2 blank starts **1086** |
| prospective-readiness-audit | `UNMEASURED`; **56** legacy / **0** verified / **0** events; `n_event_observations=null` |

Route-layer sanitization now drops unverified or raw fields from the compact diagnostic: `secondary_unverified_anchors`, `candidate_v2_duplicates_2015_01_02`, `reuse_inventory_tickers`. Prospective compact audit drops estimate counts, strong-CIK counts, and `missing_cik_how`. Raw `estimate_eps` / CIK lists / secret paths remain absent. Non-canonical tamper scope fail-closes as `scope_not_canonical` before hashing. Canonical-root hash tamper fail-closes with `hash_checks.failed >= 1` and measured values `null`.

## Validation

From `schwab_skill/`, with dotenv and sockets blocked in the focused tests, and no HTTP to 8182/8183:

```text
python -m ruff check webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py tests/test_research_cio_evidence_readiness_integration.py tests/test_research_watchlist_macro_route_integration.py
python -m ruff format --check webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py tests/test_research_cio_evidence_readiness_integration.py tests/test_research_watchlist_macro_route_integration.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_watchlist_macro_route_integration.py tests/test_research_cio_evidence_readiness_integration.py tests/test_research_terrain_valuation_integration.py tests/test_research_evidence_tools_integration.py
```

Owned ruff check passed. Format check passed. Focused pytest: **42 passed**. `python -m ruff check .` still reports unrelated `F841` in `core/research_company_operating_history.py`, which this pass did not edit. `validate_all.py --profile local` was not run because that profile includes Schwab healthcheck.

Machine-readable envelopes: `validation_artifacts/omega2/report91_watchlist_macro_backend.json` sha256 `09a1c56f232b66582c1ff1fe0ea67d78e724178c2d5856bc1ce890ef07ae794b`.

## Limitations

- Live 8182/8183 were not restarted, so deployed HTTP was not verified.
- Compact closes are split-adjusted price, not certified total return.
- Latest-vintage FRED CSVs are not ALFRED point-in-time vintages.
- Watchlist notes stay in the client; this route does not persist them.
- Nothing here is alpha, promotion, or an order.

## Required next action

Reload the Following watchlist host and Market Terrain macro host against these two authenticated GETs. Keep tenant screens on the fail-closed payloads. Keep plugin LIVE at `regime_v2_only`. Do not treat 343.40 / 5.04 as trade instructions.
