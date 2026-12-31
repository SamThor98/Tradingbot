ISSUES

# WAVE 6 reviewer — r_mkt_health

Reviews merged `tb/w6-mktdata` + `tb/w6-data-health-ui` on `tb/w6-r-mkt-health`.

- **Branch:** `tb/w6-r-mkt-health` (not pushed, not merged)
- **Base:** `f2f84843cc674cc44b88d47ea61aab3ce0c678ba`
- **Final commit SHA:** `20fcd6a4c8d69c4e682c1f29409204570bd5ac30`
- **Priority:** P1 research data streams and dashboard freshness. Research and display only.

## Verdict

The two slices now share cache paths and fail closed on dashboard reads. Proven bugs were fixed on this branch. Remaining issues are integrator wiring and known source limits, not silent success.

## Fixes committed

1. `4f44519` `fix(mktdata): keep dashboard reads cache-only and resolve cached earnings CIKs`
2. `acb594f` `fix(data-health): read mktdata cache stamps for FINRA, earnings, FRED, and SIC`
3. `5a2cd77` `docs: record WAVE 6 r_mkt_health review findings and fixes`
4. `20fcd6a` `docs: stamp r_mkt_health report with final review SHA`

### Proven issues that were fixed

1. **Dashboard GET fetched the network.** Default `PLATFORM_DATA_ALLOW_FETCH=True`. Empty short-interest read issued 51 FINRA requests. Warm cache still re-walked 51 URLs. Macro issued 5 FRED requests. Earnings upcoming retried SEC ticker downloads. Review checklist requires cache-only dashboard reads. GET handlers now read cache only. Refresh stays on `scripts/refresh_platform_mktdata.py` (`fetch=True`).
2. **Sector-strength GET wrote `rank_{as_of}.json`.** Reads are now compute-only.
3. **Earnings cache without `company_tickers.json` was unreadable.** Submissions stored as `CIK##########.json` could not be opened unless the ticker map was also cached. CIK now resolves from cached submissions / meta / Filing Intel files. Upcoming list includes those cached tickers.
4. **Data Health misread real mktdata cache shapes.**
   - SEC submissions without top-level `as_of` were `fail_closed`. Filing / acceptance dates are now used. Meta `retrieved_at` no longer overrides the last 8-K date.
   - Extended FRED used download time, so a fresh fetch of an old INDPRO print looked live. `as_of` is now the latest observation date.
   - `sic_fallback.json` without `as_of` was `fail_closed` despite ticker coverage. File mtime is the cache stamp; `pit_safe` stays false.
   - FINRA `index.json` `row_count` and pipe-delimited files are counted. Oversized parsed JSON no longer fail-closes a readable CSV. CSV coverage is no longer capped at 8,000 rows.
   - Earnings health now also sees Filing Intel submissions, which the earnings API already reads.

## Checklist

### Security and auth
- Operator `/api/data/*` routes use `Depends(require_api_key_if_set)` and `ApiResponse(ok=True, data=...)`.
- `GET /api/platform/data-health` uses the same dependency and envelope. ASGI 401 is covered.
- `{symbol}` is normalized with `^[A-Z][A-Z0-9.\-]{0,9}$`. `../etc` and `AAPL/../x` are rejected.
- Health inspector does not read `.env` or print secrets. Payload path assertion remains.
- SaaS tenant `/api/data/*` routes use `get_current_user` and return `tenant_local_reads_forbidden`. That matches other SaaS tenant routers.

### PIT and fail-closed
- FINRA, earnings, FRED supplement, and SIC strength stamp `as_of` and `source`. Missing cache returns `no data yet`.
- Dashboard requests no longer make live FINRA / SEC / FRED calls.
- Earnings next dates stay labeled `est.` until an Item 2.02 confirms them. Future filings stay hidden.
- FRED observations after `as_of` stay withheld. Vintage remains latest-vintage, not PIT.

### Hard limits
- Research and display only. No order, execution, Schwab trading, scanner, gate, ledger, or `paper_book_rules_v1.json` edits.
- `$0` public sources. EDGAR User-Agent remains `Sam Thoresen samthoresen1@gmail.com`.
- `signal_edge_ledger.json` SHA-256 stayed `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`. Quoted `plugin_live`: `regime_v2_only`. This review did not recompute profit factors.
- `schwab_skill/phase1_progress_signal_gate.json` is not in this clone. Fixture SHA-256 is `cbf2a476b1b256c10d7a58013c7f1dfb957f0952d2148a3b0b28bce5d70249af`.
- Live `D:\TradingBot`, ports 8000 / 8182 / 8183 / 8765, and `schwab_skill/.env` were not touched.

### Integration hygiene
- mktdata default cache: `~/.tradingbot/platform_data` via `TRADINGBOT_PLATFORM_DATA_DIR`.
- Data Health reads that same env var and default, then `short_interest/`, `earnings/submissions/`, `macro/`, and `sector/sic_fallback.json`.
- After the stamp fixes, a real mktdata-shaped cache reports FINRA live, earnings from 8-K dates, FRED from observation dates, and SIC fallback coverage.

## Files changed by this review

- `schwab_skill/core/platform_data.py`
- `schwab_skill/core/platform_short_interest.py`
- `schwab_skill/core/platform_earnings.py`
- `schwab_skill/core/platform_macro_supplement.py`
- `schwab_skill/core/platform_sector_strength.py`
- `schwab_skill/scripts/refresh_platform_mktdata.py`
- `schwab_skill/webapp/routes/platform_data.py`
- `schwab_skill/webapp/platform_data_health_service.py`
- `schwab_skill/tests/test_platform_mktdata.py`
- `schwab_skill/tests/test_platform_data_health.py`
- `docs/platform/data_api.md`
- `schwab_skill/docs/platform/data_api.md`

`webapp/main.py` and `index.html` were not edited in this review.

## Tests

Run from `schwab_skill/` with `C:\TradingBot-laptop\venv\Scripts\python.exe`.

| Check | Result |
|---|---|
| `python -m pytest -q tests/test_platform_mktdata.py tests/test_platform_data_health.py --maxfail=0` | **24 passed** |
| `python -m ruff check` on the reviewed Python files | **All checks passed** |
| `python -m mypy` on the same 12 files | **Success: no issues found in 12 source files** |
| `node --test tests/js/researchMacroSources.test.mjs` | **7 passed** |

## Remaining issues

- Data Health router and panel are still unwired. Until the integrator adds the hooks below, `/api/platform/data-health` 404s and `#dataStreamsHealth` never mounts.
- ISM manufacturing PMI (`NAPM`) is discontinued on FRED. INDPRO remains the free substitute.
- Earnings upcoming without a ticker map is limited to cached submissions plus covered CIO names.
- Sector ranks need local bars and SIC coverage. Names without either are omitted.
- Live dashboard on 8182 was not started.
- Browser verification was skipped because this review may not start 8182, and the Data Health panel is not in `index.html`.

## Integration hooks

Exact 1-line hooks for the integrator:

1. `schwab_skill/webapp/main.py`: `from .routes.platform_data_health import router as platform_data_health_router`
2. `schwab_skill/webapp/main.py`: `app.include_router(platform_data_health_router)`
3. `schwab_skill/webapp/static/index.html`: `<link rel="stylesheet" href="/static/dataStreamsHealth.css?v=__APP_VERSION__" />`
4. `schwab_skill/webapp/static/index.html`: `<section id="dataStreamsHealth" class="card diagnostics-surface dsh-panel" aria-label="Data streams and freshness"><h2>Data streams and freshness</h2><p class="dsh-lead">Local cache completeness, as-of stamps, coverage, and which research screens depend on each stream. This panel does not fetch vendor data.</p></section>`
5. `schwab_skill/webapp/static/index.html` or `app.js`: `<script type="module" src="/static/panels/dataStreamsHealth.js?v=__APP_VERSION__"></script>`
6. Optional SaaS mirror: `schwab_skill/webapp/main_saas.py`: `app.include_router(platform_data_health_router)`

mktdata operator routes are already included in `webapp/main.py`. SaaS already includes the tenant fail-closed router.

## Sam decisions

None required for the cache-only and stamp fixes. Integrator still needs to mount Data Health. Refresh remains an explicit script step: `python scripts/refresh_platform_mktdata.py --as-of YYYY-MM-DD --tickers AAPL,MSFT`.
