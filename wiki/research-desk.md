---
source: schwab_skill/core/research_desk.py, schwab_skill/core/decision_inbox.py, schwab_skill/webapp/routes/research_desk.py, schwab_skill/webapp/routes/tenant_research_desk.py
created: 2026-12-29
updated: 2026-12-31
tags: [research, dashboard, sharadar, frontend, cio]
---

# Research Desk

> Local Research workspace plus Today CIO briefing and decision inbox. Views use measured stores only. Missing clocks stay Unknown. Nothing on these surfaces places an order.

## Purpose

The Research desk sits on the existing five-tab dashboard. Default Research tab stays Portfolio. A sticky company search sits above the grouped rail: Desk, Book, Tools. `/` focuses the company search. Missing prices, filings, estimates, peer medians, and sandbox scores stay blank with a source-gap reason. Company files format Sharadar dollars, multiples, and ratios for reading; the stored values stay unchanged.

Today mounts a CIO briefing and a decision inbox above the morning note. Both are decision support. Approval stays on the Today pending queue.

Live 8182 Python identity is not claimed on this page. Disk routes and the running process can differ until an operator restart. See [[cio-brain-evidence]] and [[cio-brain-gaps]].

## Data sources

- Last scan `entry_family` (`stage2`, `both`, `pead_primary`, `horizon`)
- Portfolio holdings. Option symbols are dropped. Holdings prefer `underlying` when it matches the equity ticker pattern.
- Sector heatmap versus SPY
- Daily bars: list views read the price cache only (`fetch=False`). Company files may fetch.
- Filing intel events and floor screen on the local desk. Tenant desk views leave those rows empty because the tables are not tenant-scoped.
- PEAD cache: latest **reported** row (`actual_eps` present and date `<= today`); future dates stay on an upcoming list
- Sharadar snapshot, daily multiples, and ART `fundamentals_history`
- SEC companyfacts DCF as a separate column, not blended into Sharadar multiples
- Theme Stage 2 view for the measured map. Local list path reads the theme cache only. Tenant map currently returns empty theme rows.
- Stored edge-discovery dossier at `schwab_skill/research/out/edge_discovery_dossier.json`. The desk reads that file. It does not rerun the study.
- Prospective E1/M1 evidence from `GET /api/research-desk/prospective-evidence`. The local operator desk may read stored `research/out/prospective` artifacts. The tenant desk returns an unavailable gap and does not read the operator ledger.

## Cache contract

Heatmap TTL is 45 seconds. A fresh cache returns immediately. A stale cache returns while a background refresh runs. A cold cache still waits for the first measured heatmap. Brief, Map, and Sectors attach `cache` metadata:

| Field | Meaning |
|-------|---------|
| `stale` | Cache age exceeded TTL, or the payload is marked stale |
| `age_sec` | Seconds since the cache write; null when no cache exists |
| `stored_at` | ISO time of the cache write |
| `last_success_at` | Last successful heatmap or theme refresh |
| `refresh_in_progress` | Background refresh is running |
| `last_error` | Last refresh error string, or null |
| `ttl_sec` | 45.0 |
| `has_last_success` | Cached payload is a non-empty object |

Map also returns `theme_cache` with the same fields. The UI helper `cacheStatusHtml` prints last success, age, stale, refresh, and failure. Decision inbox attaches `cache` from the heatmap meta without rewriting `stale` on the inbox payload.

## Surfaces

| Tab | `?section=` | API |
|-----|-------------|-----|
| Brief | `brief`, `research-brief` | `GET /api/research-desk/brief` |
| Map | `research-map`, `map` | `GET /api/research-desk/map` |
| Sectors | `research-sectors` | `GET /api/research-desk/sectors` |
| Earnings | `earnings` | `GET /api/research-desk/earnings` |
| Financing | `financing` | `GET /api/research-desk/financing` |
| Company | `company` | `GET /api/research-desk/company/{ticker}` |
| Screener | `screener` | `GET /api/research-desk/screener` |
| Notes | `research-notes` | `GET/POST /api/research-desk/notes` |
| Library | `research-library` | `GET/POST /api/research-desk/library` |
| Following | `following` | `GET /api/research-desk/following` |
| Edge | `edge`, `research-edge` | `GET /api/research-desk/edge` and `GET /api/research-desk/prospective-evidence` |
| Guide | `research-guide` | `GET /api/research-desk/guide` |

Map ranks heatmap rows by measured vs-SPY and lists last-scan Stage 2 names. It does not use synthetic importance scores. The parked `#sectorsSection` heatmap stays hidden on the Sectors tab unless a frozen `?section=sectors` deep link asks for it.

Edge sits under Tools. Deep links stay `?section=edge` and `?section=research-edge` (`#researchEdgeSection`). The tab has two separate stores.

Historical discovery is the stored cycle-2 dossier. It shows the stored verdict, strongest candidate or `none`, blockers, invalidation criteria, book-diagnosis highlights, sample scope, and stored hypothesis scores when those fields exist. Stored coverage (`tickers_requested`, `tickers_loaded`, `panel_rows`, `weeks`) is shown when present; missing coverage stays blank. A dossier with `tickers_requested` below 2000 is labeled a partial sample, not the full S&P 1500 measurement. A 50-ticker dossier is also labeled a smoke. A missing dossier returns `status=missing` and `verdict=null`. A `no_survivor` verdict stays `no_survivor`. Cycle-4 `no_credible_alpha` is diagnostic only. 2020-2026 is examined evidence, not a holdout. The tab reads the cycle-2 dossier only. Cycle-4 diagnostic artifacts are not loaded. See [[edge-discovery]].

Prospective E1/M1 evidence is a data-readiness view, not scored alpha and not a promotion. Verified receipts, provisional snapshots, candidate or eligible events, and outstanding outcomes stay distinct. A stored zero prints `0`. A missing or malformed count stays Unknown. `UNMEASURED` is not a pass. Primary endpoint and confidence stay hidden. Capture authorization is not proof a collector is running. The local operator route may read the stored prospective ledger. The tenant route returns `status=unavailable` with a `prospective_scope` gap and does not read that operator ledger. Plugin LIVE stays `regime_v2_only`. Nothing on Edge places an order.

Alpha candidate dispositions sit at the bottom of the Foundations tab (`?section=foundations`) on the local dashboard. **Load evidence** calls `GET /api/research-desk/alpha-disposition-evidence` and groups candidates as rejected, data-blocked, future unmeasured, diagnostic, or unknown, with the reason, stored measurements, and cited sources for each. Groups are not a ranking. `python scripts/build_alpha_disposition_evidence.py` writes the envelope and a companion pin from repo-owned study files. The loader serves that pair only when the envelope bytes match `alpha_disposition.pin.json` (`envelope_sha256`, `envelope_bytes`, and cited source hashes). A missing, unreadable, or malformed pin fails closed. The files are read from `TRADINGBOT_CIO_ALPHA_DISPOSITION_DIR`, or `data/cio_evidence/alpha_disposition/` by default, and are not stored in git. Cited source files are hashed again on each load; if one changed after the review, or could not be rechecked on this machine, the response is `partial` and each candidate citing it is marked. SaaS has no route and does not mount the view.

## Journeys

**Today briefing.** `panels/cioBriefing.js` loads `/api/scan/status?view=summary`, `/api/portfolio`, `/api/pending-trades`, `/api/health/deep`, and `/api/validation/status`. `modules/cioBriefing.js` answers seven questions: what changed, what matters to the book, what could hurt holdings, which opportunity to inspect, which decisions are pending, what is stale or unverified, and what remains blocked. Missing clocks stay Unknown. Plugin LIVE is quoted as `regime_v2_only`. The opportunity link opens `/?screen=research&section=company&ticker=<lead>` when a scan name exists.

**Decision inbox.** `panels/decisionInbox.js` loads `GET /api/decision-inbox`. Rows are pending approvals, holdings, then last-scan candidates, capped at 24. Each item carries market change, thesis, evidence, risk challenge, company and pending links, stored clocks, last human record, and `places_order: false`. Human actions are `acknowledge`, `defer`, `challenge`, `watch`, and `pass`. `approve` is rejected. Records store under `.runtime/research_desk/decision_records.json` locally, or the tenant desk dir on SaaS. A 404 tells the operator the running process does not yet serve the inbox API.

**Research Brief / Map / Company.** Brief, Map, and Company are one click from the rail. `?ticker=` on the company deep link fills the search box and loads that file. Company `found` is true when scan, filing, bars, Sharadar, or chart exists. Sector median needs at least 3 cached Sharadar peer snapshots; otherwise the company column stays and the median is a source gap.

**Filings.** Quick check Filings (`?section=filings`) shows the floor screen and filing-change feed. Evidence collapses to a stored excerpt of at most 220 characters, plus a SEC index URL when CIK and accession exist. Company files use the same excerpt helper.

**Guide.** `?section=research-guide` opens `#researchGuideSection` and loads `GET /api/research-desk/guide`. The payload is read-only. Disk steps cover Brief, Map, Sectors, Screener, Company, Notes, a measured-versus-unmeasured Edge step, and Decision inbox. The builder is `research_guide()` in `schwab_skill/webapp/routes/research_desk.py`. The tenant guide reuses that function. `core/research_desk.py` has no guide builder. Open Edge from its Guide link or with the frozen aliases `?section=edge` or `?section=research-edge` and read historical `no_survivor` / diagnostic results separately from prospective data-readiness. Missing counts stay Unknown. Stored zeros stay `0`. Operator and tenant evidence scope stay distinct. Guide and Edge do not promote a plugin or place an order.

**Edge.** Open `?section=edge` or `?section=research-edge`. Read the historical dossier first as examined evidence: `no_survivor` stays `no_survivor`, and a diagnostic verdict is not a holdout. Then read prospective readiness as a separate clock: missing ledger or malformed counts stay Unknown, stored zeros stay `0`, and `UNMEASURED` is not a pass. Tenant historical and prospective evidence stay unavailable; operator artifacts are not shared with tenants. Do not treat either store as promotion evidence.

`GET /api/status?view=summary` keeps connection clocks and slims `last_scan`. The default `/api/status` payload stays full so the protected `app.js` restore path still works. `GET /api/scan/status?view=summary` keeps ticker, score, and strategy on signal rows and drops nested blobs. Tenant `GET /api/scan/status?view=summary` now slims `last_scan` the same way.

## Contracts

- Responses stay `ApiResponse(ok, data, error)`.
- Local desk router uses `require_api_key_if_set`. Tenant routes require JWT.
- Inbox payload `places_order` is false on the list and on each stored record.
- Inbox GET on disk peeks the health-deep cache and does not start a new quote probe. Risk text uses the quote clock, not the 20s health-deep cache stale flag. An empty cache still leaves the probe Unknown.
- Tenant filing, floor, watchlist, and inbox events stay empty and add `filing_scope` to `source_gaps` or inbox `limitations`.
- Local `main.py` mounts `webapp/routes/research_desk.py`. SaaS mounts `webapp/routes/tenant_research_desk.py`.

## Tests on disk

- `tests/test_research_desk.py` — missing feeds stay blank; option symbols drop; stale heatmap does not block; theme list path does not fetch; company `found`; sector median needs 3 peers; edge dossier honesty
- `tests/test_decision_inbox.py` — pending/holding/candidate rows; option symbols skipped; `places_order` false; record round trip; `approve` rejected; quote clock ignores health-deep cache stale; HTTP GET stays authenticated and never places an order
- `tests/test_status_summary.py` — `/api/status` summary drops diagnostics blobs
- `tests/test_tenant_research_isolation.py` — tenant router does not import local filing loaders
- `tests/js/cioBriefing.test.mjs`, `tests/js/decisionInbox.test.mjs`, `tests/js/researchDesk.test.mjs`
- `tests/test_alpha_disposition_evidence.py`, `tests/test_alpha_disposition_builder.py`, `tests/js/researchAlphaDisposition.test.mjs` — companion pin, contract, `as_of` cutoff, changed-source flags, auth, load-on-click
- `tests/test_research_guide_wave4.py` — offline wiki/route/guide source contract; disk guide includes Edge; live deployment is unverified

This wiki pass did not rerun those tests. See [[cio-brain-evidence]].

## Honest gaps

Still out of scope: global / non-US files, paid consensus, 10-year yield and credit unless a current provider returns them, filing NLP operating KPIs, shared multi-user vault, illustrative 3D sandbox scores.

Open verification gaps, including live 8182 Python, Playwright, and unsigned authority gates, are listed on [[cio-brain-gaps]].

## Deploy

Local operator UI is **https://127.0.0.1:8182/** via `python scripts/start_local_dashboard.py`. SaaS mounts the tenant desk router with JWT and that tenant’s scan/book.

SSE `scan_completed` refreshes Brief, Map, Sectors, Screener, and Following when those tabs are open.

## Related Pages

- [[frontend-route-contract]] — Frozen `?section=` aliases, including `edge`, `research-edge`, `research-guide`, `inbox`, and `decision-inbox`
- [[webapp-dashboard]] — Local dashboard run path
- [[sharadar-bundle]] — Sharadar snapshot used by the company file
- [[companyfacts-pricing]] — Separate DCF column
- [[saas-api]] — Tenant JWT routes
- [[edge-discovery]] — Stored discovery dossier inspected by the Edge tab
- [[local-dashboard-endpoints]] — Local desk, inbox, and summary routes
- [[tenant-dashboard-endpoints]] — Tenant desk and inbox routes
- [[cio-brain-evidence]] — Disk evidence manifest for this desk work
- [[cio-brain-gaps]] — Unverified items and remaining gates
- [[signal-edge-ledger]] — `plugin_live: regime_v2_only`

---

*Last compiled: 2026-12-31*
