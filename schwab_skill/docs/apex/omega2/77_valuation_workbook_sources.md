# 77 — Valuation workbook measured prefill sources

Date: 2026-12-29. Status: **REPAIRED LOCALLY / RESEARCH-ONLY / TENANT FAIL-CLOSED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a trading book and does not compute a tradable valuation.

## Owned files

- `core/valuation_workbook_sources.py`
- `tests/test_valuation_workbook_sources.py`
- this report

Backup of the pre-repair owned files:

`%TEMP%\omega2_valuation_workbook_sources_aliasfix_20261229T205459Z`

| File | Pre-repair SHA-256 |
|---|---|
| `core/valuation_workbook_sources.py` | `69b9ddd063f1351ead413af8b61b649c46a8e93d9877d4612a80675076a1fe70` |
| `tests/test_valuation_workbook_sources.py` | `b89fbf187d2ea14d9eba2f8867550b5303d2192e8042a3fc124da0b1acfa0ea1` |

Math, UI, routes, scanner, scoring, backtest, exits, gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. Concurrent agents own those surfaces.

## Defect

Independent actual-data review found NVDA `baseRevenue` **USD 26,914m** from the year ended **2022-01-30**, filed **2022-03-18**. `_select_annual_duration` returned the first concept alias that had any annual rows. NVDA still tags older years on `RevenueFromContractWithCustomerExcludingAssessedTax`, while the newest FY is on `Revenues`.

Direct local ZIP verification of `CIK0001045810.json`, one member, no extract:

- `Revenues` newest FY period end **2026-01-25**, filed **2026-02-25**, accession **0001045810-26-000021**, raw **215,938,000,000**
- matching `OperatingIncomeLoss` **130,387,000,000** on the same start/end/accession

## Repair

Alias selection now:

1. Searches every allowed revenue concept.
2. Chooses the latest eligible annual period end, then the latest filing/accession.
3. Uses concept priority only among comparable candidates on that same period and accession.
4. Fails closed with `alias_same_period_accession_conflict` when aliases on the same period/accession report different raw values.
5. Keeps a conflict on an older historical year from shadowing a newest clean fact.

Operating income is paired only to the selected latest revenue period and accession. The adapter no longer falls back to an older coherent pair. Same-period operating margin and diluted weighted-average shares follow that selected period.

Host flags:

- Each candidate carries `auto_apply`, `stale`, `applicable`, and `apply_block_reason`.
- `host_apply.automatic_workbook_write` is always false. Operator review remains required.
- Cutoff-to-period age **greater than 18 calendar months** sets `stale: true`, `applicable: false`, `auto_apply: false`.
- Share/price basis mismatch blocks share auto-apply. Cover-page shares and diluted weighted-average shares stay unapplied.
- `otherClaims` remains unmeasured. Missing claims are not zero.
- `valuation` and `assumptions` stay `null`.

## Contract

```text
assemble_valuation_prefill(ticker, as_of, scope, audience="tenant")
valuation_workbook_source_contract()
parse_iso_as_of(value)
```

`schema_id: valuation_workbook_sources_v1`. Default audience is `tenant` and fail-closes with `tenant_local_reads_forbidden` and no local reads. Operator callers must inject `scope.compact_dir` and `scope.companyfacts_zip`. Extra scope keys, including a CIK query, are rejected. Ticker must be on the fixed 40-liquid allowlist. Identity comes only from `compact/cik_map.csv`. The ZIP is not extracted; one member `CIK##########.json` is read under a 16 MB bound.

Facts: filed `<= as_of`, form `10-K` or `10-K/A`, `fp=FY`, duration 350–380 days, consolidated `us-gaap`, units `USD` or `shares`. Cover shares use `dei:EntityCommonStockSharesOutstanding`. Price is the vetted compact `close` on or before cutoff, labeled split-adjusted, with no corporate-action equivalence certification.

## UI host coordination

UI owns `webapp/static/modules/valuationWorkbook.js` and already treats candidates as preview-only. Host integration should:

- Call `assemble_valuation_prefill` only for operator audience with injected scope.
- Honor `candidates.<field>.auto_apply`, `stale`, `applicable`, and `apply_block_reason`.
- Honor `host_apply.blocked_fields`, `host_apply.share_auto_apply=false`, and `host_apply.other_claims_auto_apply=false`.
- Map workbook `actuals.debt` from `candidates.debt` only. `debtLongTerm` / `debtShortTerm` are diagnostic components.
- Never map `coverShares` or `dilutedSharesWeightedAverage` into math `dilutedShares` automatically.
- Never fill WACC, growth, tax, terminal margin, or other assumptions from this payload.
- Keep share/price mismatch visible. Do not certify split equivalence.

## Validation

From `schwab_skill/`:

```text
python -m ruff check core/valuation_workbook_sources.py tests/test_valuation_workbook_sources.py
python -m pytest -q tests/test_valuation_workbook_sources.py
```

Result: ruff clean. **21 passed**, including synthetic alias-drift, same-period alias conflict, older-year conflict isolation, stale-period apply block, tenant rejection, path traversal, and actual NVDA smoke.

## Actual bounded sample, as_of 2026-12-29

Injected `compact_dir=D:/TradingBot/data/eodhd/compact` and `companyfacts_zip=D:/TradingBot/data/sec/companyfacts.zip`. One ZIP member per ticker. No extract, no bulk scan, no network.

| Ticker | CIK | Status | Time | Revenue | Operating income | Notes |
|---|---|---|---|---|---|---|
| XOM | 0002115436 | partial | 933 ms | unmeasured | unmeasured | `cik_map` successor ExxonMobil Holdings Corporation; member has 10-Q facts only. Predecessor CIK was not substituted. Price 162.84 on 2026-12-29. |
| CVX | 0000093410 | partial | 346 ms | conflict | unmeasured | Same period/accession aliases disagree: `RevenueFromContractWithCustomerExcludingAssessedTax` 184,432m vs `Revenues` 189,031m. Fail closed. `OperatingIncomeLoss` absent. Cash carrying-value tag stops at 2023; restricted-inclusive cash 7,285m is a separate non-equivalent candidate. Long-term debt incomplete. |
| AAPL | 0000320193 | partial | 272 ms | 478,834m | 158,063m | FY ended 2026-09-26, filed 2026-11-03, accn 0000320193-26-000026. Cash 36,305m. Total debt unmeasured because short-term borrowings are untagged. Cover shares 14,532.182m, auto-apply blocked. Price 343.4. |
| MSFT | 0000789019 | partial | 355 ms | 331,839m | 155,237m | FY ended 2026-06-30, filed 2026-07-29, accn 0001193125-26-323660. Cash 20,935m. Total debt unmeasured; short-term untagged. Cover shares 7,425.545491m, auto-apply blocked. Price 461.84. |
| NVDA | 0001045810 | ok | 249 ms | **215,938m** | **130,387m** | Tag `Revenues`, start 2025-01-27, end 2026-01-25, filed 2026-02-25, accn 0001045810-26-000021. Operating margin 0.6038. Diluted WAS 24,514m on the same period, not a current share count. Cover shares 24,300m, auto-apply blocked. Cash 10,605m. Debt 8,468m. Price 140.11. Warning `revenue_concept_fallback_newer_period`. |

All five payloads returned `valuation: null` and `assumptions: null`. Other claims stayed unmeasured.

## Limitations

- Allowlist identity follows current `cik_map.csv`. XOM maps to CIK 0002115436, not the historical 0000034088 file. JPM has a blank CIK in that map.
- CVX revenue aliases are not economically identical; the adapter refuses to pick one.
- Interest-bearing debt stays unknown when short-term tags are missing or long-term components are incomplete. Untagged debt is not zero.
- Compact close is split-adjusted. Cover-page shares are actual. Equivalence is not certified, so shares are never auto-applied.
- No 10-Q annualization, no EPS-implied revenue, no paid API, no tenant disk read.

## Required next action

Host/UI may preview these candidates and apply only individually selected empty safe fields after operator review. Do not auto-fill shares, other claims, or assumptions. Do not restart 8182 for this research-only adapter. Do not promote plugins.
