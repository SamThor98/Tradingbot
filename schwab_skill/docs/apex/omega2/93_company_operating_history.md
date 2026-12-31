# 93 — Company operating history from local SEC companyfacts and submissions

Date: 2026-12-29 Central. Status: **PRE-ROUTING HARDENING COMPLETE / LIVE 12-QUARTER WINDOWS RETAINED / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Backup: `C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_company_operating_history_pin_backup_20261230T040925Z`. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted. No `.env` read, Schwab/OAuth/order/execution/scheduler call, paid API, plugin mode, ledger, phase-gate, scanner, scoring, backtest, exits, or quality-gate edit. Compact data cache was not edited. This hardening pass made no network request.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Operating history is limited descriptive integration only. It is not alpha. Plugin LIVE stays blocked.

## Owned files

- `core/research_company_operating_history.py` sha256 `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153`
- `webapp/static/modules/researchCompanyOperatingHistory.js` sha256 `2274fd43f45f3ee090c8979c23c03e75be1f738c14f825124f825d5f8d5c43a4`
- `tests/test_research_company_operating_history.py` sha256 `d25eeec8465be3f36c69bcb33b4f8ec02dba9fb843acd8ce4db6920262d055d1`
- `tests/js/researchCompanyOperatingHistory.test.mjs` sha256 `8631d5ee6896bbd31ba42409d4359db3953b1e3fe7aa47a61b4ed492d021d7a0`
- `tests/report93/test_company_operating_history_redteam.py` sha256 `461d6443b56295c468fa405bb70ca0b4fffa1742697de625c10be585bcbc9fc6`
- `tests/report93/researchCompanyOperatingHistory.redteam.test.mjs` sha256 `c0d3934eff9bc81e688fbf4f6fa0d8963becd1441de5cd5b42d59d9acdb3ed8d`
- this report

Routes, panels, `index.html`, scanner, scoring, backtest, exits, gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. The adapter still never fetches. Root later integrates.

## Source receipt, reviewed and pinned

Independent review verified the three raw submissions files, ZIP member hashes, 36 contiguous quarters, 63 direct fields matching SEC records, and 68 derived monetary flows, with no observed fiscal mismatch. This pass pinned those exact recorded hashes and sizes in the reviewed production loader.

`source_profile=reviewed_live` is the production path. It accepts only AAPL/NVDA/CVX, requires injected `submissions_dir`, and fail-closes on hash or size mismatch. `source_profile=test_fixture` is explicit and separate so synthetic fixtures are not forced through live pins. Missing `source_profile` is `invalid_scope`. A ticker outside the three is `ticker_not_reviewed`.

| Ticker | CIK | Submissions bytes | Submissions SHA-256 | ZIP member bytes | ZIP member SHA-256 |
|---|---|---:|---|---:|---|
| AAPL | 0000320193 | 163474 | `221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6` | 3859564 | `f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad` |
| NVDA | 0001045810 | 159647 | `eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71` | 4146627 | `7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66` |
| CVX | 0000093410 | 158359 | `de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76` | 4868252 | `43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336` |

Official public submissions JSON remains stored from the earlier retrieval, not re-fetched:

| CIK | URL | Retrieved UTC | Bytes | SHA-256 | Recent 10-Q/10-K |
|---|---|---|---:|---|---:|
| 0000320193 | `https://data.sec.gov/submissions/CIK0000320193.json` | 2026-12-30T04:03:58.088629+00:00 | 163474 | `221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6` | 44 |
| 0001045810 | `https://data.sec.gov/submissions/CIK0001045810.json` | 2026-12-30T04:03:59.330576+00:00 | 159647 | `eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71` | 24 |
| 0000093410 | `https://data.sec.gov/submissions/CIK0000093410.json` | 2026-12-30T04:04:00.505264+00:00 | 158359 | `de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76` | 30 |

Raw files and manifest: `validation_artifacts/omega2/report93_company_operating_history/sec_submissions/`. Manifest sha256 `df5f287a923258f3c8beb8f096a5342ce30d0ca430a8e234bcf814ed081b4af5`. Historical shards were listed and not fetched.

## Hardening applied

- `_submissions_rows` now preserves `acceptanceDateTime`. Each 10-Q/10-K submissions row must carry a valid exact source timestamp `YYYY-MM-DDTHH:MM:SS[.frac]Z`. Missing or invalid timestamps fail that accession closed.
- Receipts keep the exact source timestamp for the same accession. Date-only `filingDate` and intraday `acceptanceDateTime` are shown separately. SEC `filingDate` is the Eastern calendar date; `acceptanceDateTime` is UTC and may fall on the prior UTC evening. Example retained live: AAPL `0000320193-23-000006` filed `2023-02-03`, accepted `2023-02-02T23:01:30.000Z`. Neither clock is PIT or backtest eligible.
- Derived fields use the latest constituent acceptance time when every leg has one.
- Original prints still require exact accession, form, report end, and filing-date match. DEI `DocumentPeriodEndDate` now uses `val` only; an invalid or missing value does not fall back to context `end`.
- `_keep` fail-closes conflicting starts for the same fiscal year/period/end.
- Driver lookup requires FY/FP equality. `_quarter_or_derived` no longer accepts FY/Q4 fallback for Q1–Q3 and rejects mismatched fiscal labels.
- Q4 remains annual minus the first three quarters. A comparable nine-month residual is labeled and does not switch the method.
- Revisions (`10-Q/A`, `10-K/A`) and cross-CIK submissions remain fail-closed.
- Payloads set `pit_certified=false`, `pit_eligible=false`, `backtest_eligible=false`, `promotion=false`.

## Commands

From `schwab_skill/`:

- `python -m ruff check` / `ruff format --check` on owned Python — pass
- `python -m pytest -q tests/test_research_company_operating_history.py tests/report93/test_company_operating_history_redteam.py` — 38 passed
- `node --test tests/js/researchCompanyOperatingHistory.test.mjs tests/report93/researchCompanyOperatingHistory.redteam.test.mjs` — 8 passed

Adversarial fixtures added this pass: missing `source_profile`, ticker outside the three, reviewed-live hash mismatch, DEI value-only report end, UTC-shifted acceptance preserved, missing/invalid acceptance, conflicting starts, Q2 FY fallback / fiscal-year mismatch, Q4 residual labeled without method switch. Existing revision, cross-CIK, filing-date mismatch, and DEI/submissions conflict fixtures remain.

## Actual smoke, as-of 2026-12-29

Injected local companyfacts ZIP member plus the stored submissions JSON. `source_profile=reviewed_live`. No ZIP extract. No network. Identity remains latest-known `symbol+name`, not historical PIT.

| Ticker | Status | Quarters | Latest period | Latest revenue | Latest net income | Receipts with acceptance |
|---|---|---:|---|---|---|---:|
| AAPL | ok | 12 | Q4 FY2026 ending 2026-09-26, derived | 114477000000, accn `0000320193-26-000026`, filed 2026-11-03, accepted `2026-11-03T13:05:15.000Z` | 30711000000 | 60 / 60 |
| NVDA | ok | 12 | Q3 FY2027 ending 2026-10-25 | 115844000000, tag `Revenues`, accn `0001045810-26-000101`, filed 2026-12-09, accepted `2026-12-09T21:41:29.000Z` | 65287000000 | 71 / 71 |
| CVX | partial | 12 | Q3 FY2026 ending 2026-09-30 | conflict / unknown | 9924000000 | 45 / 45 |

All three 12-quarter windows remain. No previously measured live quarter was lost. Pre-existing unmeasured fields remain:

- CVX revenue stays unknown on all 12 quarters because same-period aliases conflict. CVX operating income remains unmeasured on those same quarters.
- NVDA Q4 FY2024 ending 2024-01-28 capex remains unmeasured (`q4_derivation_unavailable`). Companyfacts original capex prints for that year are YTD/annual `PaymentsToAcquireProductiveAssets`, not a complete original quarterly first-three. This gap was already present before hardening.

AAPL and NVDA warnings still include `report_period_metadata_missing` for some older 10-Q/10-K accessions outside the certified submissions index. Derived quarters stay labeled. Every live receipt in this smoke has `availability_basis=intraday_acceptance`.

### Q4 derived basis and source rounding residual

Q4 values stay annual minus the first three quarters. Measured live residuals versus annual minus nine-month, method not switched:

| Ticker | Period | Driver | Annual-minus-3Q | Annual-minus-9m | Residual |
|---|---|---|---:|---:|---:|
| NVDA | Q4 FY2024 ending 2024-01-28 | net income | 12286000000 | 12285000000 | 1000000 |
| NVDA | Q4 FY2024 ending 2024-01-28 | operating income | 13615000000 | 13614000000 | 1000000 |
| NVDA | Q4 FY2025 ending 2025-01-26 | operating income | 24033000000 | 24034000000 | -1000000 |

The FY2024 Q4 net-income $1 million difference is the reviewed raw-rounded source residual. The adapter keeps `12286000000` and labels the nine-month alternate.

Machine-readable smoke: `validation_artifacts/omega2/report93_company_operating_history/actual_smoke.json` sha256 `b8e14b0b3ad09cc3c10c83c94d07c9554f3ec98f7242ce704203f1d78ccece5c`.

## Limitations

- Latest-vintage companyfacts plus current submissions are not a certified point-in-time dataset and are not backtest eligible.
- Submissions `reportDate` certifies the filing report period. It does not supply fiscal `fy`/`fp`; those remain companyfacts filing labels and must still match original-print form rules.
- `acceptanceDateTime` is preserved as source evidence of intraday availability. It is not a certified PIT clock.
- Historical submissions shards were not required for the 12-quarter window and were not downloaded.
- CVX revenue remains unmeasured while alias values conflict.
- This report is limited descriptive integration. It is not a return, ranking, or alpha claim.

## Required next action

Keep this adapter unwired and unpromoted. Root may inject `submissions_dir` with the stored official JSON and `source_profile=reviewed_live`. Do not restore earliest-filed comparative reprints as original prints. Do not treat filing date or acceptance time as PIT or backtest eligibility.
