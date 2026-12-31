---
source: Brain/API/Tenant Dashboard Endpoints.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-29
tags: [api, tenant, endpoints]
---

# Tenant Dashboard Endpoints

> Per-tenant API router from `webapp/tenant_dashboard.py` (plus `routes/tenant_book.py`, `routes/tenant_position_intel.py`, `routes/tenant_manual_portfolio.py`), included in the SaaS API. All require JWT unless noted.

These are the hosted equivalents of the local operator dashboard. Decision-card payloads share `webapp/decision_card_service.py` with local.

## Status & OAuth

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/status` | Token presence, last scan, validation. `?view=summary` slims `last_scan` and drops the diagnostics blob. Default remains full. |
| GET | `/api/health/deep` | Cached quote-health snapshot |
| GET | `/api/validation/status` | Platform validation artifact |
| GET | `/api/oauth/schwab/authorize-url` | Account OAuth authorize URL |
| GET | `/api/oauth/schwab/market/authorize-url` | Market OAuth authorize URL |
| GET | `/api/oauth/schwab/callback` | Account OAuth callback |
| GET | `/api/oauth/schwab/market/callback` | Market OAuth callback |
| GET | `/api/recovery/map` | Error recovery map |

## Scan, research, Intel

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/scan/status` | Last-scan shape (no in-process worker). `?view=summary` slims signal rows and drops the diagnostics blob. Default remains full. |
| GET | `/api/decision-card/{ticker}` | Scan-row decision card (`brief`, rank v2) |
| GET | `/api/check/{ticker}` | Quick technical check |
| GET | `/api/chart/{ticker}` | OHLC |
| GET | `/api/report/{ticker}` | Full report |
| GET | `/api/sec/analyze/{ticker}` | Latest filing analysis |
| GET | `/api/sec/compare` | Filing compare |
| GET | `/api/research/dossier/{ticker}` | Research dossier |
| GET | `/api/research/sharadar/{ticker}` | Sharadar Bundle PIT snapshot (`?refresh=1` bypasses cache) |
| GET | `/api/research/sharadar-compare/{ticker_a}/{ticker_b}` | Ticker vs ticker daily + latest ART (research only) |
| GET | `/api/research-desk/brief` | Tenant brief from that user's scan and book. Filing rows stay empty (`filing_scope`). Attaches tenant heatmap `cache` metadata. |
| GET | `/api/research-desk/company/{ticker}` | Tenant company file. Filing payload stays empty (`filing_scope`). |
| GET | `/api/research-desk/map` | Measured sector map for the tenant session. Theme Stage 2 rows are currently empty. |
| GET | `/api/research-desk/sectors` | Tenant sector board; `?etf=` drills into names |
| GET | `/api/research-desk/screener` | Tenant screener. Filing floor rows stay empty (`filing_scope`). |
| GET | `/api/research-desk/earnings` | Tenant earnings from PEAD cache. Filing floor stays empty. |
| GET | `/api/research-desk/financing` | Empty filing events plus `filing_scope` |
| GET | `/api/research-desk/following` | Tenant holdings and last-scan names. Watchlist stays empty. |
| GET | `/api/research-desk/notes` | Tenant-scoped notes |
| POST | `/api/research-desk/notes` | Store a tenant note |
| GET | `/api/research-desk/library` | Tenant-scoped library |
| POST | `/api/research-desk/library` | Tenant library upload |
| GET | `/api/research-desk/guide` | Desk how-to steps |
| GET | `/api/research-desk/edge` | Read-only explicit unavailable gap. Tenant JWT scope preserved; operator historical dossier not read. |
| GET | `/api/research-desk/prospective-evidence` | Read-only explicit unavailable gap. Tenant JWT scope preserved; operator ledger not read. |
| GET | `/api/decision-inbox` | Tenant decision inbox. Filing events stay empty. `places_order` is false. Records stay in that tenant desk dir. |
| POST | `/api/decision-inbox` | Store a tenant human decision. Does not place an order. |
| GET | `/api/position-intel` | Intel tab (per-tenant cache) |
| GET | `/api/position-intel/lookup` | Single-ticker Intel lookup |

## Portfolio, book, trades

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/portfolio` | Tenant positions |
| GET | `/api/portfolio/risk-dashboard` | Unified risk pack |
| POST | `/api/portfolio/manual/positions` | Price a typed-in book |
| POST | `/api/portfolio/risk-dashboard/manual` | Risk pack for a typed-in book |
| GET | `/api/book/calendar` | P/L calendar |
| GET | `/api/book/tax` | ST/LT realized + tax estimate |
| GET | `/api/sectors` | Sector heatmap |
| GET | `/api/pending-trades` | List pending trades |
| POST | `/api/trades/{id}/approve` | Approve + execute |
| POST | `/api/trades/{id}/reject` | Reject trade |
| GET | `/api/trades/{id}/preflight` | Pre-trade checklist |
| GET | `/api/settings/profiles` | Profile catalog |
| POST | `/api/settings/profile` | Switch settings profile |
| POST | `/api/onboarding/start` | Start onboarding |
| POST | `/api/onboarding/step/{step}` | Run onboarding step |

`GET /api/onboarding/status` is served by `main_saas.py`, not this router.

## Learning

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/decision-dashboard` | System decision snapshot |
| GET | `/api/performance` | Performance metrics |
| GET | `/api/calibration/summary` | Calibration (AppState) |
| POST | `/api/evolve/run` | Post-mortem tuner |
| POST | `/api/challenger/run` | Challenger cycle |
| GET | `/api/ablation/status` | Idle hosted stub (`hosted_unavailable`) |
| POST | `/api/ablation/run` | Rejected — local operator only |

## Related Pages

- [[saas-endpoints]] — parent API
- [[saas-api]] — architecture
- [[local-dashboard-endpoints]] — local equivalents
- [[schwab-auth]] — OAuth flow
- [[sharadar-bundle]] — Sharadar research snapshot + compare
- [[research-desk]] — tenant-scoped `/api/research-desk/*` and `/api/decision-inbox`
- [[cio-brain-evidence]] — tenant filing fail-closed and inbox contract
- [[cio-brain-gaps]] — hosted tenant runtime unverified in this pass
- [[edge-discovery]] — `GET /api/research-desk/edge`

---

*Last compiled: 2026-12-29*
