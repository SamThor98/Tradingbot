---
source: Brain/Architecture/WebApp Dashboard.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-26
tags: [architecture, webapp, dashboard, ux]
---

# WebApp Dashboard

> FastAPI local dashboard for scanning, trade approval, portfolio, and system health.

```mermaid
flowchart LR
    Browser[Browser] --> StaticFiles[index.html / app.js]
    StaticFiles --> API[FastAPI Backend]
    API --> SQLite[(SQLite DB)]
    API --> SchwabAPI[Schwab API]
    API --> ScanPipeline[Signal Scanner]
```

## Run

From `schwab_skill/`: `python scripts/start_local_dashboard.py`, then open **https://127.0.0.1:8182/**. Do not use port 8000 for the operator dashboard.

## Daily Workflow

1. **Health check** — token health, quote probe, blockers
2. **Run scan** — async scan with status polling
3. **Review signals** — scores, advisory confidence, event risk
4. **Queue trades** — pending trades from signals or manual entry
5. **Approve/reject** — pre-trade checklist; live approval requires `typed_ticker` to exactly match the staged ticker
6. **Portfolio, sectors, quick check, full report** — positions with P&L, sector heatmap vs SPY, one-ticker technicals, multi-section research

## Navigation (locked 2026-06-26)

Five top-level tabs in `index.html` / `app.js`:

| Tab | Mode | Focus |
|-----|------|-------|
| Today | `operations` | Scan workflow + pending queue |
| Research | `research` | Portfolio book, measured desk (Brief/Map/Company), and one-ticker check (Brief/Deep) |
| Intel | `intel` | Position conviction, volatility, options |
| System | `diagnostics` | Health, validation, calibration, settings |
| Backtest | `backtest` | Leaderboard, one-click 5y/8y queue, next steps, related evidence |

Research sub-tabs are exclusive (Portfolio → Quick check). Cards stack full-width so hidden tab siblings do not leave a vacant grid column. Backtest lives on its own tab (Ctrl+5). Results surface net profit factor against the mean PF ≥ 1.20 promotion bar; a single window is not LIVE-ready. Settings stay merged into System; old `?screen=settings` links still work.

See [[frontend-route-contract]], [[research-desk]], and [[section-migration-map]] for deep links and section ids.

Display modes: Simple / Standard / Pro (`?display=` or header selector). Simple hides advanced scan columns and Settings risk presets.

## Settings Profiles and Expert Mode

- `POST /api/settings/profile` takes `profile` (preset bundle of config overrides; default `balanced`), `mode` (`standard` or `expert`), and `automation_opt_in`; settings are stored server-side in `app_state`
- `GET /api/settings/profiles?expert=true` also returns `expert_runtime_overrides` for the active profile's keys

## Onboarding

Four steps via `POST /api/onboarding/start` and `POST /api/onboarding/step/{step}`, targeting 20-minute completion (`ONBOARDING_TARGET_MINUTES`):

1. `connect` — both token files exist
2. `verify_token_health` — market token, account token, and an AAPL quote probe
3. `test_scan` — full scan with no `scan_blocked` and no exceptions
4. `test_paper_order` — 1-share AAPL market BUY forced through `EXECUTION_SHADOW_MODE=1`

## Display Modes

- `app.js` + `index.html` — single dashboard UI
- `GET /simple` — legacy path; 302 redirect to `/?display=simple` (focused scan display preset, not a separate page)

## Key Route Groups

| Group | Example | Auth |
|-------|---------|------|
| Health | `GET /api/health/deep` | None |
| Scanning | `GET /api/scan-catalog`, `POST /api/scan`, `GET /api/scan/status` | Catalog is public; scan is optional API key |
| Research | `GET /api/check/{ticker}`, `GET /api/report/{ticker}` | None |
| SEC | `GET /api/sec/analyze/{ticker}`, `GET /api/sec/compare` | None |
| Portfolio | `GET /api/portfolio`, `GET /api/sectors` | None |
| Trades | `POST /api/trades/{id}/approve` | Required API key |
| Settings | `POST /api/settings/profile` | Optional API key |

## Response Pattern

All API routes return `ApiResponse(ok, data, error)` via `_ok()` / `_err()` helpers.

## Middleware

- CORS with `build_allowed_origins()`
- Request metrics and timing (`X-Response-Time` header)
- `Cache-Control: no-store` on `/api/` routes

## Key Files

- `schwab_skill/webapp/main.py` — FastAPI app and route handlers
- `schwab_skill/webapp/static/index.html` — main dashboard HTML
- `schwab_skill/webapp/static/app.js` — frontend JavaScript
- `schwab_skill/webapp/db.py` — SQLAlchemy engine and session
- `schwab_skill/webapp/models.py` — database tables (see [[database-schema]])

## Related Pages

- [[local-ops-box]] — dedicated host that keeps this UI up on 8182
- [[frontend-route-contract]] — frozen deep-link and screen contract
- [[section-migration-map]] — locked section layout
- [[portfolio-book]] — Book sub-tab (calendar, tax, journal)
- [[local-dashboard-endpoints]] — full endpoint reference
- [[scan-catalog]] — Scan studio timeframes, descriptions, universes
- [[tenant-dashboard-endpoints]] — SaaS per-tenant routes (same dashboard, JWT + Celery)
- [[system-overview]] — architecture context
- [[tradingbot-os]] — OS home and backtest library on the Backtest tab
- [[research-desk]] — Brief, Map, Company file, CIO briefing, and decision inbox
- [[cio-brain-evidence]] — disk evidence for those surfaces
- [[cio-brain-gaps]] — live 8182 verification still open

---

*Last compiled: 2026-12-21*
