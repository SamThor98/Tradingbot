# 97 — Cached screener UI redteam closure

Date: 2026-12-29 Central. Status: **UI REDTEAM FIXES CLOSED / DESCRIPTIVE / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before edits at `%TEMP%\omega2_cached_screener_redteam_backup_20261229T221152Z`. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, last-scan `/screener` contract, `index.html`, `app.js`, or route edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Cached price fields are not alpha. Table order is a local sort, not a trade rank.

## Backup before edits

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCachedScreener.js` | `4ceaecf008cfbb13e7d519535fd546b5340813867b9529f64973a3bd5484edc6` | 37824 |
| `webapp/static/researchCachedScreener.css` | `77d0a63cded8876b3d2bf25a066369a5319ec3723d5cc9e84177754d3f9c7b80` | 4290 |
| `webapp/static/panels/researchDesk.js` | `f2a6adaad3ef922ecd36c2263c1224b9ae941a1d760179af0a332c8e3ea8917d` | 90347 |
| `tests/js/researchCachedScreenerIntegration.test.mjs` | `5af9b3383a010f4e5866fd26ff01e2c5c8664cf8d285591d0007eb9bf11e02d5` | 14055 |
| `tests/report94/researchCachedScreener.test.mjs` | `d21970aa41aec4f6d3288090da35eef2aa8944ab67332ddbb981cd189625facb` | 4785 |
| `tests/js/fixtures/researchCachedScreenerIntegration.fixture.html` | `7f56c3dbb7d6370d85a0f1d22658f4499421fdc9d5af972afcbf8dee460267f5` | 64709 |
| `tests/js/fixtures/researchCachedScreenerInteractive.fixture.html` | `18a7b0f8fcd33d5a4682b2b854d862b63cf780775bc9958a685c63ec2807d79f` | 2191 |

## Independently measured latest envelope

Captured offline by calling the operator and tenant route functions with sockets blocked after import. No live HTTP. Report 96 cutoff/tenant hardening is on disk; this pass did not edit those routes.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `cached_screener_actual.json` | `264624eb1c17b1fd4e5ec29bb82087769de7181311f1c8e34976cf9d61ece84b` | 1,722,206 |
| `cached_screener_tenant_closed.json` | `c580d2fcc7a4c1a7cb5b205592295775dab052320d6d18440d4415b5eaf173d1` | 574 |
| `cached_screener_invalid_asof.json` | `9691f39317f00974f20a9dec0c22c25562d0f1d39ff52a1c37cfb99f55612ee9` | 521 |
| `cached_screener_malformed_asof.json` | `72596168b30bfd32b9d6beb4f0906c09a8caf65f03b20486154a835e896e9ee8` | 500 |

The successful operator envelope hash is unchanged from report 95. Tenant and malformed envelopes were recaptured after the route-owner correction.

| Measure | Count |
|---|---:|
| Current unique tickers | 1,497 |
| Accepted rows | 1,469 |
| Rejected rows | 28 |
| Duplicate accepted tickers | 0 |
| Accepted/rejected overlap | 0 |
| Partial metric rows | 8 |
| `ret_20 < 0` matches | 894 |

Spot check: AAPL close **343.40**, dated **2026-12-29**. Status `partial`. Audience/authorization `operator`. `promotion` false. Price basis `split_adjusted_close`. Accepted `close_date` values are exactly `2026-12-29`. Accepted row statuses are `ok` or `partial`. Tenant envelope: `unavailable` / `tenant_local_reads_forbidden` / empty rows. Malformed `as_of`: `invalid` / `invalid_as_of` / `as_of: null`.

## Fix closure

| Gap | Closure |
|---|---|
| CSV formula guard | `csvCell` guards `/^[\s\u0000-\u001f]*[=+\-@]/` and quotes leading tab/CR/LF. Numeric negatives stay numbers. |
| Classify strictness | Requires audience `operator`, authorization `operator`, status `ok`/`partial`, `promotion === false`, price basis `split_adjusted_close`, and descriptive flags. Wrong/missing identity fails closed with no rows. |
| Row integrity | Duplicate accepted tickers, accepted/rejected overlap, unknown row status, close_date other than the pinned cutoff, inconsistent counts, and inconsistent provenance fail closed. Duplicate rows are quarantined, not merged. |
| Path pin | `cachedScreenerPath` returns a path only for exact `2026-12-29`. Malformed or unsupported dates return `""`. |
| Keyboard | Results scroll container is `tabindex="0" role="region"` with label `Cached screener results table`. Remount restores the active condition/sort/page control. Detail focus scrolls the heading into view. Escape restores the initiating ticker. Alt+Arrow page shortcuts are removed. |

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCachedScreener.js` | `4a175b06b3f936d7eb85b791a8a504595c9e567dccc5adc509c244b00bcb36ee` | 45589 |
| `webapp/static/researchCachedScreener.css` | `4557575db7308d2335cf70966c78536b00ca89904ff49cf832d61ea85aa2cd9f` | 4388 |
| `webapp/static/panels/researchDesk.js` | `c643815d169b778fad1f07a94befdca32baf394a13932e8faa5196884a51a7dd` | 91038 |
| `tests/report94/researchCachedScreener.test.mjs` | `d21970aa41aec4f6d3288090da35eef2aa8944ab67332ddbb981cd189625facb` | 4785 |
| `tests/js/researchCachedScreenerIntegration.test.mjs` | `2597adf31b17fe997d69d328cf47eed53a153156c6be077aecdcde45aa7cd91b` | 14197 |
| `tests/js/researchCachedScreenerRedteam.test.mjs` | `897cc54f451cf9d021576ff7c5dba18b772b412c7f6cc5a16f157d3dcdf763df` | 12978 |
| `tests/js/fixtures/researchCachedScreenerIntegration.fixture.html` | `5fd1b29e74fa06e2709148970aa8e3c097d1db1910f951a1c39299c0fde0c84b` | 64779 |
| `tests/js/fixtures/researchCachedScreenerInteractive.fixture.html` | `6a13a41f1c5f423fa855f104475260487ea88f234282821dc160300765ef8505` | 2788 |

`tests/report94/researchCachedScreener.test.mjs` was unchanged.

## Validation

From `schwab_skill/`, offline Node plus an offline fixture page on `127.0.0.1:8766`. No 8182/8183 request.

- `node --test tests/report94/researchCachedScreener.test.mjs tests/js/researchCachedScreenerIntegration.test.mjs tests/js/researchCachedScreenerRedteam.test.mjs tests/js/researchScreener.test.mjs`: **29 passed**
- `node --test tests/js/researchDesk.test.mjs`: **49 passed**
- Offline fixture: AAPL detail showed close **343.4** and `ret_20` **−2.9943502824858803**; detail heading was fully in the viewport; Escape restored AAPL; Next page restored focus and showed **51–100 of 1469**; `ret_20` sort restored focus; AND `ret_20 < 0` showed **894** matches; results region accepted focus and is in tab order
- Mobile 390×844: card width **366** inside the viewport; page `scrollWidth` **390**; table scrolled internally (`clientWidth` 340 / `scrollWidth` 3046). Screenshots: `validation_artifacts/omega2/report97_cached_screener_redteam/cached_screener_mobile_390_top.png`, `cached_screener_mobile_390_table.png`

The temporary 8766 fixture server was stopped after verification.

## Limitations

- Compact `close` is split-adjusted price, not certified total return.
- Membership is descriptive current coverage with partial PIT, not a qualification universe.
- Live 8182/8183 were not reloaded. If the running dashboard process started before the backend route existed, the new GET can still 404 until an approved restart. Static module/CSS changes can appear on refresh only if that process serves files from disk.
- This pass did not edit routes.

## Required next action

Root may reload the local dashboard after the approved safe restart and confirm Screener shows both last-scan counts and the cached descriptive snapshot. Keep plugin LIVE at `regime_v2_only`. Do not treat this snapshot as Stage 2, PEAD, a scan score, or a trade list.
