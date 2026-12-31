# 101 — Company operating history UI redteam

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **UI REDTEAM FIXES CLOSED / DESCRIPTIVE / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before edits at `%TEMP%\omega2_company_operating_history_ui_redteam_backup_20261230T042830Z`. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, route, `index.html`, or `app.js` edit. Preview was not mounted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Operating history is limited descriptive research. It is not a trade recommendation.

## Backup before edits

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fe00dee09d62a7bcb6401626e3f1b7ad0b579169449777255434159c1b534abb` | 27755 |
| `webapp/static/researchCompanyOperatingHistory.css` | `d18d3be27861e60524b36e7766d7cf2c6c3165ed27bf89a90b1fdd1132fb7767` | 3783 |
| `webapp/static/panels/researchDesk.js` | `0ddb4bdc7bf921edc26b6ece240eb8d47cc81d493f5a80ea251ad915f7639b40` | 94354 |
| `tests/js/researchCompanyOperatingHistory.test.mjs` | `92ca1e1b0da12014dc4095d88eaf307297b73738c2bea971a80231e43b5f52f3` | 7269 |
| `tests/report93/researchCompanyOperatingHistory.redteam.test.mjs` | `fc705f752e0f9f4e0758418c973d28ee911455921dbe24c3907ab6d4d36bb864` | 6238 |
| `tests/js/researchCompanyOperatingHistoryIntegration.test.mjs` | `dfa473ed6cff21d5841bc8c241088e2d8c2aa9ba8df9e9264c7a99074b07e6d3` | 7580 |

## Findings closed

1. **Stale company load race.** `refreshCompanyDesk` awaited generic `loadInto`, then always mounted operating history for the captured symbol. A slow older company response could resume after a newer selection and increment the history generation as latest. Selection now invalidates company desk load, chart, and history generations immediately. Symbol and generation are checked after the generic response, before history mount, before the operating-history GET, and after that GET. A stale generic body is not remounted. The history loader no longer increments generation on resume.
2. **`fieldDisplayable`.** USD fields now require exact `raw_unit=USD`, a numeric JS `raw`, and `usd_millions = raw/1e6` within `1e-6`. Measured fields need accession, tag or margin component tags, filed date, matching period, receipt membership, and non-eligibility. Derived Q4 income/cash fields require same-FY `annual_minus_first_three` components and `method_switched=false`. Duplicate fiscal period or end date fail closed.
3. **Clocks.** Acceptance parsing now requires real UTC `HH:MM:SS`. `availability_date_only` must equal `filed`; `availability_intraday` must equal `accepted_at`. Friday UTC acceptance and Monday filing stay distinct.
4. **Signed chart.** Negative net income plots below the zero baseline. Axis and quarter labels are concise. Numeric table columns are right-aligned.

## Independently measured route envelopes

Recaptured offline with an isolated TestClient after the report 100 route review fix. No live HTTP. No 8182/8183 request.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `aapl_operating_history.json` | `bd0c82ee800b4ba8220475f119f4200e4d9f42385127c84e1996c5f77b2edd67` | 162,154 |
| `nvda_operating_history.json` | `1f23a833d4329c2888bc7060cb60035785230ade76a6a47811eaa606421edb66` | 163,346 |
| `cvx_operating_history.json` | `5ff5644b9bbc797df76e1c167517fdf9784c2e45bc42dba4bf85eeb3150811ed` | 107,142 |

| Ticker | Status | Quarters | Accepted receipts | Latest | Latest revenue raw | Latest net income raw |
|---|---|---:|---:|---|---:|---:|
| AAPL | ok | 12 | 60 / 60 | Q4 FY2026 ending 2026-09-26, derived | 114477000000 | 30711000000 |
| NVDA | ok | 12 | 71 / 71 | Q3 FY2027 ending 2026-10-25 | 115844000000 | 65287000000 |
| CVX | partial | 12 | 45 / 45 | Q3 FY2026 ending 2026-09-30 | unknown / `alias_same_period_conflict` | 9924000000 |

Totals remain **36** quarters and **176** accepted receipts. CVX revenue stays unknown on all 12 quarters. NVDA still discloses nine-month residuals `1000000`, `1000000`, and `-1000000`, method not switched. NVDA receipt `0001045810-23-000175` still shows filed Monday `2023-08-28` and accepted Friday `2023-08-25T23:36:34.000Z`.

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fcbc88c8818d6c0d1f0aeb9e7ed747c6a1575f35c20ed09872810a64effb6b9d` | 36718 |
| `webapp/static/researchCompanyOperatingHistory.css` | `cb46e2d33be565b1c9f43b2767c6177363b7f458ebe105fc440a554e5757e66d` | 4355 |
| `webapp/static/panels/researchDesk.js` | `d2e970fcff96fdec0d6fcb5ded346a2ddbe050b1de2ac270de5740ab5e068f0f` | 95318 |
| `tests/js/researchCompanyOperatingHistory.test.mjs` | `480465442cf02cab898a493c620abc03e15851b7c1a6d4c6725e945d332faa14` | 9307 |
| `tests/report93/researchCompanyOperatingHistory.redteam.test.mjs` | `bbd89c0240a4f189199679bdc8637d1d30ad1e29274620e62dfda49a318fe24b` | 11475 |
| `tests/js/researchCompanyOperatingHistoryIntegration.test.mjs` | `9bfae53cec720af86c096668047af108e22efbcca1b02b3c9d603a95a0b2eab7` | 8442 |

## Validation

From `schwab_skill/`:

- `node --test tests/js/researchCompanyOperatingHistory.test.mjs tests/report93/researchCompanyOperatingHistory.redteam.test.mjs tests/js/researchCompanyOperatingHistoryIntegration.test.mjs tests/js/researchDesk.test.mjs` — **65 passed**
- Covered delayed AAPL → NVDA → MSFT generation drops, impossible UTC clocks, alias mismatch, duplicate quarters, EUR/`usd_millions`/string-raw rejection, negative net income below baseline, actual 36/176 envelopes, CVX unknowns, and NVDA residuals
- Offline fixture on `127.0.0.1:8766`, not 8182/8183. Mobile 390×844: panel width **366**, page `scrollWidth` **390**, numeric cells `text-align: right`. Dark theme text `#f3efe6` on `#1b211e`. Chart showed zero baseline and `Q1'24`…`Q4'26` labels. Screenshots: `validation_artifacts/omega2/report101_company_operating_history_ui_redteam/`

The temporary 8766 fixture server was stopped after verification. `validate_all` was not run.

## Limitations

- Latest-vintage companyfacts plus current submissions are not certified PIT and are not backtest eligible.
- CVX revenue remains unmeasured while alias values conflict.
- Live dashboard HTTP was not reloaded. Preview was not mounted.
- This pass did not edit routes.

## Required next action

Independent re-review of this UI redteam before any preview mount. Keep plugin LIVE at `regime_v2_only`. Do not treat filing date, acceptance time, or these quarters as PIT, eligibility, or a trade recommendation.
