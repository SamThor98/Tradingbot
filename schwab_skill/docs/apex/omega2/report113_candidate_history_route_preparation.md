# 113 — Candidate company operating-history route preparation

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **PREPARED / UNMOUNTED / GUARDED ISOLATED TESTCLIENT / NOT PIT / NOT ALPHA / NO PROMOTION**.

Priority: P0 independent guarded API integration preparation after independent approval of report108 hardened source SHA `00dd5aa2dc52a709d5ddabc0f3f03681628a46c4151c174b8886cb4ff104815f` and report111 source SHA `fd80ed7fe7c685c4c906a6d594d97439812a446ab57b693c7eb35ea86868e565` covering the actual 8 tickers / 96 quarters / 529 receipts.

Branch remains uncommitted. Existing dirty work was preserved. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not called or restarted. Current serving benchmark sibling and context acceptance sibling were not edited or requested. No `.env` read, Schwab/order/scanner/scoring/gate/ledger/plugin change, paid data, or git action. Existing router and frozen core files were not modified. The new route is not registered.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Candidate operating history is descriptive historical research. It is not a backtest and not alpha. Plugin LIVE stays `regime_v2_only`.

## Owned new files

| File | SHA-256 | Bytes |
|---|---|---:|
| `core/research_candidate_company_operating_history.py` | `00dd5aa2dc52a709d5ddabc0f3f03681628a46c4151c174b8886cb4ff104815f` | 38315 |
| `core/research_shard_company_operating_history.py` | `fd80ed7fe7c685c4c906a6d594d97439812a446ab57b693c7eb35ea86868e565` | 40934 |
| `core/research_candidate_history_dispatch.py` | `d1dd2028175aac40ab26614cf7e61b276ae5859fa87f38c649627ec79dc5f6bf` | 10323 |
| `webapp/routes/research_candidate_company_operating_history.py` | `dc23a260076859c27ffb435eb40c58f232d9ee9ab16d6df95761d7632df6d67a` | 12477 |
| `tests/test_research_candidate_company_operating_history_route_preparation.py` | `0da76d71468bdeb2f898ef9b84e6828b9d137c2e24e3472ce2f3eee8d2522f71` | 27072 |

The two adapter copies are byte-identical to the independently approved quarantine sources. Dispatch imports those repo-core copies only after hash, size, containment, and fixed-root checks. Callers cannot supply paths, profiles, or adapter modules.

## Frozen files, unchanged by this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `core/research_company_operating_history.py` | `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153` | 102663 |
| `webapp/routes/research_desk.py` | `a4812c79ced391731bce3f1b0c9c079e9ee206facce0014583ada10b8acb7505` | 119782 |
| `webapp/routes/tenant_research_desk.py` | `7821a39a95a2fe8d4e147c19ef03b9c6616a19064284168ddfe72d84af2c96ba` | 59475 |
| `webapp/main.py` | `0b7cc40aa5d73f3ddbdba19ef1e7c5d22180b1745af2e3af3f8c587c276de462` | 227049 |
| `webapp/main_saas.py` | `3dbd3773aa4587851a7f8716e9ec7acc1bfe60a6aa8809d8e5f8d95314d35ed9` | 81564 |

Current 3-name serving remains `/api/research-desk/company-operating-history` for AAPL/NVDA/CVX only.

## Integration contract (preview / later mount)

Exact authenticated operator GET, not registered in this pass:

`/api/research-desk/candidate-company-operating-history?ticker=MSFT&as_of=2026-12-29`

- Query accepts only the single keys `ticker` and `as_of`. Extra keys, repeated keys, path-like tickers, and nonreviewed names fail before adapter import or quarantine disk.
- Cutoff is exactly `2026-12-29`.
- Fixed dispatch: first-five `MSFT`, `CAT`, `AMZN`, `AVGO`, `AMD` go to the report108 adapter; shard-three `META`, `GOOGL`, `WMT` go to the report111 adapter.
- AAPL/NVDA/CVX, GOOG, and ASML fail closed. There is no old 3-name fallback.
- Operator HTTP authorization uses the existing research-desk `require_api_key_if_set` dependency. Adapter payloads keep `authorization: canonical_quarantine` and the reviewed source profiles.
- Tenant GET uses existing `get_current_user` and returns a static `unavailable` / `tenant_local_reads_forbidden` envelope before adapter import or disk.
- Successful payloads preserve adapter schema `research_company_operating_history_v1`, values, and unknown/conflict gaps. `promotion`, `pit_certified`, `pit_eligible`, `backtest_eligible`, and `production_integration` stay false. `alpha` and `recommendation` stay null.
- Later preview mount must keep this distinct path, keep current 3-name serving unchanged, and must not auto-fetch or substitute tickers.

`INTEGRATION_MOUNTED` is false. `webapp/main.py` and `webapp/main_saas.py` do not include the preparation routers.

## Actual isolated TestClient payloads

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets. Operator dependency used the existing API-key helper; missing credentials failed closed.

| Ticker | Status | Quarters | Receipts | Latest end | Latest revenue raw | Latest net income raw | Source profile | CIK |
|---|---|---:|---:|---|---:|---:|---|---|
| MSFT | ok | 12 | 65 | 2026-09-30 | 92279000000 | 36629000000 | `candidate_reviewed_quarantine` | 0000789019 |
| CAT | partial | 12 | 60 | 2026-09-30 | 20682000000 | unknown | `candidate_reviewed_quarantine` | 0000018230 |
| AMZN | ok | 12 | 75 | 2026-09-30 | 201944000000 | 20685000000 | `candidate_reviewed_quarantine` | 0001018724 |
| AVGO | partial | 12 | 48 | 2026-11-01 | 35442000000 | unknown | `candidate_reviewed_quarantine` | 0001730168 |
| AMD | partial | 12 | 72 | 2026-09-26 | 13377000000 | 2428000000 | `candidate_reviewed_quarantine` | 0000002488 |
| META | ok | 12 | 75 | 2026-09-30 | 64601000000 | 9860000000 | `shard_reviewed_quarantine` | 0001326801 |
| GOOGL | partial | 12 | 74 | 2026-09-30 | 127577000000 | 26468000000 | `shard_reviewed_quarantine` | 0001652044 |
| WMT | partial | 12 | 60 | 2026-10-31 | unknown / `alias_same_period_conflict` | 4945000000 | `shard_reviewed_quarantine` | 0000104169 |

Totals: **96** quarter rows and **529** receipts. CAT/AVGO net income stays unknown on all 12 quarters. AMD operating cash flow stays unknown on 2025-12-27, 2025-09-27, and 2025-06-28. GOOGL 2025-12-31 revenue stays `q4_derivation_unavailable`. WMT revenue and operating margin stay unknown on all 12 quarters.

Invalid `as_of`, wrong cutoff, path ticker, AAPL/NVDA/CVX/GOOG/ASML, extra `source_profile`/`compact_dir`, and repeated `ticker` closed before quarantine I/O and did not echo raw input. Redirected candidate root closed as `reviewed_adapter_root_unverified`. Tampered disposable MSFT history closed as `history_pin_mismatch` with empty quarters. Tenant GET did no quarantine I/O. Dumps contained no private path or secret names.

## Validation

From `schwab_skill/`:

- `python -m ruff check .` — pass
- `python -m ruff check` and `python -m ruff format --check` on the new dispatch, route, and test files — pass
- copied adapters were not reformatted; hashes remain the approved source SHAs
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_candidate_company_operating_history_route_preparation.py` — **10 passed**

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Latest-vintage companyfacts plus current submissions are not certified PIT and are not backtest eligible.
- The route is prepared and tested in isolation. It is not mounted on the local dashboard or SaaS app.
- Preview-stage host work is a later signed pass.
- GOOG weak Class C mapping and ASML unmapped stay rejected.

## Required next action

Keep this route unregistered until a separate review. A later signed mount may register the distinct candidate path only, preserve current 3-name serving, keep first-five and shard-three dispatch, keep partial/unknown metrics unknown, and leave preview siblings unchanged until that review. Do not treat this receipt as alpha or promotion evidence.
