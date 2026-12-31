# 80 — Industry total-return evidence diagnostic

Date: 2026-12-29. Status: **READ-ONLY DIAGNOSTIC LOADER AND RENDERER / RED-TEAM CORRECTION / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Owned files only:

- `core/industry_total_return_evidence.py`
- `tests/test_industry_total_return_evidence.py`
- `webapp/static/modules/industryTotalReturnEvidence.js`
- `tests/js/industryTotalReturnEvidence.test.mjs`
- `docs/apex/omega2/80_industry_total_return_evidence.md`
- `validation_artifacts/omega2/industry_total_return_evidence.json`

Existing dirty work was left untouched. Locked artifacts were not modified. Routes, Industry host, scanner, ledger, phase-1 gate, plugin modes, `.env`, and dashboard `https://127.0.0.1:8182/` were not changed. Root still owns route and host mounting.

Ledger quote, unchanged: `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean **1.089** / worst era **0.903** remains the documented same-close measurement (`phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`). This diagnostic is not a trading book and is not a profitability claim.

## Backup before correction

Owned bytes were copied to `%TEMP%\industry_total_return_evidence_redteam_backup_20261230T033022Z` and SHA-256 verified before any correction:

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `core/industry_total_return_evidence.py` | `cb47a042ca98804f8555c6b791226aac11db20b6c3d4f4aaa2aca0a6dacd4d9e` | 26491 |
| `tests/test_industry_total_return_evidence.py` | `5d60220a5e0e3442e1f406600414d7a85e6cd33c8dee0f7d158ce2264c9b7fac` | 12480 |
| `webapp/static/modules/industryTotalReturnEvidence.js` | `919fc5702df4f479d8bdbec8ffddb809970d82d49980d7c59f613164fc1f8398` | 11690 |
| `tests/js/industryTotalReturnEvidence.test.mjs` | `a0e147ce2c3e633ffa35e0beadc28b18caea451d1d95cbc68db9d19235d97f49` | 6625 |
| `docs/apex/omega2/80_industry_total_return_evidence.md` | `2bb2d599fec9c6aef1ae9150672d625bdbace8a0a87c3cb079bd9b77e55b2dbc` | 6079 |
| `validation_artifacts/omega2/industry_total_return_evidence.json` | `13c9c6b82d745a40be6db9767e1bc3e3c5e540266300da7bf7a88c3cab2d45a6` | 7380 |

## Independent actual-artifact review

Pinned studies were re-read. Manifest `changed_books` **34** equals ordered `(longs, shorts)` list inequality. Independent recount of the same months:

| Count | Value |
|---|---:|
| Ordered ranked-book list changes | 34 |
| Target-weight or membership changes | 29 |
| Order-only months | 5 |

Order-only holding dates, with identical membership and weights: `2024-06-30`, `2026-05-31`, `2026-06-30`, `2026-07-31`, `2026-11-30`. The first renderer treated 34 as formation changes. That wording is corrected. Both counts are derived from the pinned study payload and fail closed if they diverge from the locked recount.

## Corrections

- Loader hashes allowlisted children with a regular-file check, `limit+1` bounded read, and exact pinned SHA-256. The fixed root is rejected when `lstat` shows a symlink, junction, or other reparse point.
- Tenant and unknown-audience rejection returns no prior-baseline object, no matched metrics, and no cash-versus-price direction.
- Renderer success now requires exact `schema_id`, `authorized: true`, `audience: operator`, `research_only: true`, and explicit false `promotion`, `profitability_claim`, `qualification`, and `alpha_claim`. Omitted schema or auth, or `profitability_claim: true`, fail closed. `unavailable` is classified separately from `invalid` and `rejected`.
- Operator view shows issuer workbook SHA-256 `cda51ef2c83cf024abc960ef072cdb7e4b452598d762bc793a99bd1a7c50e663`, extract SHA-256, issuer counts **515 / 506 / 9 / 365**, and the failed XLY strict 0.006 USD check with absolute error `0.00620950000000009`.
- The earlier 178-month price-only Industry baseline remains a separate period. This loader does not remeasure it and does not present unverified earlier metrics as locked-artifact results.

## Locked matched result

| Matched diagnostic | Price-only | Cash reinvested |
| --- | ---: | ---: |
| Holding months | 88 | 88 |
| Window | 2019-08-31 to 2026-11-30 | 2019-08-31 to 2026-11-30 |
| Net CAGR | +0.6481% | -1.2345% |
| Max drawdown | 17.8134% | 26.0051% |
| Ending net equity | 1.0485176272781156 | 0.9129290554653544 |

Cash reinvestment reverses the positive price-only result. This is a failed diagnostic.

Pinned artifact SHA-256 values were re-read after the correction and were unchanged, including `manifest.json` `f309cf12ff54f49847928ad06190fb81871f40f22debfcfb25d5f7a17e482d9b`.

## Validation

From `schwab_skill/`, with socket connect blocked in the Python tests and no dotenv import:

```text
python -m ruff check core/industry_total_return_evidence.py tests/test_industry_total_return_evidence.py
python -m ruff format --check core/industry_total_return_evidence.py tests/test_industry_total_return_evidence.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_industry_total_return_evidence.py
node --test tests/js/industryTotalReturnEvidence.test.mjs
```

Ruff check passed. Ruff format check passed. Owned pytest: **12 passed**. Owned Node tests: **10 passed**. Actual locked files were read. Tamper and oversize copies lived only under pytest `tmp_path`. Full `validate_all` was not run.

Machine-readable operator payload: `validation_artifacts/omega2/industry_total_return_evidence.json` sha256 `2180c7133c12add9b5f04765577d5aa84a84464bc918256392b7ce63faabc442`.

## Limitations

- No route, Industry host mount, CSS file, or dashboard restart in this pass.
- The loader is local-operator only. Tenant callers receive `tenant_access_denied` with no research leak.
- Gross cash reinvestment at ex-date close is not official NAV, payable-date cash, tax, or certified executable total return.
- The renderer is unmounted, so live 8182 visual QA was not performed.
- This payload is not qualification, not promotion, and not alpha.

## Next action

Root can mount `industryTotalReturnEvidenceHtml` on the Industry surface and add an operator-only read route that calls `load_industry_total_return_evidence(audience="operator")`. Do not retune the locked spec. Do not replace production caches. Do not treat 34 ordered-list changes as 34 membership changes. Do not treat the 88-month cash-reinvested result as new alpha.
