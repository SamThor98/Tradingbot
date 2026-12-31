# WAVE 6 tickerhub — Cursor report

Read-only ticker hub: one page per name that joins the local research streams already in this worktree.

## What shipped

- JSON API `GET /api/ticker-hub/{symbol}` and `GET /api/ticker-hub/search`.
- Dashboard screen `/?screen=ticker&symbol=XYZ`.
- Global ticker search in the main nav, plus a search box on the hub page.
- Deep links from scanner rows, Filing Intel floor screen and events, research brief/company/watchlist tickers, OS journal, and the catalyst scorecard.
- Eleven independently loaded sections, each with an as-of stamp and a “why this matters” line. Missing streams fail closed as “No data yet”.
- Price chart uses local daily bars, with 50/200-day lines and 20-day / 52-week levels.
- Capital-flow and personality reuse wave-5 modules when importable; otherwise they compute from the same bar cache.
- Four-pillar brief reuses wave-5 `build_four_pillars` when present; otherwise it derives a partial score from the other sections.
- No orders, no paid data, no new Schwab trading calls. Bar loads use `allow_fetch=False`.

## Files

Created:
- `schwab_skill/webapp/ticker_hub_service.py`
- `schwab_skill/webapp/routes/ticker_hub.py`
- `schwab_skill/webapp/static/modules/tickerHub.js`
- `schwab_skill/webapp/static/screens/tickerHub.js`
- `schwab_skill/webapp/static/tickerHub.css`
- `schwab_skill/tests/test_ticker_hub.py`
- `schwab_skill/tests/js/tickerHub.test.mjs`
- `schwab_skill/tests/test_ticker_hub_browser.py`

Modified:
- `schwab_skill/webapp/main.py`
- `schwab_skill/webapp/static/index.html`
- `schwab_skill/webapp/static/app.js`
- `schwab_skill/webapp/static/overhaul.css`
- `schwab_skill/webapp/static/modules/router.js`
- `schwab_skill/webapp/static/modules/shortcuts.js`
- `schwab_skill/webapp/static/modules/commandPalette.js`
- `schwab_skill/webapp/static/modules/filingIntel.js`
- `schwab_skill/webapp/static/modules/researchDesk.js`
- `schwab_skill/webapp/static/modules/researchWatchlists.js`
- `schwab_skill/webapp/static/modules/catalystScorecard.js`
- `schwab_skill/webapp/static/panels/scanTable.js`
- `schwab_skill/webapp/static/panels/osTools.js`
- `schwab_skill/tests/test_static_router.py`

## Tests run

From `schwab_skill/`:

- `python -m ruff check .` — pass
- `python -m pytest -q tests/test_ticker_hub.py tests/test_static_router.py tests/test_filing_intel_api.py` — 21 passed
- `node --test tests/js/tickerHub.test.mjs tests/js/filingIntel.test.mjs tests/js/catalystScorecard.test.mjs tests/js/researchDesk.test.mjs tests/js/scanTable.test.mjs` — 78 passed
- `python -m pytest -q tests/test_js_unit.py tests/test_research_tabs_contract.py tests/test_stabilization_frontend_contract.py` — 19 passed
- `python -m pytest -q tests/test_ticker_hub_browser.py -m browser_smoke` — 1 passed (ephemeral loopback port; reserved ports skipped)
- `python scripts/validate_all.py --profile local --strict --skip-backtest` — failed at `healthcheck`: OAuth token files are missing in this worktree. Live `D:\TradingBot` was not used.

## Gate quote

- `schwab_skill/signal_edge_ledger.json`: `plugin_live` is `regime_v2_only`. This slice did not change scanner, ranking, backtest, exits, or quality gates.
- `phase1_progress_signal_gate.json` is not present at `schwab_skill/` in this worktree.

## Open issues

- Wave-5 flowscan, personality, four-pillar, and catalyst-tier modules are not on this branch. The hub imports them when present and otherwise uses local bar math / keyword tiers.
- Insider Form 4 stores (`core.platform_streams.sec_form4`, `core.sec_form4`) are absent here, so the insiders section stays “No data yet”.
- Flowscan and dedicated briefs/catalysts list UIs are not on this snapshot, so those lists could not be deep-linked.
- Reviewed candidate XBRL history is hash-pinned to `2026-12-29`; earlier hub cutoffs skip that adapter.
- Local operator dashboard on `https://127.0.0.1:8182` was not opened, per WAVE 6 port rules.
