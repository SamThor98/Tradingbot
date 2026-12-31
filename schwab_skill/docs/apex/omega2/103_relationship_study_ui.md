# 103 — CIO Relationships Drivers-panel mount

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **UI MOUNTED / DESCRIPTIVE / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before edits at `%TEMP%\omega2_relationship_study_ui_backup_20261230T043540Z`. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, route, `index.html`, or `app.js` edit. The frozen report 95 renderer and the staged report 101 company operating-history module were left unchanged. Preview was not mounted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Pairwise correlations are descriptive contemporaneous measurements. They are not a ranking, hedge, residual alpha, or causal claim.

## Backup before edits

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/panels/researchDesk.js` | `d2e970fcff96fdec0d6fcb5ded346a2ddbe050b1de2ac270de5740ab5e068f0f` | 95318 |
| `tests/js/researchDesk.test.mjs` | `955418d96fad7f7d4917e019f00750df9b081021a9d25fcca481ecfe42dc83be` | 34550 |

`webapp/static/researchRelationshipStudyPanel.css` and `tests/js/researchRelationshipStudyIntegration.test.mjs` are new.

Frozen files, unchanged:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchRelationshipStudy.js` | `dbae958c643f13e96f06b1f886fd795cb55624c1348a3d1714a1f2d088f0834f` | 31644 |
| `webapp/static/researchRelationshipStudy.css` | `d86b228b4b23f0fb4ca44d28428ce824c17f1fec13b8fcbc88b0fa5e390020a2` | 7191 |
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fcbc88c8818d6c0d1f0aeb9e7ed747c6a1575f35c20ed09872810a64effb6b9d` | 36718 |
| `webapp/static/researchCompanyOperatingHistory.css` | `cb46e2d33be565b1c9f43b2767c6177363b7f458ebe105fc440a554e5757e66d` | 4355 |
| `webapp/static/app.js` | `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50` | 261711 |
| `webapp/static/index.html` | `e525bfe6f5852b525e236c1353309297ba2a8dd152bebfdd27d2f837bf5c5de3` | 222514 |

## Independently recaptured route envelopes

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets. No live 8182/8183 request.

Exact operator path:

`/api/research-desk/relationship-study?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29`

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `five_name_relationship_study.json` | `c5f889f5efaa2394992fc77ba4c382f08b63400b8e5b4a04a8bd8909acf0232c` | 62957 |
| `six_name_relationship_study.json` | `b5afc5d7b6f11b67f940ff755497ce5a925db3811764abcf0a6ec539459707d2` | 85936 |
| `wrong_ticker_relationship_study.json` | `33f08b7b34b32a59be44dcb35ce0bd8064266100829bfc8a508a22fb0cf4fcb5` | 1292 |
| `wrong_date_relationship_study.json` | `21a735982e3e941b9ddc099eb099dd357c88c80b12522e6538622a3a1a3c18c7` | 1440 |
| `tenant_closed_relationship_study.json` | `518caf394fc3fbd87e817c754e65f34c6d80ca2df8eeccd6f3fe73519be5ae96` | 1213 |

Artifacts live under `validation_artifacts/omega2/report103_relationship_study_ui/`.

| Request | Status | Pairs | NVDA/CAT raw | NVDA/CAT residual | n raw / residual / down |
|---|---|---:|---:|---:|---|
| Five names | ok | 10 | 0.46442216861206254 | 0.0014640004932324421 | 252 / 252 / 127 |
| Five names + SPY | partial | 15 | 0.46442216861206254 | 0.0014640004932324421 | 252 / 252 / 127 |

Six-name AAPL/SPY residual is `null` / `constant_series` / rendered `near_constant_residual`. Residual measured pairs stay 10. Closed envelopes: MSFT `rejected` / `ticker_not_reviewed`; cutoff `2026-12-28` `invalid` / `as_of_must_be_fixed_cutoff`; tenant `unavailable` / `tenant_local_reads_forbidden` with `count: null` and empty pairs.

## UI contract

A global Research tab would have required `index.html` / router changes. CIO Relationships is a distinct visible section appended inside Drivers, after `#researchDriverStudiesBody`, so driver refreshes do not wipe it.

The picker keeps the exact fixed five checked and disabled. Optional SPY is the only toggle. Holdings, scan, and further names are not offered. Default GET is the five-name report 100 path. SPY appends `,SPY`.

The panel classifies before paint: operator audience, `authorized: true`, `authorization: operator`, exact as-of, and requested ticker identity. Wrong date, wrong ticker, tenant, and identity mismatch render unavailable. No fallback matrix. A 404 from an older deployment shows the existing 8183 preview link. Stale responses are dropped by `_relationshipStudyGen`. Metric tabs and pair detail bind through the frozen renderer. Source provenance stays visible. Existing `data-color-theme` light/dark is copied onto the host. Keyboard tab arrows and internal matrix scroll stay on the frozen renderer.

## Measured tests

`node --test tests/js/researchRelationshipStudyIntegration.test.mjs` — **8 passed**, 0 failed.

Covered: frozen renderer hashes; actual five-name 10 pairs and NVDA/CAT `+0.464422` vs `+0.001464`; actual six-name 15 pairs and null SPY residual; n 252 / 127; wrong date/ticker unavailable; tenant no fallback; path builder; stale generation tokens; metric-tab and pair-detail bind; Drivers mount without `app.js` / `index.html`.

Also re-ran, all passed:

- `tests/report95/researchRelationshipStudy.test.mjs`
- `tests/js/researchCompanyOperatingHistoryIntegration.test.mjs`
- `tests/js/researchDesk.test.mjs` — 49 passed

Offline fixture on `127.0.0.1:8767`, not 8182/8183:

- 1440 light: page overflow false; NVDA/CAT residual detail `+0.001464`, n 252, down-market matched 127
- Six-name residual: AAPL/SPY `near_constant_residual`, not zero; sources `eod/AAPL.parquet` and `eod_extra/SPY.parquet`
- ArrowRight moved OLS residual to SPY-down Pearson; cells showed n=127
- Dark theme: host and section `data-rrs-theme=dark`; background `rgb(27, 33, 43)`
- 390 dark: page width 390, overflow false; matrix `scrollWidth` 689 vs `clientWidth` 328; internal `scrollLeft` 180 worked; picker wrapped to two columns

Port 8767 was closed after capture.

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/panels/researchDesk.js` | `996dc75823bbf40c3f04fdb4ff49a3b9720753e972b2cbfcddcaa91b2923ad36` | 106085 |
| `webapp/static/researchRelationshipStudyPanel.css` | `ec6228d6afd955656a9bbe22b40c32a92a1165cc8d303ab7ca43e53f3642112e` | 1457 |
| `tests/js/researchRelationshipStudyIntegration.test.mjs` | `80b56962f7913fd92d56b5ae8f9e67bea1b22d75654a7afb849983b4e35bb421` | 14652 |

Waiting for the next approved risk/benchmark route. No further mount until that route is signed.
