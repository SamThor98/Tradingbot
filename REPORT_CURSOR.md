# WAVE 6 mktdata — REPORT_CURSOR

Slice: fill remaining free market-data streams (FINRA short interest, SEC earnings calendar, FRED macro supplement, SIC relative strength).

## What was built

1. **FINRA short interest** from the public twice-monthly files (`cdn.finra.org/.../shrtYYYYMMDD.csv`). Stores short interest, days to cover (file, else file ADV, else local bar cache), and change vs the prior settlement. APIs: `/api/data/short-interest/{symbol}` and `/api/data/short-interest-movers`.
2. **Earnings calendar** from SEC 8-K Item 2.02 history. Next date is estimated and labeled `est.` until confirmed. Covered CIO names also merge dates already on the research-desk calendar. APIs: `/api/data/earnings/{symbol}` and `/api/data/earnings-upcoming`.
3. **FRED macro supplement** beyond the canonical five and the pinned four receipts: T10Y2Y, BAMLH0A0HYM2, INDPRO, ICSA, DTWEXBGS. Public CSV, no key. The Research Desk macro-sources panel loads `/api/data/macro` and renders the extra rows. Canonical `/api/research-desk/macro-canonical` is unchanged.
4. **SIC relative strength** from the local daily bar cache vs SPY at 1/3/6 months. SIC from Filing Intelligence when present, else a local fallback map. API: `/api/data/sector-strength`. Existing `/api/sectors` ETF heatmap is unchanged.

All streams cache under `TRADINGBOT_PLATFORM_DATA_DIR` (default outside the repo), stamp `as_of` / `source` / `retrieved_at`, and fail closed with `no data yet`.

## Files

- `schwab_skill/core/platform_data.py`
- `schwab_skill/core/platform_short_interest.py`
- `schwab_skill/core/platform_earnings.py`
- `schwab_skill/core/platform_macro_supplement.py`
- `schwab_skill/core/platform_sic.py`
- `schwab_skill/core/platform_sector_strength.py`
- `schwab_skill/webapp/routes/platform_data.py`
- `schwab_skill/webapp/main.py`, `schwab_skill/webapp/main_saas.py`
- `schwab_skill/config.py`
- `schwab_skill/scripts/refresh_platform_mktdata.py`
- `schwab_skill/webapp/static/modules/researchMacroSources.js`
- `schwab_skill/webapp/static/panels/researchDesk.js`
- `schwab_skill/tests/test_platform_mktdata.py`
- `schwab_skill/tests/js/researchMacroSources.test.mjs`
- `schwab_skill/tests/fixtures/platform_mktdata/`
- `docs/platform/data_api.md`, `schwab_skill/docs/platform/data_api.md`

## Tests run

- `python -m ruff check .` — passed
- `python -m pytest -q tests/test_platform_mktdata.py` — 10 passed
- `python -m pytest -q tests/test_research_macro_sources.py` — passed (1 skipped: isolated FRED evidence dir absent)
- `node --test tests/js/researchMacroSources.test.mjs tests/js/researchWatchlistMacroIntegration.test.mjs` — 17 passed
- `python scripts/validate_all.py --profile local --strict --skip-backtest` — failed healthcheck: OAuth token files missing in this worktree (not caused by this slice)

## Open issues

- ISM manufacturing PMI (`NAPM`) is discontinued on FRED (HTTP 404). Industrial production (`INDPRO`) is the free substitute. Canonical G.17 remains on the macro brief.
- Earnings upcoming list is bounded to cached / covered names until a broader submissions refresh is run.
- Sector ranks need local bars and SIC coverage; names without either are omitted rather than guessed.
- Live dashboard on 8182 was not touched. No server was started.
- `phase1_progress_signal_gate.json` is not present in this worktree.
- Plugin LIVE / signal-edge ledger were not changed.
