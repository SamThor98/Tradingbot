# 68 — Research evidence tools integration

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT PROMOTED / LIVE 8182 UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty Screener, Driver, and other work was preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a new return. Source health is not predictive validity.

Report `66` was not present under `docs/apex/omega2/` at integration time. Foundations wiring used the implemented assembler, renderer, contract, and `tests/test_research_foundations.py`. Report `67_research_source_coverage.md` supplied the source-coverage contract.

## Overlap check

Owned files:

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `webapp/static/modules/researchTabs.js`
- `webapp/static/modules/router.js`
- `webapp/static/index.html` (Research-only hunks)
- `webapp/static/panels/researchDesk.js`
- `tests/test_research_evidence_tools_integration.py` (new)
- `tests/js/researchEvidenceToolsIntegration.test.mjs` (new)
- this report

Before overwrite, the six existing owned files were copied byte-for-byte to `%TEMP%\omega2_research_evidence_tools_integration_20261230T022755Z` and SHA-256 matched:

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `webapp/routes/research_desk.py` | `7579d0c455413ef3b61251e40ac5e75ffe4f5f856dbcb3856cf688df95255038` | 43794 |
| `webapp/routes/tenant_research_desk.py` | `7b3355efa2c95bc34900b09a5205152025fef93b4d6c2d8b6ea4a2c30d3f099b` | 36394 |
| `webapp/static/modules/researchTabs.js` | `f74fe085482727d2ede6a6be53a4287d5627e99efd168cb6075dea15c1a2ed3b` | 12555 |
| `webapp/static/modules/router.js` | `9be9f128a36236c42c700ea50d6abe168bed8f9502b2332e4d9db47e2b233784` | 14453 |
| `webapp/static/index.html` | `65dc3848576daf9931aa6b7db13efb07ee023248ba6439b06d5f035ecca6b949` | 219086 |
| `webapp/static/panels/researchDesk.js` | `bb346eed45e2500952d85ee1e9176fe5fa4f1121897a1c9fd7661b2c30db9841` | 30699 |

Backup-relative owned diffs: research_desk.py `+110/-1`, tenant_research_desk.py `+24/-0`, researchTabs.js `+5/-0`, router.js `+5/-0`, index.html `+18/-0`, researchDesk.js `+213/-0`. Existing route defaults and trade controls were not changed. Screener and Driver hunks in the shared panel were kept.

Left unread for edit, hashes unchanged:

| File | SHA-256 |
|---|---|
| `core/research_foundations.py` | `cbae8fa722e41296892c2ecefd7f3ca1ff09a6942b686ae08ce51ef3377ed063` |
| `core/research_source_coverage.py` | `bc16c86a9bb14e456a20774715d56ba29014c8dd59073b0fd2eb23d225335d28` |
| `webapp/static/modules/researchFoundations.js` | `674472044a951840a0ea03d05d969fc401ea199a5cffc517d06bf1b9481110cc` |
| `webapp/static/modules/researchSourceCoverage.js` | `98489f94d406e45ce14a03776e98cec7129413c3ba9218f1fc051f5dfec7c443` |
| `core/driver_study_service.py` | `ac7934bef1808f3ae802b360e1018c3aa213da8f93c268048deebd494a51c269` |
| `webapp/static/modules/driverStudies.js` | `56dd673b27d9e2dbbc2f82b70a68d60785f95a495b2bf436f1aa42b740356a62` |
| `webapp/static/modules/researchScreener.js` | `b568ef4d7870082b5f36f17ced669c0e7c3382f9ff0eddbc78e32f087a0b3b88` |

## Integration IDs

| Surface | Foundations | Data Sources |
|---|---|---|
| Tab key | `foundations` | `sources` |
| Tab label | Foundations | Data Sources |
| Section | `researchFoundationsSection` | `researchSourceCoverageSection` |
| Body host | `researchFoundationsBody` | `researchSourceCoverageBody` |
| Deep-link aliases | `foundations`, `research-foundations` | `sources`, `source-coverage`, `data-sources` |
| CSS | `/static/researchFoundations.css?v=__APP_VERSION__` | `/static/researchSourceCoverage.css?v=__APP_VERSION__` |
| Operator route | `GET /api/research-desk/foundations` | `GET /api/research-desk/source-coverage` |

Tools-rail order is Drivers, Foundations, Data Sources, Guide. Keyboard semantics reuse the existing research tablist.

## Contract

Operator foundations calls `assemble_research_foundations(skill_dir=SKILL_DIR, audience="operator")`. The assembler reads only its static allowlist under the skill directory. The route accepts no path query.

Operator source coverage injects only verified repo paths:

| Scope key | Verified location |
|---|---|
| `compact_dir` | `<repo>/data/eodhd/compact` |
| `us_all_compact_dir` | `<repo>/data/eodhd/us_all/compact` |
| `price_cache_dir` | `<repo>/price_cache` |
| `sec_dir` | `<repo>/data/sec` |
| `filing_intel_dir` | `<skill>/.filing_intel` |
| `earnings_cache_path` | `<skill>/.earnings_cache.json` |
| `sp500_pit_path` | `<skill>/data/sp500_pit_ticker_start_end.csv` |

Missing candidates are omitted. Paths outside the repo, skill-scoped escapes, `.env`, and client-supplied paths are rejected. `as_of` is the current local date. Measurement is lazy, behind a 45-second bounded cache, and runs only when the Data Sources tab requests the route.

Tenant JWT routes call the builders with default tenant audience and never pass `skill_dir`, `data_scope`, or operator artifacts. Both return `unavailable` / `tenant_scope_required` / `authorized: false`.

The panel fetches only when Foundations or Data Sources is active. `bindResearchDesk()` still starts Brief, not these tabs. Search, category, read-depth, section, status, and sort stay local over the last successful payload. Failed loads keep a Retry control. Generation counters drop stale responses.

## Local measurement, as_of 2026-12-29

Read-only. No network, paid fetch, or `.env` read. Payloads JSON-serialized. Absolute paths omitted.

Foundations: status **ok**, 15 annotated sources, read depth 12 `abstract` / 3 `citation_only` / 0 `full_read`. Planned experiments 8. Baseline runs 32, failures 30. Evidence snapshots 56, events 0. `plugin_live` `regime_v2_only`. Promotion false.

Source coverage: status **stale**. Counts: 16 sources, 16 checked, 0 unchecked, 4 stale, 0 missing, 10 partial, 2 ok.

| Source | Status | Measured coverage |
|---|---|---|
| EODHD compact | partial | 2727 `eod` files, 1372 `eod_extra`; refresh universe 3024, updated 3009, export missing 14, failures 0, stale_active 1 |
| EODHD us_all | stale | 16129 files; sampled AAPL 4519 bars, 2009-01-02 to 2026-12-18 |
| Backtest price cache | stale | 132 files; `_meta.json` SPY last 2026-11-17, measured SPY last 2026-12-24 |
| S&P 1500 membership | partial | 3723 rows, 2744 tickers, 1087 blank starts, 15 inverted |
| S&P 500 compact membership | partial | 898 rows, 95 blank starts, 2 inverted |
| Russell 3000 membership | partial | 2534 rows, 2511 blank starts |
| Excluded spells | partial | 101 rows, 85 tickers, 23 blank starts |
| S&P 500 PIT history | ok | 1262 rows, 0 blank starts, 503 blank ends |
| CIK map | partial | 2743 rows, 2636 with CIK, 107 blank |
| Sector map | partial | 2744 rows; gics_today 1472, sec_sic 1168, missing 104 |
| SEC XBRL facts | stale | filed max 2026-12-18 |
| Filing Intelligence cache | partial | submissions/facts/filings/sections 12 each; daily_index 0; pending 19894 |
| Earnings cache | partial | 92071 rows, 91660 with estimate, 90644 with actual, hour 0, basis 0 |
| Driver allowlist | partial | 22 / 28 present; missing USO, GLD, SLV, TLT, HYG, UUP |
| Compact benchmarks | ok | SPY 4020 bars from 2010-12-31; last 2026-12-29; compact ETF series remain price-only |
| Price-cache SPY | stale | 6808 bars, 1999-12-01 to 2026-12-24; `auto_adjust: true` |

`impact_validation.status` is `not_run`. `profit_factor` is `null`. `predictive_validity` is false. These counts match the independent builder on the same injected scope. They are cache inventory, not alpha.

## Verification

From `schwab_skill/`:

- `python -m ruff check webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py tests/test_research_evidence_tools_integration.py` — pass
- `python -m ruff format --check` on those files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_evidence_tools_integration.py tests/test_research_foundations.py tests/test_research_source_coverage.py tests/test_research_tabs_contract.py` — **33 passed**
- `node --test tests/js/researchEvidenceToolsIntegration.test.mjs tests/js/researchFoundations.test.mjs tests/js/researchSourceCoverage.test.mjs tests/js/driverStudyIntegration.test.mjs tests/js/researchDesk.test.mjs` — **72 passed**

HTTPX is unavailable. Route tests called handlers directly. No live app startup and no `.env` read.

Adjacent unowned contracts now fail for documented ownership reasons:

- `tests/js/driverStudiesNavigation.test.mjs` still expects Drivers immediately before Guide. This pass inserted Foundations and Data Sources there, as assigned.
- `tests/test_static_router.py` exact alias map omitted Driver aliases before this pass and still omits the new aliases. `app.js` `SCREEN_SECTIONS` is operator-owned and still omits `researchDriverStudiesSection`, `researchFoundationsSection`, and `researchSourceCoverageSection`.

No orders, Schwab calls, paid APIs, dashboard restart, `validate_all`, commit, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted or visually inspected.
- `app.js` is outside this assignment, so cold `?section=` inference can still land Research hashes on Today until `SCREEN_SECTIONS` lists the new hosts. In-page tab clicks and `researchTabs.js` aliases still work after Research is open.
- Report 66 was absent, so Foundations source-depth claims come from the live assembler, not that missing write-up.
- us_all last bar remains sampled. Filing Intelligence counts are local cache files. Earnings estimates are stored cache fields, not verified vintages.

## Required next action

1. After an authorized dashboard restart, open `https://127.0.0.1:8182/?screen=research&section=foundations` and `?section=data-sources`.
2. The `app.js` owner should add the new Research section ids to `SCREEN_SECTIONS`, matching the existing Edge/Drivers gap.
3. Unowned nav/router contract tests need their frozen lists updated by those owners.
4. Do not treat cache completeness or literature cards as predictive validity or promotion evidence.
