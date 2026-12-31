# 95 — Cached descriptive screener panel integration

Date: 2026-12-29 Central. Status: **UI INTEGRATION / DESCRIPTIVE / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before edits at `%TEMP%\omega2_cached_screener_ui_backup_20261229T220418Z`. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, last-scan `/screener` contract, `index.html`, or `app.js` edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Cached price fields are not alpha. Table order is a local sort, not a trade rank.

## Backup before edits

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCachedScreener.js` | `b6f9a665e3c808bb906de4f23b76cc6959d33654688c11d93005c3a07fe0e227` | 18140 |
| `webapp/static/panels/researchDesk.js` | `bc3be9fe6733176ec6b4690609237813cfd0ee7a0739894ef1887b4d5563fb9d` | 84567 |
| `tests/report94/researchCachedScreener.test.mjs` | `ecf87a2c3378339fd4cadc7f5e60f8e3afe2921346dfddae0690c2df6b36ea4d` | 4763 |

## What mounted

The existing last-scan Screener still loads `/api/research-desk/screener` through `screenerHtml` / `bindScreenerBuilder`. After that render, the panel appends `#researchCachedScreenerHost` and lazily GETs the exact local path:

`GET /api/research-desk/cached-screener?as_of=2026-12-29`

The cutoff is the pinned snapshot date. The panel does not fetch any other host, does not fall back to last-scan rows, and does not invent names.

A 404 shows: `This dashboard backend is an older deployment and does not expose GET /api/research-desk/cached-screener.` plus the existing upgrade notice and explicit `http://127.0.0.1:8183/` preview link. No auto-navigation, no 8183 fetch, no auth bypass.

Loading, request error, unavailable/tenant/invalid, and measured zero stay distinct. Missing metrics stay unknown and cannot match. AND requires every selected field measured. OR matches any measured true; if nothing is true and any selected field is missing, the row stays unknown.

## Actual stored payload

Captured offline by calling the operator route function with sockets blocked after import. No live HTTP.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `cached_screener_actual.json` | `264624eb1c17b1fd4e5ec29bb82087769de7181311f1c8e34976cf9d61ece84b` | 1,722,206 |
| `cached_screener_tenant_closed.json` | `7f54965b8021979317d736b35c5e1b53f59d2e2c72d332931defb85329d0889d` | 361 |
| `cached_screener_invalid_asof.json` | `9691f39317f00974f20a9dec0c22c25562d0f1d39ff52a1c37cfb99f55612ee9` | 521 |

Measured from the actual envelope:

| Measure | Count |
|---|---:|
| Current unique tickers | 1,497 |
| Accepted rows | 1,469 |
| Rejected rows | 28 |
| Partial metric rows | 8 |
| Unknown starts | 173 |
| `ret_20 < 0` matches | 894 |

Spot check: AAPL close **343.40**, NVDA **140.11**, CVX **215.13**, all dated **2026-12-29**. Price basis `split_adjusted_close`. Status `partial`. `present_certified_membership` false. Full snapshot fields, including provenance `eod/AAPL.parquet` and exclusion reasons such as VRRM `flagged_price_jump`, are preserved in research detail.

## CSV

Numeric negatives export as true numbers (`-2.9943502824858803`). Only untrusted strings that start with `=`, `+`, `-`, or `@` are apostrophe-guarded. CR/LF/comma/quote cells are quoted.

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCachedScreener.js` | `4ceaecf008cfbb13e7d519535fd546b5340813867b9529f64973a3bd5484edc6` | 37824 |
| `webapp/static/researchCachedScreener.css` | `77d0a63cded8876b3d2bf25a066369a5319ec3723d5cc9e84177754d3f9c7b80` | 4290 |
| `webapp/static/panels/researchDesk.js` | `f2a6adaad3ef922ecd36c2263c1224b9ae941a1d760179af0a332c8e3ea8917d` | 90347 |
| `tests/report94/researchCachedScreener.test.mjs` | `d21970aa41aec4f6d3288090da35eef2aa8944ab67332ddbb981cd189625facb` | 4785 |
| `tests/js/researchCachedScreenerIntegration.test.mjs` | `5af9b3383a010f4e5866fd26ff01e2c5c8664cf8d285591d0007eb9bf11e02d5` | 14055 |
| `tests/js/fixtures/researchCachedScreenerIntegration.fixture.html` | `7f56c3dbb7d6370d85a0f1d22658f4499421fdc9d5af972afcbf8dee460267f5` | 64709 |
| `tests/js/fixtures/researchCachedScreenerInteractive.fixture.html` | `18a7b0f8fcd33d5a4682b2b854d862b63cf780775bc9958a685c63ec2807d79f` | 2191 |

## Validation

From `schwab_skill/`, offline Node plus an offline fixture page on `127.0.0.1:8765`. No 8182/8183 request.

- `node --test tests/report94/researchCachedScreener.test.mjs tests/js/researchCachedScreenerIntegration.test.mjs tests/js/researchScreener.test.mjs`: **22 passed**
- Related panel suites (`researchWatchlistMacroIntegration`, `researchEvidenceAuditCards`, `researchDesk`, driver/terrain integration): **passed** in the earlier combined runs of this pass
- Offline fixture: AAPL detail showed close **343.4** and `ret_20` **−2.9943502824858803**; Next page showed **51–100 of 1469**; Descending sort started at ZWS; AND `ret_20 < 0` showed **894** matches; VRRM detail showed `flagged_price_jump`; Escape closed detail; 390px viewport kept card width inside the viewport and scrolled the table internally

## Limitations

- Compact `close` is split-adjusted price, not certified total return.
- Membership is descriptive current coverage with partial PIT, not a qualification universe.
- Live 8182/8183 were not reloaded. If the running dashboard process started before the backend route existed, the new GET can still 404 until an approved restart. Static module/CSS changes can appear on refresh only if that process serves files from disk.
- This pass did not edit routes. The operator route was already present on disk.

## Required next action

Root may reload the local dashboard after the approved safe restart and confirm Screener shows both last-scan counts and the cached descriptive snapshot. Keep plugin LIVE at `regime_v2_only`. Do not treat this snapshot as Stage 2, PEAD, a scan score, or a trade list.
