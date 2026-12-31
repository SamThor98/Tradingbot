# WAVE 6 secdata report

Status: implemented on `tb/w6-secdata`. Research only. No orders, no live install, no reserved ports.

## What landed

Free SEC EDGAR streams with cache, acceptance-datetime stamps, and fail-closed `no_data_yet`:

1. Form 4 insiders, including nested `<value>` parsing, roles, and a 30-day cluster-buy detector
2. 13F-HR quarter-over-quarter holder/share changes from the SEC 13F data sets
3. Quarterly XBRL fundamentals, growth, margins, dilution, and a 4-flag inflection score
4. SIC profile from submissions

APIs:

- `GET /api/data/profile/{symbol}`
- `GET /api/data/insiders/{symbol}`
- `GET /api/data/insiders/cluster-buys`
- `GET /api/data/institutions/{symbol}`
- `GET /api/data/fundamentals/{symbol}`

Shapes are documented in `schwab_skill/docs/platform/data_api.md` for ticker-hub consumption. Research Quick check has a `#secDataSection` panel (`?section=secdata`).

Cache: `SECDATA_CACHE_DIR`, default `%USERPROFILE%/.tradingbot/secdata`. Refresh: `python scripts/refresh_secdata.py --resume`.

## Files

- `schwab_skill/core/secdata/`
- `schwab_skill/webapp/routes/secdata.py`
- `schwab_skill/scripts/refresh_secdata.py`
- `schwab_skill/core/filing_intel/form4.py` (nested value tags)
- `schwab_skill/config.py` (`SECDATA_*` getters)
- `schwab_skill/webapp/main.py`, `main_saas.py`
- dashboard panel/router/HTML
- `schwab_skill/docs/platform/data_api.md`
- tests and fixtures under `schwab_skill/tests/`

## Tests

- `python -m ruff check` on touched Python: pass
- `python -m pytest -q tests/test_secdata_streams.py tests/test_filing_intel_sections.py tests/test_static_router.py`: 24 passed
- `node --test tests/js/secData.test.mjs tests/js/router.test.mjs`: 7 passed
- Worktree dashboard HTML on ephemeral port 54379 included `#secDataSection`. Full click-through was not done: no browser tools, and `/api/data/*` returned 401 without the local operator session. Live `https://127.0.0.1:8182` was not used.

## Open issues

- 13F CUSIP mapping is limited: `company_tickers.json` has no CUSIP; name matching can collide across share classes/ADRs.
- First 13F refresh downloads large quarterly ZIPs into the external cache; APIs stay `no_data_yet` until that cache exists.
- Cluster-buy universe list only includes tickers already refreshed into the insider cache.
- `phase1_progress_signal_gate.json` is not present at `schwab_skill/` in this worktree; `signal_edge_ledger.json` still says `plugin_live: regime_v2_only`. This slice did not change ranking or promotion gates.
- Full `validate_all` was not run.
