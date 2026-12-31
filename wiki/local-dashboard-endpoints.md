---
source: Brain/API/Local Dashboard Endpoints.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-29
tags: [api, local, endpoints]
---

# Local Dashboard Endpoints

> All routes from `webapp/main.py` plus included routers — single-user FastAPI app served at **https://127.0.0.1:8182/** (`python scripts/start_local_dashboard.py`). Port 8000 is not the operator dashboard.

Auth: optional `WEB_API_KEY` (`X-API-Key`) on mutating routes. Read-only GETs are typically open on loopback. Persistence is SQLite.

## Pages

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Main dashboard (index.html) |
| GET | `/simple` | Simple scan + diagnostics UI |
| GET | `/login` | Sign-in page |

## Health & config

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Basic health |
| GET | `/api/health/deep` | DB, tokens, quote probe |
| GET | `/api/public-config` | Non-secret client config (`saas_mode=false`, SSE on, plugin/ablation writes on) |
| GET | `/api/config` | API key required + CORS origins |
| GET | `/api/status` | Token presence, last scan, validation. `?view=summary` slims `last_scan` and drops the diagnostics blob. Default remains full. |
| GET | `/api/validation/status` | Continuous validation artifact |
| GET | `/api/runtime-contract` | Runtime mode / scan transport |
| GET | `/api/events` | SSE live updates (local only) |

## Scanning & studio

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/scan-catalog` | Timeframes, strategy copy, universes |
| POST | `/api/scan` | In-process scan (`universe_preset`, `scan_timeframe`, `strategy_ids`) |
| GET | `/api/scan/status` | Current/last scan + signals. `?view=summary` keeps ticker, score, and strategy on signal rows and drops nested blobs. Default remains full. |
| GET | `/api/scan-lifecycle` | Running-job watchdog snapshot. `?view=summary` slims nested scan blobs the same way as `/api/scan/status`. |

## Research & Intel

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/check/{ticker}` | Quick technical check |
| GET | `/api/chart/{ticker}` | OHLC for the chart. `interval=daily` stays capped at 365 days. `interval=weekly` resamples one longer daily fetch and adds a 10-week SMA. |
| GET | `/api/report/{ticker}` | Full multi-section report |
| GET | `/api/decision-card/{ticker}` | Scan-row decision card (`brief`, rank v2) |
| GET | `/api/sec/analyze/{ticker}` | Latest filing analysis |
| GET | `/api/sec/compare` | Filing compare (`ticker_vs_ticker` or `ticker_over_time`) |
| GET | `/sec/analyze/{ticker}`, `/sec/compare` | Aliases of the SEC routes above |
| GET | `/api/research/dossier/{ticker}` | Research dossier |
| GET | `/api/position-intel` | Intel tab tables (held positions, ~5 min cache) |
| GET | `/api/position-intel/lookup` | Single-ticker Intel lookup |
| GET | `/api/event-probability/catalog` | Configured event → company exposure maps |
| GET | `/api/event-probability/{ticker}` | Event risk panel payload (`?as_of=` for point-in-time) |
| POST | `/api/event-probability/ingest` | Fetch configured markets, append history |
| GET | `/api/research/pricing/{ticker}` | SEC companyfacts DCF + reverse DCF (`?refresh=1` force ingest) |
| POST | `/api/research/pricing/{ticker}/ingest` | Fetch the XBRL companyfacts document once |
| POST | `/api/research/pricing/{ticker}/recompute` | Local growth/WACC/terminal overlay (no network) |
| GET | `/api/research/sharadar/{ticker}` | Sharadar Bundle PIT snapshot (`?refresh=1` bypasses cache) |
| GET | `/api/research/sharadar-compare/{ticker_a}/{ticker_b}` | Ticker vs ticker daily + latest ART (research only) |
| GET | `/api/research-desk/brief` | Measured daily brief from heatmap, scan, book, filings. Attaches heatmap `cache` metadata (`stale`, `age_sec`, `stored_at`, `last_success_at`, `refresh_in_progress`, `last_error`, `ttl_sec`, `has_last_success`). |
| GET | `/api/research-desk/map` | Measured sector vs-SPY map plus Stage 2 names. Same heatmap `cache` fields, plus `theme_cache`. |
| GET | `/api/research-desk/company/{ticker}` | Company file from Sharadar, bars, filings, peers |
| GET | `/api/research-desk/sectors` | Sector board; `?etf=` drills into names. Attaches heatmap `cache` metadata. |
| GET | `/api/research-desk/screener` | Ready screens from last scan, filing floor, cached bars, and cached Sharadar |
| GET | `/api/research-desk/earnings` | Earnings rows from filing floor and PEAD cache |
| GET | `/api/research-desk/financing` | Offering, ATM, and dilution events from filing intel |
| GET | `/api/research-desk/following` | Watchlist, holdings, and last-scan names |
| GET | `/api/research-desk/notes` | Local notes columns |
| POST | `/api/research-desk/notes` | Store a published, observation, or inside note |
| GET | `/api/research-desk/library` | Local research files; `?q=` filters |
| POST | `/api/research-desk/library` | Upload PDF, text, Markdown, or CSV |
| GET | `/api/research-desk/guide` | Desk how-to steps |
| GET | `/api/research-desk/edge` | Read-only historical edge-discovery dossier. Missing file returns `status=missing`. |
| GET | `/api/research-desk/prospective-evidence` | Operator-only stored prospective readiness; no score or promotion. Missing counts remain unknown. |
| GET | `/api/research-desk/alpha-disposition-evidence` | Operator-only disposition and evidence per alpha candidate from a hash-pinned review; `?as_of=` withholds later evidence. Missing or altered evidence returns `status=unavailable` with a reason. No tenant route. |
| GET | `/api/research-desk/reconciled-net-income-operating-history` | Operator-only CAT or AVGO quarterly net income checked against the original filings, from hash-pinned files. `ticker` is required; only the reviewed `as_of` is served. Not point-in-time. No tenant route. |
| GET | `/api/research-desk/reconciled-wmt-operating-history` | Same contract for WMT. |
| GET | `/api/research-desk/reconciled-cvx-operating-history` | Same contract for CVX. XBRL only: its filing text is not stored locally. |
| GET | `/api/decision-inbox` | Human decision inbox from pending, holdings, scan, filings, and stored records. `places_order` is false. Attaches heatmap `cache`. |
| POST | `/api/decision-inbox` | Store acknowledge / defer / challenge / watch / pass. Does not place an order. |

Query params for `/api/report/{ticker}`: `section` (`tech`/`dcf`/`comps`/`health`/`edgar`/`mirofish`), `skip_mirofish`, `skip_edgar`. Query params for `/api/sec/compare`: `mode`, `ticker`, `ticker_b`, `form_type`, `highlight_changes_only`.

Event-probability, pricing, and Sharadar routes are deliberately **not** folded into
`/api/check/{ticker}` so Quick Check stays fast; the panels load in parallel. See
[[event-probability-layer]], [[companyfacts-pricing]], and [[sharadar-bundle]].

## Portfolio, book, trades

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/portfolio` | Account positions with P&L |
| GET | `/api/weekly-holdings` | Read-only 10-week SMA monitor for those equity holdings, or `?symbols=` for the manual book |
| GET | `/api/retest-status` | Read-only retest status for holdings and the latest scan where a breakout level is known. The band is `RETEST_BAND_PCT` (3%). |
| GET | `/api/portfolio/risk-dashboard` | Unified risk pack |
| POST | `/api/portfolio/manual/positions` | Price a typed-in book (public, compute-only) |
| POST | `/api/portfolio/risk-dashboard/manual` | Risk pack for a typed-in book |
| GET | `/api/book/calendar` | P/L calendar |
| GET | `/api/book/tax` | ST/LT realized + tax estimate |
| GET | `/api/sectors` | Sector heatmap |
| GET | `/api/theme-stage2` | Read-only Stage 2 for each theme basket and sector ETF |
| GET | `/api/pending-trades` | List trades (filter by `status`, `sort=newest`/`oldest`) |
| POST | `/api/pending-trades` | Create pending trade (body: `ticker`, `qty`, `price`, `signal`, `note`) |
| POST | `/api/pending-trades/clear-pending` | Reject all pending trades (trade API key) |
| POST | `/api/pending-trades/delete-all` | Delete all trades from history |
| POST | `/api/trades/{id}/delete` | Delete single trade |
| POST | `/api/trades/{id}/approve` | Approve + execute (trade API key; body `typed_ticker`, optional `otp_code`; `confirm_live` query param) |
| POST | `/api/trades/{id}/reject` | Reject trade (trade API key) |
| GET | `/api/trades/{id}/preflight` | Pre-trade checklist |

## Settings & onboarding

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/settings/profiles` | Current profile + catalog |
| POST | `/api/settings/profile` | Set profile, mode (`standard`/`expert`), automation opt-in |
| POST | `/api/onboarding/start` | Initialize onboarding state |
| POST | `/api/onboarding/step/{step}` | Run step: `connect`, `verify_token_health`, `test_scan`, `test_paper_order` |
| GET | `/api/onboarding/status` | Onboarding progress |
| GET | `/api/recovery/map` | Map an error string to recovery steps |

## Learning / operator

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/decision-dashboard` | System decision snapshot |
| GET | `/api/performance` | Backtest, shadow/paper, and live metrics reported separately |
| GET | `/api/calibration/summary` | Calibration strip |
| GET | `/api/settled-lessons` | Today card: settled evidence, pocket label, current proposal |
| POST | `/api/settled-lessons/decision` | Record keep / sharpen / revert (does not apply settings or place orders) |
| POST | `/api/evolve/run` | Post-mortem tuner (apply=false) |
| POST | `/api/challenger/run` | Challenger cycle |
| GET | `/api/ablation/status` | Strategy-comparison cycle status |
| POST | `/api/ablation/run` | Start in-process ablation |
| GET | `/api/prob-rank/shadow-evidence` | Prob-rank vs rank-v2 ledger |
| GET | `/api/tab-agents/monitor` | Read-only agent monitor: task, objective, last work, wait and drift |
| GET | `/api/agents/grok/capabilities` | Grok agent mode, model, and published card (no secrets) |
| POST | `/api/agents/grok` | One hybrid handoff. Default mode `off` does not call xAI |
| GET/POST/PATCH | `/api/os/journal` | Took / Passed catalyst journal (SQLite; Pending until local bars exist) |
| GET | `/api/os/risk-check` | Pre-trade slot, overlap, 2% wide-gap, and 30% pain-limit check |
| GET | `/api/os/data-health` | Schwab market auth, bar staleness, last local cache refresh |
| GET | `/api/os/drift` | Live / forward drawdown and cumulative R |

## Related Pages

- [[webapp-dashboard]] — architecture overview
- [[saas-endpoints]] — SaaS top-level API
- [[tenant-dashboard-endpoints]] — per-tenant SaaS router (dashboard parity)
- [[scan-catalog]] — `/api/scan-catalog` payload
- [[event-probability-layer]] — `/api/event-probability/*` contract and config
- [[frontend-route-contract]] — screen / `?section=` contract
- [[theme-baskets]] — `GET /api/theme-stage2`
- [[sharadar-bundle]] — `/api/research/sharadar/{ticker}` and compare
- [[research-desk]] — `/api/research-desk/*` and `/api/decision-inbox`
- [[cio-brain-evidence]] — disk evidence for desk, inbox, and summary routes
- [[cio-brain-gaps]] — live 8182 verification still open
- [[edge-discovery]] — `GET /api/research-desk/edge`
- [[grok-agent-orchestration]] — `/api/agents/grok` handoff contract

---

*Last compiled: 2026-12-29*
