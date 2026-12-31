# 67 — Research source coverage

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were new, so no overwrite backup was required.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a new return. Source health is not predictive validity.

## Overlap check

Owned files only:

- `core/research_source_coverage.py` (new)
- `webapp/static/modules/researchSourceCoverage.js` (new)
- `webapp/static/researchSourceCoverage.css` (new)
- `tests/test_research_source_coverage.py` (new)
- `tests/js/researchSourceCoverage.test.mjs` (new)
- this report

Shared nav, router, `index.html`, `readability.css`, routes, tenant dashboard, scanner, scoring, backtest, exits, quality gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. Concurrent agents own those surfaces. The dashboard was not restarted.

## Reference observed

Authorized CIO Brain workspace, 2026-12-29. Information architecture only: a source registry with role, sector coverage, last check, last success, original source links, checked/unchecked state, coverage counts versus impact validation, and explicit manual or uncovered sources. Branding, proprietary datasets, and the reference site’s live check controls were not copied. The local panel is an original APEX Data Sources inventory of cached research inputs.

## What the panel is for

Research needs to know which inputs are actually present, how fresh they are, and which PIT, filing, earnings, driver, and benchmark sources are missing. The panel does not trigger live requests, does not launch a scheduler, and does not treat a green cache as evidence of edge.

## Contract

Pure JSON, `schema_id: research_source_coverage_v1`.

```text
build_research_source_coverage(*, snapshot=None, data_scope=None, audience="tenant", as_of=None)
research_source_coverage_contract()
```

Rules:

- Default `audience` is `tenant` and fail-closes with `tenant_scope_required`. Tenant callers never read disk.
- Tenant snapshots must be tenant-scoped. Operator snapshots are rejected for tenants.
- Operator measurement requires an injected `data_scope`. There is no default operator path.
- Allowlisted scope keys: `compact_dir`, `us_all_compact_dir`, `price_cache_dir`, `sec_dir`, `filing_intel_dir`, `earnings_cache_path`, `sp500_pit_path`.
- `.env`, credential, token, and path-escape reads are rejected.
- Payloads omit absolute paths (`abspath_omitted: true`).
- Missing numbers stay unknown. A measured zero stays zero.
- `impact_validation.status` is `not_run`. `profit_factor` is `null`. `promotion` is `false`.
- No network, live API, Schwab, portfolio read, or dashboard live check.

Sections:

| Section | Measured inputs |
|---|---|
| `price_cache` | Compact EOD/refresh/export, us_all file count and sampled last bar, backtest `price_cache` files plus `_meta.json` versus measured SPY last bar |
| `pit_membership` | S&P 1500/500, Russell 3000, excluded spells, optional S&P 500 PIT history; blank starts stay unverified |
| `sec_filing` | CIK map, sector map, SEC fact parquet, Filing Intelligence cache counts |
| `earnings_expectations` | `.earnings_cache.json` ticker/row/estimate/actual counts; hour and EPS basis stay missing when absent |
| `driver_sources` | Driver allowlist presence; USO/GLD/SLV/TLT/HYG/UUP remain gaps when absent |
| `benchmark_basis` | SPY/QQQ/IWM compact spans and close basis; price-cache SPY total-return meta |

## Renderer contract

`researchSourceCoverageHtml(payload, uiState)` is pure. `bindResearchSourceCoverage(root, handlers)` attaches native control listeners and calls host handlers only.

`uiState`: `section`, `statusFilter`, `query`, `sortKey`, `sortDir`, `docsOpen`.

Handlers (optional; missing handlers are ignored, never faked):

- `onFilterChange({section, statusFilter, query})`
- `onSortChange(sortKey)`
- `onDocsToggle(open)`

The renderer uses native `select`, `search`, `button`, `details`, and `time` controls. Labels and URLs are escaped. Only `https` original-source links are kept.

## Integration for later isolated route and nav

Root owners can wire this later without changing these files:

1. Add a Research host node, for example `#researchSourceCoverageBody`.
2. Load `/static/researchSourceCoverage.css` after `readability.css`.
3. Add an isolated read-only route such as `GET /api/research-desk/source-coverage` that calls `build_research_source_coverage`.
4. Operator route may inject allowlisted local paths. Tenant route must fail closed and must not pass operator compact, cache, filing, earnings, or PIT paths.
5. Render with `researchSourceCoverageHtml` and re-render on filter/sort callbacks.
6. Nav aliases reserved for later: `source-coverage`, `data-sources`.
7. Do not add a live “check now” control that calls Schwab, EDGAR, or paid APIs.

## Real cached availability, read-only smoke

Injected operator paths on 2026-12-29. Original files were not modified. Tenant default remained `unavailable` / `tenant_scope_required` / `authorized: false`.

Payload status **stale**. Counts: 16 sources, 16 checked, 0 unchecked, 4 stale, 0 missing, 10 partial, 2 ok.

| Source | Status | Measured coverage |
|---|---|---|
| EODHD compact | partial | 2727 `eod` files, 1372 `eod_extra`; refresh universe 3024, updated 3009, export missing 14, failures 0, stale_active 1; last bar 2026-12-29 |
| EODHD us_all | stale | 16129 files; sampled AAPL 4519 bars, 2009-01-02 to 2026-12-18 |
| Backtest price cache | stale | 132 files; `_meta.json` SPY last 2026-11-17, measured SPY last 2026-12-24; meta fetched 2026-11-18 |
| S&P 1500 membership | partial | 3723 rows, 2744 tickers, 1087 blank starts, 15 inverted |
| S&P 500 compact membership | partial | 898 rows, 95 blank starts, 2 inverted |
| Russell 3000 membership | partial | 2534 rows, 2511 blank starts |
| Excluded spells | partial | 101 rows, 85 tickers, 23 blank starts |
| S&P 500 PIT history | ok | 1262 rows, 0 blank starts, 503 blank ends |
| CIK map | partial | 2743 rows, 2636 with CIK, 107 blank |
| Sector map | partial | 2744 rows; gics_today 1472, sec_sic 1168, missing 104 |
| SEC XBRL facts | stale | EPS 948020 rows / 2423 CIK; us_all EPS 1180607 / 4135; balance 1540419 / 2447; filed max 2026-12-18 |
| Filing Intelligence cache | partial | submissions/facts/filings/sections 12 each; daily_index 0; pending 19894 |
| Earnings cache | partial | 1540 tickers, 92071 rows, 91660 with estimate, 90644 with actual, hour 0, basis 0; stored_at max 2026-12-29T14:44:56Z |
| Driver allowlist | partial | 22 / 28 present; missing USO, GLD, SLV, TLT, HYG, UUP |
| Compact benchmarks | ok | SPY 4020 bars from 2010-12-31; QQQ 4022; IWM 899 from 2023-05-31; last 2026-12-29; compact ETF `adjusted_close` matched `close` |
| Price-cache SPY | stale | 6808 bars, 1999-12-01 to 2026-12-24; `auto_adjust: true` |

Uncovered or manual gaps recorded: historical GICS, permanent security id, full-universe filing text, estimate vintage, earnings hour/basis, WTI spot, Kenneth French industry files, the six missing driver proxies, and a certified total-return benchmark.

## Verification

From `schwab_skill/`:

- `python -m ruff check core/research_source_coverage.py tests/test_research_source_coverage.py` — pass
- `python -m ruff format --check` on those two files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_source_coverage.py` — **11 passed**
- `node --test tests/js/researchSourceCoverage.test.mjs` — **6 passed**

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, `validate_all`, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` visual check is blocked until root wires the host, stylesheet, route, and nav.
- us_all last bar is sampled, not a full 16,129-file scan.
- Filing Intelligence counts are local cache files, not a live EDGAR pull.
- Earnings `estimate_eps` is a stored cache field, not a verified pre-release vintage. Provider labels and row `source` values can disagree.
- Compact ETF `adjusted_close` currently matches `close`, so those benchmark series are price-only.
- IWM compact history starts 2023-05-31.
- Membership blank starts remain unverified. First-bar dates are not used to fill them.
- Offline Node tests do not prove 390–1920 pixel layout on the live dashboard.

## Required next action

1. Route and nav owners can host `#researchSourceCoverageBody` and call the builder with injected snapshots or operator allowlisted paths.
2. Tenant routes must keep fail-closed behavior and must not pass operator artifacts.
3. Do not treat cache completeness as predictive validity or promotion evidence.
