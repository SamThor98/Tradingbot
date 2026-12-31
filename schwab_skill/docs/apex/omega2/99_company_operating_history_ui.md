# 99 — Company operating history Company-panel mount

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **UI MOUNTED / LIMITED DESCRIPTIVE / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before edits at `%TEMP%\omega2_company_operating_history_ui_backup_20261229T221846Z`. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, route, `index.html`, or `app.js` edit. Report 97 screener static files were left unchanged. The optional screener final-page Next / first-page Previous focus edge was not applied.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Operating history is limited descriptive research. It is not a trade recommendation.

## Backup before edits

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `2274fd43f45f3ee090c8979c23c03e75be1f738c14f825124f825d5f8d5c43a4` | 17492 |
| `webapp/static/panels/researchDesk.js` | `c643815d169b778fad1f07a94befdca32baf394a13932e8faa5196884a51a7dd` | 91038 |
| `tests/js/researchCompanyOperatingHistory.test.mjs` | `8631d5ee6896bbd31ba42409d4359db3953b1e3fe7aa47a61b4ed492d021d7a0` | 6148 |
| `tests/report93/researchCompanyOperatingHistory.redteam.test.mjs` | `c0d3934eff9bc81e688fbf4f6fa0d8963becd1441de5cd5b42d59d9acdb3ed8d` | 5789 |

`webapp/static/researchCompanyOperatingHistory.css` and `tests/js/researchCompanyOperatingHistoryIntegration.test.mjs` are new.

## Independently measured route envelopes

Captured offline by calling the operator and tenant route functions after the report 98 contract was on disk. No live HTTP. Recaptured after the backend owner landed the authenticated GET.

Exact operator path:

`/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29`

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `aapl_operating_history.json` | `3afd1e4bcba3516b66b175b68a5d972124d6c23e36c8b7347e1da737d8c1b726` | 162,154 |
| `nvda_operating_history.json` | `e5c450b61e8f82829e1c337a939a6cc0745e3ab98d167da71d334de8f1bec323` | 163,346 |
| `cvx_operating_history.json` | `49dc515a8a56376c319ffa761321f150949ff18b1f17fae051ba91cff0c84b63` | 107,142 |
| `unsupported_operating_history.json` | `1eab944d1b6bb499c93507be80d23cba2229d6b157cc0422a1c1b1da8daa2d47` | 878 |
| `invalid_asof_operating_history.json` | `800894f0f6f9216ebdace8710a27023af98906e1d50652ca07c97cccf7c78851` | 859 |
| `wrong_cutoff_operating_history.json` | `f94520ceb2b4ab8155628933ce8ae14ce44b96f04a5c8a031fb1628bbae34bf9` | 893 |
| `tenant_closed_operating_history.json` | `7a71170a3799b7ddaa90d966fb68457607443230146ca9cf578c10095dc85ef1` | 906 |

Artifacts live under `validation_artifacts/omega2/report98_company_operating_history/`.

| Ticker | CIK | Status | Quarters | Receipts with `accepted_at` | Latest period | Latest revenue raw | Latest net income raw |
|---|---|---|---:|---:|---|---:|---:|
| AAPL | 0000320193 | ok | 12 | 60 / 60 | Q4 FY2026 ending 2026-09-26, derived | 114477000000 | 30711000000 |
| NVDA | 0001045810 | ok | 12 | 71 / 71 | Q3 FY2027 ending 2026-10-25 | 115844000000 | 65287000000 |
| CVX | 0000093410 | partial | 12 | 45 / 45 | Q3 FY2026 ending 2026-09-30 | unknown / `alias_same_period_conflict` | 9924000000 |

Totals: **36** quarters and **176** accepted receipts. All three successful envelopes keep `authorization=operator`, `source_profile=reviewed_live`, `as_of=2026-12-29`, and `pit_certified` / `pit_eligible` / `backtest_eligible` / `promotion` false.

AAPL latest proof: accession `0000320193-26-000026`, filed `2026-11-03`, accepted `2026-11-03T13:05:15.000Z`. Date-only filed and intraday accepted stay distinct. Fifteen AAPL receipts have an acceptance UTC date different from the filed Eastern date.

CVX revenue is unknown on all 12 quarters. CVX operating income is unmeasured (`original_quarterly_fact_unavailable`) on all 12 quarters. Latest CVX net income remains 9924000000; operating cash flow 16014000000.

NVDA Q4 rounding residuals, method not switched:

| Period | Driver | Raw | Residual |
|---|---|---:|---:|
| Q4 ending 2024-01-28 | net income | 12286000000 | 1000000 |
| Q4 ending 2024-01-28 | operating income | 13615000000 | 1000000 |
| Q4 ending 2025-01-26 | operating income | 24033000000 | -1000000 |

NVDA Q4 FY2024 capex remains unmeasured (`q4_derivation_unavailable`).

Closed envelopes: MSFT `ticker_not_reviewed`; malformed as-of `invalid_as_of`; cutoff `2026-12-28` `as_of_must_be_fixed_cutoff`; tenant `tenant_local_reads_forbidden`. Closed payloads keep empty quarters.

## UI contract

The existing Company panel now lazy-loads operating history after the stored company file. Only AAPL / NVDA / CVX issue GET. Other tickers render **not yet verified**, not zero, and do not call the route. The renderer classifies before paint and requires operator authorization, `reviewed_live`, exact ticker and cutoff, pinned CIK, twelve quarters, fiscal/receipt dates, and the four eligibility flags false. Stale responses are dropped by `_operatingHistoryGen`. A 404 from an older deployment shows the existing 8183 preview link. The module does not fetch, and it does not call a live scanner or an external filing source.

Rendered surface: latest quarter plus filing proof, compact 12-quarter revenue/net-income chart, scrollable driver table, receipts with filed versus accepted clocks, and disclosed derived-Q4 rounding residuals.

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fe00dee09d62a7bcb6401626e3f1b7ad0b579169449777255434159c1b534abb` | 27755 |
| `webapp/static/researchCompanyOperatingHistory.css` | `d18d3be27861e60524b36e7766d7cf2c6c3165ed27bf89a90b1fdd1132fb7767` | 3783 |
| `webapp/static/panels/researchDesk.js` | `0ddb4bdc7bf921edc26b6ece240eb8d47cc81d493f5a80ea251ad915f7639b40` | 94354 |
| `tests/js/researchCompanyOperatingHistory.test.mjs` | `92ca1e1b0da12014dc4095d88eaf307297b73738c2bea971a80231e43b5f52f3` | 7269 |
| `tests/report93/researchCompanyOperatingHistory.redteam.test.mjs` | `fc705f752e0f9f4e0758418c973d28ee911455921dbe24c3907ab6d4d36bb864` | 6238 |
| `tests/js/researchCompanyOperatingHistoryIntegration.test.mjs` | `dfa473ed6cff21d5841bc8c241088e2d8c2aa9ba8df9e9264c7a99074b07e6d3` | 7580 |

Report 97 screener hashes stayed `4a175b06b3f936d7eb85b791a8a504595c9e567dccc5adc509c244b00bcb36ee` and `4557575db7308d2335cf70966c78536b00ca89904ff49cf832d61ea85aa2cd9f`.

## Validation

From `schwab_skill/`:

- `node --test tests/js/researchCompanyOperatingHistory.test.mjs tests/report93/researchCompanyOperatingHistory.redteam.test.mjs tests/js/researchCompanyOperatingHistoryIntegration.test.mjs` — **13 passed**
- `node --test tests/js/researchDesk.test.mjs` — **49 passed**
- Offline fixture on `127.0.0.1:8766`, not 8182/8183. AAPL latest proof showed Q4 2026 derived, revenue **114477m**, operating income **35631m**, net income **30711m**, operating cash flow **28101m**, filed `2026-11-03`, accepted `2026-11-03T13:05:15.000Z`. CVX latest revenue and operating income stayed **Unknown**; net income **9924m**. NVDA table disclosed the three nine-month residuals and left Q4 2024 capex Unknown. MSFT fixture said not yet verified and not a measured zero.
- Mobile 390×844: panel width **366** inside the viewport; page `scrollWidth` **390**; table scrolled internally (`clientWidth` 340 / `scrollWidth` 2415). Dark theme used `--ol-surface` `#1b211e` and text `#f3efe6`. Proof text wrapped without clipping. Tab reached the table wrap (`tabindex=0`). The embedded browser did not grant `document.hasFocus()`, so the gold `:focus` ring could not be painted in a screenshot; the loaded CSS rule is present. Screenshots: `validation_artifacts/omega2/report99_company_operating_history_ui/`.

The temporary 8766 fixture server was stopped after verification.

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Latest-vintage companyfacts plus current submissions are not certified PIT and are not backtest eligible.
- CVX revenue remains unmeasured while alias values conflict. CVX operating income remains unmeasured.
- Live dashboard HTTP was not reloaded. If the running dashboard process started before the backend route existed, the new GET can still 404 until an approved restart. Static module/CSS changes can appear on refresh only if that process serves files from disk.
- This pass did not edit routes, the core loader, or the report 97 screener.

## Required next action

Root may reload the local dashboard after the approved safe restart and confirm Company shows operating history for AAPL, NVDA, and CVX only. Keep plugin LIVE at `regime_v2_only`. Do not treat filing date, acceptance time, or these quarters as PIT, eligibility, or a trade recommendation.
