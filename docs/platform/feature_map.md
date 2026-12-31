# Platform feature map

WAVE 6 audit of the local operator dashboard in `schwab_skill/`. Status comes from a fixture-env process on `http://127.0.0.1:52795` (follow-up required-query calls on port 64621). The live install at `https://127.0.0.1:8182` was not started, stopped, or probed.

Ledger quote from `schwab_skill/signal_edge_ledger.json` (`updated` 2026-10-08): `plugin_live` is `regime_v2_only`. `schwab_skill/phase1_progress_signal_gate.json` is not in this checkout. This audit does not invent profit-factor numbers.

## Probe method

- Worktree: `D:\TradingBot_w6_audit`, branch `tb/w6-audit`, revision `f2f84843cc67`.
- Server: `uvicorn webapp.main:app` on an ephemeral loopback port. Fixture `WEB_API_KEY`. Temp SQLite. No Schwab, Finnhub, FRED, Sharadar, Polygon, or EDGAR user-agent secrets.
- Called 166 OpenAPI GET routes, then re-called 11 routes that returned 422 until required query params were supplied.
- Playwright loaded 25 `?screen=` / `?section=` URLs. axe-core ran on each loaded screen.
- Browser `localStorage` API-key injection did not fully authenticate dashboard fetches. Today logged one 401. Screen HTML still returned 200.
- Hidden OAuth start routes (`include_in_schema=False`) were not in the OpenAPI inventory. They need Schwab app keys and are skip-with-reason in the smoke test.
- SaaS `webapp/main_saas.py` and `tenant_*.py` routers exist. This map covers the local operator app.

Status vocabulary: **live** (usable measured payload), **stale** (fixture, pending, or aged cache), **missing data** (empty store or required param/fixture absent), **fail-closed** (explicit unavailable / auth / disabled), **broken** (HTTP 500/503), **skip** (SSE or OAuth callback).

Counts after payload review: screens 25/25 HTTP 200. GET routes: 166 OpenAPI plus 2 hidden OAuth starts. Original probe: 103 HTTP-200 classified live, 41 fail-closed, 14 missing-data, 5 broken, 3 skip. After reading bodies, many HTTP-200 empties are missing data or fail-closed; the route table uses the refined status.

## Top-level screens

| Screen | URL | User question | Data / freshness | Status | Redundant with | Difficulty | A11y |
|---|---|---|---|---|---|---|---|
| Today / operations | `/?screen=operations` | What needs attention before the next scan or approval? | Scan status, CIO briefing, decision inbox, catalyst scorecard. Scan last ran in the fixture process with 0 signals. | live HTML; data mixed / fail-closed without Schwab | Research Brief, morning note | Today stacks CIO briefing, inbox, scan, pending, agents. Decision inbox is omitted from `SCREEN_SECTIONS.operations`. | axe clean; one console 401 |
| Research | `/?screen=research` | What does the desk know about the book and the market? | Default tab is Portfolio. Broker routes fail closed without Schwab. | live HTML; portfolio fail-closed | Cockpit portfolio, Intel | 19 research tabs. Edge/Drivers/Foundations/Sources/Terrain/Valuation exist in HTML and `researchTabs.js` but are omitted from `app.js` `SCREEN_SECTIONS.research`. | Portfolio: axe `aria-required-children` critical (1 node) |
| Intel | `/?screen=intel` | What is conviction, volatility, and options context for holdings? | `/api/position-intel` fail-closed: broker authorization missing. | fail-closed | Research portfolio / Quick check | Needs Schwab account auth. | axe clean |
| System / diagnostics | `/?screen=diagnostics` | Is the desk healthy, calibrated, and configured? | Health ribbon, government news fixtures, job heartbeat, settings, onboarding. | live HTML; tokens disconnected | OS data-health | Settings live under System. Deep health quote probe was pending. | axe `aria-allowed-attr` critical (7 nodes) |
| Backtest | `/?screen=backtest` | What OS / backtest evidence is stored? | OS home, journal, risk check, library, leaderboard, three-minds paper. | live HTML; empty runs | Research Edge | `section=library` aliases to OS library, not the research vault (`research-library`). | axe clean |

Also loaded: `/?screen=operations&section=inbox`, `/?screen=operations&section=scan`, and each research tab (`brief`, `company`, `map`, `sectors`, `following`, `screener`, `earnings`, `financing`, `sec` → Quick check, `research-notes`, `research-library`, `edge`, `drivers`, `foundations`, `sources`, `research-guide`, `terrain`, `valuation`). All returned HTTP 200. Terrain: axe `color-contrast` serious (44 nodes).

## Dashboard sections and panels

| Section / panel | Screen | User question | Source / freshness | Status | Redundant with | Difficulty | A11y |
|---|---|---|---|---|---|---|---|
| `cioBriefingSection` | Today | What is the CIO morning read? | CIO briefing modules; scan/book clocks | live HTML; fixture desk empty | Brief, morning note | Sits above the fold with inbox and morning note | in Today axe pass |
| `decisionInboxSection` | Today | Which decisions are waiting? | `/api/decision-inbox`; probe headline: no measured items stored | missing data | pendingSection | Deep link `section=inbox` works; id omitted from `SCREEN_SECTIONS.operations` | in Today axe pass |
| `morningNote` | Today | What is the morning note? | morningNote.js | live HTML | CIO briefing, Brief | Third overlapping narrative on Today | in Today axe pass |
| `catalystScorecardSection` | Today | Did catalyst calls beat SPY? | `/api/catalyst-scorecard`; empty, 0 calls | missing data | OS journal | Needs 24 resolved calls before a first read | in Today axe pass |
| `retestStatusSection` | Today | Are names retesting? | `/api/retest-status`; freshness pending, 0 rows | stale | weekly holdings | Background compute | in Today axe pass |
| `scanSection` / `scanStudioPanel` / `scanDetailPanel` | Today | What did the scan find? | `/api/scan/status`; idle, 0 signals | stale | Research screener | Scan → review → approve is the Today subtitle | in Today axe pass |
| `pendingSection` | Today | Which trades await approval? | `/api/pending-trades`; empty list | missing data | decision inbox | Approval UI; this audit does not place orders | in Today axe pass |
| `peadCanarySection` | Today | How is the PEAD canary sleeve doing? | settled lessons / PEAD cache | missing data | Earnings tab | Paper sleeve | in Today axe pass |
| `settledLessonsSection` | Today | What paper lessons settled? | `/api/settled-lessons`; still paper, 0 of 30 | live empty-state | calibration | Clear empty copy | in Today axe pass |
| `operatorAgentsSection` / `grokReviewSection` / `agentMonitorSection` / tab agents | Today | What are desk agents saying? | tab-agent APIs; Grok mode off, key not configured | fail-closed / idle | each other | Several agent folds on one screen | in Today axe pass |
| `researchSummaryLanding` + portfolio panels | Research / Portfolio | What is the book worth and how concentrated is it? | `/api/portfolio*` fail-closed without Schwab | fail-closed | cockpit portfolio, Intel | Default research tab | aria-required-children on portfolio |
| `weeklyHoldingsSection` | Research / Portfolio | Are holdings above the 10-week SMA? | `/api/weekly-holdings` fail-closed | fail-closed | retest status | Needs holdings | portfolio |
| `themeStage2Section` | Research / Portfolio | Which themes are Stage 2? | `/api/theme-stage2`; reference ETFs, some unresolved baskets | live | map / sectors | Several themes are ETF proxies only | portfolio |
| `performanceSection` | Research / Portfolio | What performance is stored? | `/api/performance` | live empty artifact | Backtest | Parked near portfolio | portfolio |
| `cockpitSection` / `cockpitMergedPanel` | Research / Portfolio | What is market context? | cockpit market/movers/watchlists | mixed; movers empty without Schwab | Research portfolio | Cockpit merged into Research | portfolio |
| `researchBriefSection` | Research / Brief | What changed on the desk? | `/api/research-desk/brief`; Technology leads SPY; 0 holdings | live | CIO briefing, morning note | Clear tab hint | axe clean |
| `researchMapSection` | Research / Map | Which sectors lead SPY? | `/api/research-desk/map`; measured ETF rows | live | Sectors, Terrain, `/api/sectors` | Overlaps Sectors | axe clean |
| `researchSectorsSection` | Research / Sectors | Who leads each sector? | `/api/research-desk/sectors`; leaders/laggards empty | live sectors, missing names | Map, parked `sectorsSection` | Parked classic sectors panel still in DOM | axe clean |
| `researchCompanySection` | Research / Company | What is the company file? | `/api/research-desk/company/{ticker}`; AAPL found, identity null, chart available | live partial | Quick check, SEC, Sharadar | Search ticker in the desk bar | axe clean |
| SEC company evidence on Company / Earnings / Financing | Research | What do SEC filings say about financing, profit, cash, dates? | company-evidence routes; `submissions_missing` on this worktree | fail-closed | Filing Intel, dossier | Needs local SEC submissions cache | axe clean |
| `researchEarningsSection` | Research / Earnings | Which earnings dates and reactions exist? | `/api/research-desk/earnings` empty; calendar fail-closed | missing data / fail-closed | PEAD canary | Two earnings surfaces on one tab | axe clean |
| `researchFinancingSection` | Research / Financing | Which dilution events are stored? | `/api/research-desk/financing`; no events stored | missing data | SEC company financing | Empty-state copy is clear | axe clean |
| `researchScreenerSection` | Research / Screener | Which names pass ready screens? | `/api/research-desk/screener`; 0 rows; cached-screener fail-closed | missing data | Today scan | Observed names only | axe clean |
| `researchFollowingSection` | Research / Following | What am I watching? | watch/bench seeds; last_close null | live list, missing prices | Filing Intel watchlist | Prices missing without bars | axe clean |
| `researchNotesSection` | Research / Notes | What notes are in the book? | local notes; empty columns | missing data | book journal | Local only | axe clean |
| `researchLibrarySection` | Research / Library | What files are in the vault? | local uploads; count 0 | missing data | `section=library` opens OS library | Alias collision | axe clean |
| `researchEdgeSection` | Research / Edge | What edge evidence is stored? | edge dossier missing; prospective missing | missing data | Foundations, System decision board | Omitted from `SCREEN_SECTIONS.research` | axe clean |
| `researchDriverStudiesSection` | Research / Drivers | What moves the stock? | driver-studies; no_measured_exposures | fail-closed | industry study | Omitted from `SCREEN_SECTIONS.research` | axe clean |
| `researchFoundationsSection` | Research / Foundations | Which claims have evidence? | foundations partial; quotes ledger `regime_v2_only` | live partial | Edge | Omitted from `SCREEN_SECTIONS.research` | axe clean |
| `researchSourceCoverageSection` | Research / Data Sources | Which inputs are cached? | source-coverage partial; 1 of 15 checked | fail-closed / partial | System health | Omitted from `SCREEN_SECTIONS.research` | axe clean |
| `researchGuideSection` | Research / Guide | How does the loop work? | static guide steps | live | none | Clear | axe clean |
| `researchMarketTerrainSection` | Research / Terrain | How did sector ETFs move vs SPY? | market-terrain; data_scope_required | fail-closed | Map, Sectors | Omitted from `SCREEN_SECTIONS.research` | color-contrast 44 nodes |
| `researchValuationWorkbookSection` | Research / Valuation | Can I underwrite FCFF locally? | valuation-prefill; data_scope_required | fail-closed | pricing model | Blank until click; omitted from SCREEN_SECTIONS | axe clean |
| `quickCheckSection` + Deep diligence | Research / Quick check | Does this ticker check out? | check/report/chart; yfinance fallback on probe | live | Company, SEC, Sharadar, pricing, Filing Intel | Brief vs Deep; four ticker inputs share a rail | axe clean |
| `eventProbabilitySection` | Research / Quick check | What event probabilities apply? | layer off, stub provider | fail-closed | catalyst scorecard | Disabled by config | axe clean |
| `liquidPositioningSection` | Research / Quick check | What is liquid positioning? | shadow; 0 rows | missing data | none | Shadow collector | axe clean |
| `pricingModelSection` | Research / Quick check | What does companyfacts pricing say? | EDGAR UA missing; status error | fail-closed | valuation, Sharadar | Needs real UA | axe clean |
| `sharadarBundleSection` / compare | Research / Quick check | What PIT fundamentals, Form 4, 13F exist? | Sharadar disabled without key | fail-closed | Company file | Paid/key source; $0 fill is SEC | axe clean |
| `filingIntelSection` | Research / Quick check | What filings changed? | Filing Intel disabled; AAPL unknown ticker | fail-closed | SEC analyze, financing | Needs enabled ingest + UA | axe clean |
| `secCompareSection` / report / management | Research / Quick check Deep | How do two filings compare? | SEC routes fail-closed without UA/cache | fail-closed | Company SEC rail | Deep mode only | axe clean |
| parked `moversSection` / `sectorsSection` / recovery / learning | Research | Legacy market color | cockpit movers / sectors / recovery map | parked | Map, Sectors, Quick check | Hidden unless frozen deep link | n/a parked |
| `positionIntelSection` | Intel | What is position intelligence? | `/api/position-intel` auth_error | fail-closed | Research portfolio | Connect Schwab first | axe clean |
| `healthRibbon` / `systemSummaryLanding` / blockers | System | What is blocking the desk? | `/api/status`, `/api/health/deep` | fail-closed tokens | OS data-health | Clear connect CTA | aria-allowed-attr |
| `governmentNewsSection` | System | Which government headlines matter? | fixture headlines without Finnhub | stale | none | Lives on System, not Research | aria-allowed-attr |
| `jobHeartbeatSection` | System | Did scheduled jobs run? | `/api/job-heartbeat` | live | Filing Intel status | Clock note on payload | aria-allowed-attr |
| `decisionDashboardCard` / book width / calibration / shadow / review | System | Is the signal stack reliable? | decision-dashboard, calibration empty, shadow scoreboard | mixed | Edge / Foundations | Quotes ledger gates; this audit does not recompute PF | aria-allowed-attr |
| `onboardingSection` / settings | System | How do I connect and configure? | onboarding steps all false | fail-closed | OAuth routes | Connect Schwab lives here | aria-allowed-attr |
| `osHome` / journal / risk / health / drift / library | Backtest | What is the OS book and journal? | OS APIs; journal empty; risk-check needs ticker; data-health red | mixed | catalyst scorecard, research library | `section=library` lands here | axe clean |
| backtest hub / queue / result / three-minds paper | Backtest | What backtests ran? | empty runs; three-minds recording, 0 closed | missing data / live recording | performance panel | Own top-level screen | axe clean |

## API GET routes

Path params filled with fixtures (`AAPL`, `MSFT`, missing artifact/task/run ids). Required query params were omitted on the first pass (HTTP 422) and supplied on the follow-up pass.

| Route | HTTP | Status | User question | Source / freshness | Redundant with | Notes |
|---|---|---|---|---|---|---|
| `/` | 200 | live | Open the operator dashboard. | static HTML |  |  |
| `/os` | 200 | live | Open TradingBot OS / backtest home. | static HTML |  |  |
| `/simple` | 200 | live | Open the simplified dashboard shell. | static HTML |  |  |
| `/login` | 200 | live | Sign in to the local operator desk. | static HTML |  |  |
| `/legal.html` | 200 | live | Read legal disclosures. | static HTML |  |  |
| `/cockpit` | 200 | live | Open the cockpit shell. | static HTML |  |  |
| `/healthz` | 200 | live | Is the process up? | static HTML |  |  |
| `/OS` | 200 | live | Open TradingBot OS / backtest home. | static HTML |  |  |
| `/api/ablation/status` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/agents/grok/capabilities` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/auth/session` | 200 | live | Is the operator session authenticated? | local dashboard services |  |  |
| `/api/backtest-artifacts` | 200 | live | Backtest hub, run, or artifact. | local dashboard services |  |  |
| `/api/backtest-artifacts/{name}` | 404 | missing data | Backtest hub, run, or artifact. | local dashboard services |  | /api/backtest-artifacts/missing-artifact.json |
| `/api/backtest-hub` | 200 | live | Backtest hub, run, or artifact. | local dashboard services |  |  |
| `/api/backtest-runs` | 200 | missing data | Backtest hub, run, or artifact. | local dashboard services |  |  |
| `/api/backtest-runs/tasks/{task_id}` | 404 | missing data | Backtest hub, run, or artifact. | local dashboard services |  | /api/backtest-runs/tasks/missing-task |
| `/api/backtest-runs/{run_id}` | 404 | missing data | Backtest hub, run, or artifact. | local dashboard services |  | /api/backtest-runs/missing-run |
| `/api/backtest-study` | 200 | live | Backtest hub, run, or artifact. | local dashboard services |  |  |
| `/api/book/calendar` | 200 | live | Book calendar, tax, journal, or export. | local dashboard services |  |  |
| `/api/book/export` | 500 | broken | Download the YTD book workbook. | local dashboard services |  |  |
| `/api/book/export/status` | 200 | fail-closed | Book calendar, tax, journal, or export. | local dashboard services |  |  |
| `/api/book/journal` | 200 | fail-closed | What book journal notes exist? | local dashboard services |  |  |
| `/api/book/journal/{symbol}` | 200 | missing data | Book calendar, tax, journal, or export. | local dashboard services |  | /api/book/journal/AAPL |
| `/api/book/tax` | 200 | live | Book calendar, tax, journal, or export. | local dashboard services |  |  |
| `/api/book/tax/prefs` | 200 | live | Book calendar, tax, journal, or export. | local dashboard services |  |  |
| `/api/calibration/summary` | 200 | missing data | Is calibration measured yet? | local dashboard services |  |  |
| `/api/catalyst-scorecard` | 200 | missing data | Did catalyst calls beat SPY over 20 sessions? | local dashboard services | OS journal |  |
| `/api/challenger/history` | 200 | missing data | Operator dashboard read. | local dashboard services |  |  |
| `/api/challenger/latest` | 200 | missing data | Operator dashboard read. | local dashboard services |  |  |
| `/api/chart/{ticker}` | 200 | live | What are the daily candles for this ticker? | Schwab history with yfinance fallback; local cache |  | /api/chart/AAPL |
| `/api/check/{ticker}` | 200 | live | Does this ticker pass a quick Stage 2 / VCP check? | yfinance fallback on this probe; Stage 2 / VCP / DCF | company, SEC, Sharadar, pricing, Filing Intel | /api/check/AAPL |
| `/api/cockpit/blotter` | 200 | missing data | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/decision-packets` | 200 | live | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/deltas` | 200 | live | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/execution/quality` | 200 | live | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/market` | 200 | live | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/movers` | 200 | fail-closed | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/opportunities` | 200 | missing data | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/portfolio` | 200 | fail-closed | Cockpit market or book context. | scan store, Schwab, or cockpit cache | research portfolio |  |
| `/api/cockpit/review` | 200 | live | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/shadow-scoreboard` | 200 | fail-closed | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/cockpit/symbol/{ticker}/options` | 200 | fail-closed | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  | /api/cockpit/symbol/AAPL/options |
| `/api/cockpit/watchlists` | 200 | missing data | Cockpit market or book context. | scan store, Schwab, or cockpit cache |  |  |
| `/api/config` | 200 | live | What public dashboard config is in force? | local dashboard services |  |  |
| `/api/config/effective` | 200 | live | What effective config verdict is in force? | local dashboard services |  |  |
| `/api/data-provider/status` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/decision-card/{ticker}` | 200 | fail-closed | What is the decision card for this scan name? | local dashboard services |  | /api/decision-card/AAPL |
| `/api/decision-dashboard` | 200 | live | How reliable is the signal stack? | local dashboard services |  |  |
| `/api/decision-inbox` | 200 | missing data | What decisions are waiting? | local dashboard services |  |  |
| `/api/event-probability/catalog` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  |  |
| `/api/event-probability/{ticker}` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  | /api/event-probability/AAPL |
| `/api/events` | skip | skip | Stream live dashboard events. | local dashboard services |  |  |
| `/api/filing-intel/events` | 200 | missing data | Which filing events are stored? | Filing Intel SQLite / EDGAR |  |  |
| `/api/filing-intel/floor-screen` | 200 | stale | Is the IWM floor screen open? | Filing Intel SQLite / EDGAR |  |  |
| `/api/filing-intel/status` | 200 | fail-closed | Is Filing Intel enabled and when did it last run? | local Filing Intel SQLite; EDGAR ingest when enabled |  |  |
| `/api/filing-intel/ticker/{ticker}` | 200 | fail-closed | What filings does this ticker have? | Filing Intel SQLite / EDGAR |  | /api/filing-intel/ticker/AAPL |
| `/api/filing-intel/watchlist` | 200 | live | Which names are on the Filing Intel bench/watch? | Filing Intel SQLite / EDGAR |  |  |
| `/api/government-news` | 200 | stale | Which government headlines tag to sectors? | Finnhub general news, else checked-in fixtures |  |  |
| `/api/health` | 200 | live | Is the API healthy? | local dashboard services |  |  |
| `/api/health/deep` | 200 | fail-closed | Are DB, tokens, and a live quote healthy? | Schwab quote probe; pending/fail-closed without tokens |  |  |
| `/api/job-heartbeat` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/liquid/overview` | 200 | missing data | Operator dashboard read. | local dashboard services |  |  |
| `/api/liquid/{ticker}` | 200 | missing data | Operator dashboard read. | local dashboard services |  | /api/liquid/AAPL |
| `/api/oauth/schwab/authorize-url` | 503 | broken | Start Schwab account OAuth. | local dashboard services |  |  |
| `/api/oauth/schwab/callback` | skip | skip | Operator dashboard read. | local dashboard services |  |  |
| `/api/oauth/schwab/market/authorize-url` | 503 | broken | Start Schwab market OAuth. | local dashboard services |  |  |
| `/api/oauth/schwab/market/callback` | skip | skip | Operator dashboard read. | local dashboard services |  |  |
| `/api/oauth/schwab/portal-config` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/onboarding/status` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  |  |
| `/api/operator-desk/status` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/os/data-health` | 200 | fail-closed | TradingBot OS read. | local dashboard services |  |  |
| `/api/os/drift` | 200 | missing data | TradingBot OS read. | local dashboard services |  |  |
| `/api/os/home` | 200 | live | TradingBot OS read. | local dashboard services |  |  |
| `/api/os/journal` | 200 | missing data | What OS journal entries exist? | local dashboard services |  |  |
| `/api/os/risk-check` | 200 | fail-closed | Does this ticker fit the OS risk slots? | local dashboard services |  | ticker=AAPL; book snapshot missing |
| `/api/os/runs` | 200 | missing data | TradingBot OS read. | local dashboard services |  |  |
| `/api/os/runs/{run_id}` | 200 | fail-closed | TradingBot OS read. | local dashboard services |  | /api/os/runs/missing-run |
| `/api/pending-trades` | 200 | missing data | Which trades are waiting for approval? | local dashboard services |  |  |
| `/api/performance` | 200 | live | What is stored backtest performance? | local dashboard services |  |  |
| `/api/portfolio` | 200 | fail-closed | What positions and marks does the book hold? | Schwab account; fail-closed without broker auth |  |  |
| `/api/portfolio/analytics` | 200 | fail-closed | What are portfolio analytics? | Schwab account; fail-closed without broker auth |  |  |
| `/api/portfolio/risk` | 200 | fail-closed | What is book risk? | Schwab account; fail-closed without broker auth |  |  |
| `/api/portfolio/risk-dashboard` | 200 | fail-closed | What does the risk dashboard show? | Schwab account; fail-closed without broker auth |  |  |
| `/api/position-intel` | 200 | fail-closed | Operator dashboard read. | Schwab account; fail-closed without broker auth |  |  |
| `/api/position-intel/lookup` | 200 | fail-closed | Operator dashboard read. | Schwab account; fail-closed without broker auth |  | /api/position-intel/lookup?ticker=AAPL |
| `/api/prob-rank/shadow-evidence` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/public-config` | 200 | live | What runtime mode is this desk? | local dashboard services |  |  |
| `/api/recovery/map` | 200 | live | Operator dashboard read. | local dashboard services |  | error=fixture |
| `/api/report/{ticker}` | 200 | live | What is the technical and DCF report? | local dashboard services |  | /api/report/AAPL |
| `/api/research-desk/alpha-digest` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/alpha-disposition-evidence` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/amd-tagged-cash-scopes` | 200 | live | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | ticker=AMD&as_of=2026-12-29; descriptive tagged cash |
| `/api/research-desk/annual-cash-conversion` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | ticker=AAPL; submissions_missing |
| `/api/research-desk/benchmark-qualification-evidence` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | /api/research-desk/benchmark-qualification-evidence?ticker=AAPL&as_of=2026-12-29 |
| `/api/research-desk/brief` | 200 | live | What changed across sectors, scan, and book? | sector heatmap + last scan + book; as_of stamped | CIO briefing, morning note |  |
| `/api/research-desk/cached-screener` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing | screener, scan | /api/research-desk/cached-screener?as_of=2026-12-29 |
| `/api/research-desk/candidate-company-operating-history` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | ticker=AAPL&as_of=2026-12-29; ticker_not_reviewed |
| `/api/research-desk/company-evidence-universe` | 200 | live | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/company-financing` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | ticker=AAPL; submissions_missing |
| `/api/research-desk/company-operating-history` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | /api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29 |
| `/api/research-desk/company-profit-bridge` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | ticker=AAPL; submissions_missing |
| `/api/research-desk/company/{ticker}` | 200 | live | What is the company file for this ticker? | local research files / caches; fail-closed when missing | Quick check / dossier | /api/research-desk/company/AAPL |
| `/api/research-desk/data-repair-readiness` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/driver-studies` | 200 | fail-closed | What measured driver studies exist? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/earnings` | 200 | missing data | Which earnings dates and reactions are stored? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/earnings-calendar` | 200 | fail-closed | What SEC earnings dates are on the calendar? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/edge` | 200 | missing data | What does the historical discovery dossier say? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/financing` | 200 | missing data | Which offerings, ATMs, or dilution events are stored? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/following` | 200 | live | Which names am I watching, holding, or scanning? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/foundations` | 200 | live | Which literature claims have measured desk evidence? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/guide` | 200 | live | How does the research loop work? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/industry-study` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | /api/research-desk/industry-study?as_of=2026-12-29 |
| `/api/research-desk/industry-total-return-evidence` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | /api/research-desk/industry-total-return-evidence?as_of=2026-12-29 |
| `/api/research-desk/library` | 200 | missing data | Research-desk read for this view. | local research files / caches; fail-closed when missing | OS library alias collision on section=library |  |
| `/api/research-desk/macro-brief` | 200 | live | What is the pinned macro brief as of this date? | local research files / caches; fail-closed when missing |  | /api/research-desk/macro-brief?as_of=2026-12-29 |
| `/api/research-desk/macro-canonical` | 200 | live | What do the five official macro releases say as of this date? | pinned BEA/Fed/BLS snapshot; latest vintage, not PIT |  | /api/research-desk/macro-canonical?as_of=2026-12-29 |
| `/api/research-desk/macro-sources` | 200 | fail-closed | What FRED macro receipts are pinned as of this date? | local research files / caches; fail-closed when missing |  | as_of=2026-12-29; latest_vintage_non_pit / evidence dir |
| `/api/research-desk/map` | 200 | live | Which sectors lead SPY on the measured map? | local research files / caches; fail-closed when missing | sectors, terrain, theme-stage2 |  |
| `/api/research-desk/market-terrain` | 200 | fail-closed | How did sector ETFs move versus SPY? | local research files / caches; fail-closed when missing | map, sectors |  |
| `/api/research-desk/notes` | 200 | missing data | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/prospective-evidence` | 200 | missing data | Is prospective evidence stored? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/prospective-readiness-audit` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/reconciled-cvx-operating-history` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/reconciled-net-income-operating-history` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/reconciled-wmt-operating-history` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/relationship-study` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | tickers=AAPL,MSFT&as_of=2026-12-29; ticker_not_reviewed |
| `/api/research-desk/screener` | 200 | missing data | Which observed names pass ready screens? | local research files / caches; fail-closed when missing | scanSection, cached-screener |  |
| `/api/research-desk/sectors` | 200 | live | Who leads each sector versus SPY? | local research files / caches; fail-closed when missing | /api/sectors, map, terrain |  |
| `/api/research-desk/source-coverage` | 200 | fail-closed | Which cached research inputs are present? | local research files / caches; fail-closed when missing |  |  |
| `/api/research-desk/tail-risk-evidence` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | tickers=AAPL,MSFT&as_of=2026-12-29; ticker_not_reviewed |
| `/api/research-desk/valuation-prefill` | 200 | fail-closed | Can the valuation workbook prefill from sources? | local research files / caches; fail-closed when missing |  | /api/research-desk/valuation-prefill?ticker=AAPL |
| `/api/research-desk/watchlist-market-data` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  | tickers=AAPL&as_of=2026-12-29; compact dir unverified |
| `/api/research-desk/weekly-stage` | 200 | fail-closed | Research-desk read for this view. | local research files / caches; fail-closed when missing |  |  |
| `/api/research/dossier/{ticker}` | 200 | fail-closed | What is the institutional research dossier? | local dashboard services |  | /api/research/dossier/AAPL |
| `/api/research/dossier/{ticker}/export` | 500 | broken | Operator dashboard read. | local dashboard services |  | /api/research/dossier/AAPL/export |
| `/api/research/dossier/{ticker}/fundamental-workbook` | 500 | broken | Operator dashboard read. | local dashboard services |  | /api/research/dossier/AAPL/fundamental-workbook |
| `/api/research/dossier/{ticker}/preflight` | 200 | live | Operator dashboard read. | local dashboard services |  | /api/research/dossier/AAPL/preflight |
| `/api/research/pricing/{ticker}` | 200 | fail-closed | What SEC companyfacts pricing model is stored? | SEC companyfacts; needs real EDGAR UA |  | /api/research/pricing/AAPL |
| `/api/research/sharadar-compare/{ticker_a}/{ticker_b}` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  | /api/research/sharadar-compare/AAPL/MSFT |
| `/api/research/sharadar/{ticker}` | 200 | fail-closed | What PIT fundamentals, Form 4, and 13F does Sharadar have? | Sharadar PIT cache; disabled without SHARADAR_API_KEY |  | /api/research/sharadar/AAPL |
| `/api/retest-status` | 200 | stale | Are holdings or scan names retesting? | local dashboard services |  |  |
| `/api/runtime-contract` | 200 | live | What transport and envelope does this runtime use? | local dashboard services |  |  |
| `/api/runtime-identity` | 200 | live | Which git revision is serving? | local dashboard services |  |  |
| `/api/scan-catalog` | 200 | live | Which scan timeframes exist? | local dashboard services |  |  |
| `/api/scan-lifecycle` | 200 | live | Is a scan running? | local dashboard services |  |  |
| `/api/scan/status` | 200 | stale | What did the last scan find? | local dashboard services |  |  |
| `/api/sec/analyze/{ticker}` | 200 | fail-closed | What do SEC filings say about this ticker? | local dashboard services |  | /api/sec/analyze/AAPL |
| `/api/sec/compare` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  | /api/sec/compare?tickers=AAPL%2CMSFT |
| `/api/sec/management-dashboard` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  |  |
| `/api/sectors` | 200 | live | Which sector ETFs beat SPY? | SPDR ETFs vs SPY; 21-session lookback | research-desk/sectors, map, market-terrain, parked sectorsSection |  |
| `/api/settings/profiles` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/settled-lessons` | 200 | live | What paper lessons have settled? | local dashboard services |  |  |
| `/api/status` | 200 | fail-closed | Are Schwab market and account tokens connected? | local dashboard services |  |  |
| `/api/tab-agent/changes` | 200 | live | Tab-agent digest or monitor. | local dashboard services |  |  |
| `/api/tab-agent/digest` | 200 | live | Tab-agent digest or monitor. | local dashboard services |  |  |
| `/api/tab-agent/{tab_id}` | 200 | fail-closed | Tab-agent digest or monitor. | local dashboard services |  | /api/tab-agent/operations |
| `/api/tab-agents` | 200 | live | Tab-agent digest or monitor. | local dashboard services |  |  |
| `/api/tab-agents/monitor` | 200 | live | Tab-agent digest or monitor. | local dashboard services |  |  |
| `/api/theme-stage2` | 200 | live | Operator dashboard read. | local dashboard services | map / sectors Stage 2 counts |  |
| `/api/three-minds-paper` | 200 | live | Operator dashboard read. | local dashboard services |  |  |
| `/api/trades/{trade_id}/preflight` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  | /api/trades/missing-trade/preflight |
| `/api/validation/status` | 200 | missing data | Operator dashboard read. | local dashboard services |  |  |
| `/api/weekly-holdings` | 200 | fail-closed | Operator dashboard read. | local dashboard services |  |  |
| `/os/` | 200 | live | Open TradingBot OS / backtest home. | static HTML |  |  |
| `/sec/analyze/{ticker}` | 200 | fail-closed | SEC HTML view for this ticker. | static HTML |  | /sec/analyze/AAPL |
| `/sec/compare` | 200 | fail-closed | SEC HTML view for this ticker. | static HTML |  | /sec/compare?tickers=AAPL%2CMSFT |
| `/api/oauth/schwab/start` | skip | skip | Redirect into Schwab account OAuth. | Schwab app key | authorize-url | `include_in_schema=False`; needs live Schwab config |
| `/api/oauth/schwab/market/start` | skip | skip | Redirect into Schwab market OAuth. | Schwab market app key | market authorize-url | `include_in_schema=False`; needs live Schwab config |

## Prioritized findings

### Broken

1. `GET /api/book/export` returns HTTP 500 with `auth_error` when broker authorization is missing. Sibling book reads fail closed with HTTP 200.
2. `GET /api/research/dossier/{ticker}/export` and `.../fundamental-workbook` return HTTP 500 with `config_error` when SEC config / UA is missing. Dossier preflight returns 200 warn.
3. `GET /api/oauth/schwab/authorize-url` and market authorize-url return HTTP 503 until Schwab app keys are configured.

### Missing

1. Four-pillar coverage is incomplete on this tree. Capital-flow personality (up-day volume, key-level absorption, short-timeframe personality) has chart volume and scan fields, and no dedicated panel. Insider buying is inside Sharadar / Filing Intel Form 4, both fail-closed or disabled here. Short interest exists only in `core/conviction_paper_facts.py` FINRA helper, not as a dashboard stream. Catalyst tiers 1–4 are not a first-class UI. Business inflection lives in company operating-history / profit-bridge routes that fail closed without reviewed SEC files.
2. 13F is Sharadar-only. Form 4 is Filing Intel parse plus Sharadar. Neither has a free SEC dashboard stream.
3. Earnings calendar fail-closed with `submissions_missing`. PEAD earnings desk has 0 stored dates.
4. CIO evidence defaults under `data/cio_evidence/`, which is absent in this worktree, so many research-desk evidence routes fail closed.
5. EDGAR default constants still say `SchwabTradingBot contact@example.com`. Runtime getters refuse the placeholder and fail closed. The required UA `Sam Thoresen samthoresen1@gmail.com` is not the code default. Filing Intel client default rate is 6 req/s (under the 10 req/s cap).
6. `phase1_progress_signal_gate.json` is absent at `schwab_skill/` root.

### Redundant

1. Map, Sectors, Market Terrain, `/api/sectors`, parked `sectorsSection`, and theme Stage 2 all answer sector-versus-SPY.
2. Today scan, Research Screener, and cached screener overlap.
3. Brief, CIO briefing, and morning note overlap.
4. Quick check, Company, SEC, Sharadar, Pricing, and Filing Intel overlap on ticker diligence.
5. Research Portfolio, cockpit portfolio, and Intel overlap on holdings.
6. Catalyst scorecard and OS journal overlap on catalyst calls.

### Confusing

1. `section=library` opens OS backtest library. Research vault is `section=research-library`.
2. `app.js` `SCREEN_SECTIONS` omits Edge, Drivers, Foundations, Data Sources, Terrain, Valuation, and Today `decisionInboxSection`. Router canonical ids still resolve those research hosts.
3. Eleven GET routes 422 without required query params. The UI must send them; a bare GET looks like missing data.
4. Macro canonical payloads stamp `latest_vintage_non_pit`. That is not a point-in-time reconstruction.
5. Government news on System shows fixtures without Finnhub and labels `source: fixture`.
6. Playwright could not fully authenticate browser API calls with localStorage injection; operators still need the API key / session cookie path.

## A11y

| Screen | Rule | Impact | Nodes |
|---|---|---|---|
| research-portfolio | aria-required-children | critical | 1 |
| research-terrain | color-contrast | serious | 44 |
| diagnostics | aria-allowed-attr | critical | 7 |

Other loaded screens had no serious or critical axe violations in this pass.

*Audit compiled 2026-12-31 from worktree probe evidence. Live 8182 was not measured.*
