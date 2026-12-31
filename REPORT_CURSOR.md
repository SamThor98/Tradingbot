# WAVE 6 audit — REPORT_CURSOR

Branch: `tb/w6-audit`  
Worktree: `D:\TradingBot_w6_audit`  
Live install `D:\TradingBot` and ports 8000 / 8182 / 8183 / 8765 were not used.

## What was built

Platform inventory for the local operator dashboard:

1. `docs/platform/feature_map.md` — screens, sections/panels, and GET routes with user question, source/freshness, status, redundancy, difficulty, and a11y.
2. `docs/platform/data_streams.md` — prices, fundamentals/XBRL, filings/Filing Intel, Form 4, 13F, short interest, earnings calendar, macro, catalysts, sector/industry, news, CIO evidence, journal, and bench.
3. `schwab_skill/tests/test_platform_smoke.py` — walks every registered GET (including FastAPI `_IncludedRouter` wrappers), fills path/query fixtures, skips SSE / OAuth / live-data 5xx routes with a reason, and asserts no remaining 5xx.

## Probe

- Ephemeral `uvicorn webapp.main:app` on `127.0.0.1:52795`, then required-query follow-up on `64621`.
- Fixture `WEB_API_KEY`, temp SQLite, no Schwab/Finnhub/FRED/Sharadar/Polygon/EDGAR UA secrets.
- 166 OpenAPI GET routes called; 11 routes that 422'd without required query params were re-called with fixtures and returned 200.
- Playwright loaded 25 `?screen=` / `?section=` URLs; all HTTP 200. axe-core ran on each screen.

Ledger quote from `schwab_skill/signal_edge_ledger.json` (`updated` 2026-10-08): `plugin_live` is `regime_v2_only`. `schwab_skill/phase1_progress_signal_gate.json` is not in this checkout. No profit-factor numbers were invented.

## Files

- `docs/platform/feature_map.md`
- `docs/platform/data_streams.md`
- `schwab_skill/tests/test_platform_smoke.py`
- `REPORT_CURSOR.md`

## Tests

| Command | Result |
|---|---|
| `python -m ruff check tests/test_platform_smoke.py` | All checks passed |
| `python -m pytest -q tests/test_platform_smoke.py --maxfail=0 --tb=short` | 12 passed in 946.18s |

`validate_all.py` was not run. This slice added docs and a smoke test; it did not change scanner, dashboard runtime, or UI behavior.

## Commits

- `2386022` docs(platform): map dashboard features and data streams from the wave 6 audit
- `1063faf` test(platform): smoke every registered GET route for unexpected 500s

## Open issues

Broken on the fixture probe:

- `GET /api/book/export` → 500 `auth_error` without broker auth
- `GET /api/research/dossier/{ticker}/export` and `.../fundamental-workbook` → 500 `config_error` without SEC config
- Schwab authorize-url routes → 503 without app keys

Missing / fail-closed streams on this worktree:

- Short interest is only in `core/conviction_paper_facts.py`, not a dashboard GET
- 13F is Sharadar-only; Form 4 is Filing Intel + Sharadar, both unavailable without keys/ingest
- Earnings calendar `submissions_missing`; PEAD earnings desk empty
- `data/cio_evidence/` absent, so many CIO evidence routes fail closed
- EDGAR default constants still use `contact@example.com`; getters fail closed. Required UA `Sam Thoresen samthoresen1@gmail.com` is not the code default
- Four-pillar joins (capital flow personality, catalyst tiers 1–4, inflection) are not one desk surface

Redundant / confusing:

- Map / Sectors / Terrain / `/api/sectors` / parked sectors
- Scan / Screener / cached screener
- Brief / CIO briefing / morning note
- Quick check vs Company / SEC / Sharadar / Pricing / Filing Intel
- `section=library` opens OS library, not the research vault
- `SCREEN_SECTIONS` omits several research hosts and Today `decisionInboxSection`

A11y:

- research-portfolio: `aria-required-children` critical
- research-terrain: `color-contrast` serious (44 nodes)
- diagnostics: `aria-allowed-attr` critical (7 nodes)

Playwright localStorage API-key injection did not fully authenticate browser fetches (Today logged one 401). Screen HTML still loaded.

Smoke skips (live data / SSE / OAuth): `/api/events`, OAuth start/callback/authorize-url, `/api/book/export`, dossier export, fundamental workbook.
