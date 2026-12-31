---
source: schwab_skill/webapp/static/modules/router.js, schwab_skill/webapp/static/app.js
created: 2026-06-10
updated: 2026-12-31
tags: [frontend, routing, deep-links, contract]
---

# Frontend Route Contract

> The frozen navigation contract for the dashboard. Any section move or rename
> must keep this contract intact: inbound links from emails, docs, and bookmarks
> must never break.

## Contract

The dashboard is a single HTML page. Visible chrome uses grouped platform
tabs (Home / Ticker / Research Desk / Ideas / Journal / Data / Intel / Lab / System).
The five screen modes (`operations` / `research` / `intel` / `diagnostics` /
`backtest`) stay the visibility engine. Settings merged into System on 2026-07-27; all
old `?screen=settings` links normalize to the System screen via
`SCREEN_ALIASES`. New `?screen=` aliases: `home`, `ideas`, `journal` →
`operations`; `ticker`, `data` → `research`; `lab` → `backtest`. Three URL surfaces exist, each with one job:

| Surface | Job | Owner |
|---------|-----|-------|
| `?screen=<mode>` | Selects the active screen tab. Written via `history.replaceState` by `writeScreenModeToUrl()` in `app.js`. | `applyScreenMode()` / `getScreenModeFromUrl()` |
| `#<elementId>` | Scroll target. Opens ancestor `<details>` and smooth-scrolls. | `handleRouteHash()` in `modules/router.js` |
| `?section=<alias>` | Human-friendly external deep link (emails/docs). Rewritten once to the canonical `#id` via `replaceState`. | `applyQuerySectionDeepLink()` in `modules/router.js` |

Rules:

1. `?section=` aliases are the **stable external surface**. Aliases in
   `SECTION_ALIASES` may be added, never removed or repointed to a different
   feature.
2. Section element `id`s referenced by aliases are stable. If a section moves
   screens, keep the `id`, update `SCREEN_SECTIONS`, and the alias keeps working.
3. If a section is placed inside a collapsed `<details>`, deep links still work:
   the router force-opens ancestor `<details>` before scrolling.
4. Screen inference: a bare `#id` (no `?screen=`) infers its screen via
   `SECTION_TO_SCREEN` and activates that tab.
5. Keyboard shortcuts Ctrl/Cmd+1..4 map to Today / Research / Intel / System
   and must not be reassigned. Ctrl/Cmd+5 opens Backtest. Ctrl/Cmd+6 opens Ticker Hub.

Legacy screen modes (`cockpit`, `system`, `health`, `settings`) normalize to a
top-level tab via `SCREEN_ALIASES` in `app.js` (e.g. `cockpit` → `research`,
`settings` → `diagnostics`).

## Screen map (updated 2026-09-11)

| Order / shortcut | Screen mode | Tab label | Purpose |
|------------------|-------------|-----------|---------|
| 1 | `operations` | Home / Ideas / Journal | CIO briefing, decision inbox, scanner, catalyst scorecard. Grouped chrome labels: Home, Ideas, Journal. |
| 2 | `research` | Ticker / Research Desk / Data | Company file, Brief, Edge, terrain, sources, filings. `?section=sectors` now targets `#researchSectorsSection`. `?section=movers` now targets `#researchScreenerSection`. Parked `#sectorsSection` and `#moversSection` stay in the DOM for hash links. See [[research-desk]]. |
| 3 | `intel` | Ticker (intel) | Position Intelligence: conviction scorecard, GARCH volatility signals, long-call and covered-call tables (`/api/position-intel`) |
| 4 | `diagnostics` | System | Summary + health ribbon; collapsed status/decision/quality panels; settings sections re-homed below (overview, connect, presets, account security) |
| 5 | `backtest` | Lab | OS home and library (`#osHome`, `#osLibrary`), then leaderboard + compact worker + queue + briefing (`#backtestLeaderboard`, `#backtestLiveMonitor`, `#backtestWorkspace`). Edit settings reuses Scan studio indexes/strategies/variables. Optional `?run=<id>` loads a job. `/os` redirects to `?screen=backtest&section=os`. |

Default landing: `operations` (Today).

## Alias table (frozen, from `SECTION_ALIASES`)

| Alias | Canonical id | Screen |
|-------|--------------|--------|
| `scan`, `candidates` | `scanSection` | operations |
| `scanstudio`, `scan-studio` | `scanStudioPanel` | operations |
| `desk`, `operator-desk` | `operatorAgentsSection` | operations |
| `grok`, `grok-review` | `grokReviewSection` | operations |
| `monitor`, `agent-monitor` | `agentMonitorSection` | operations (read-only task, objective, last work, wait and drift) |
| `peadcanary`, `canary`, `pead-canary` | `peadCanarySection` | operations |
| `lessons`, `settled-lessons` | `settledLessonsSection` | operations |
| `scorecard`, `catalyst-scorecard` | `catalystScorecardSection` | operations (read-only catalyst calls; mean excess vs SPY after 24 resolved calls) |
| `retest`, `retest-status` | `retestStatusSection` | operations (read-only retest status for holdings and scan candidates) |
| `pending`, `queue`, `approvals`, `trades` | `pendingSection` | operations |
| `inbox`, `decision-inbox` | `decisionInboxSection` | operations (human decision records; no orders) |
| `workflow` | `workflowPrimary` | operations |
| `operations` | `operationsWorkspaceIntro` | operations |
| `sectors` | `researchSectorsSection` | research (redirected from parked `#sectorsSection`) |
| `brief`, `research-brief` | `researchBriefSection` | research |
| `research-briefs`, `one-page-briefs` | `researchBriefsSection` | research |
| `log-call`, `journal-entry`, `catalyst-journal` | `catalystJournalEntrySection` | research (fast catalyst journal entry; display only) |
| `research-map`, `map` | `researchMapSection` | research (measured sector vs-SPY map) |
| `research-sectors` | `researchSectorsSection` | research |
| `earnings` | `researchEarningsSection` | research |
| `catalysts`, `catalyst-calendar` | `catalystCalendarSection` | research (read-only forward Tier 1/2 catalyst calendar) |
| `impact`, `catalyst-impact` | `catalystImpactSection` | research (read-only filing-cited catalyst revenue impact) |
| `financing` | `researchFinancingSection` | research |
| `company` | `researchCompanySection` | research (`?ticker=` fills the company search and loads that file) |
| `screener` | `researchScreenerSection` | research |
| `flow`, `flow-scan`, `capital-flow`, `capital-flow-scanner` | `capitalFlowScannerSection` | research (read-only Pillar 1 capital-flow universe rank) |
| `pillars`, `four-pillar`, `four-pillar-screen`, `four-pillar-screener`, `4-pillar` | `fourPillarScreenerSection` | research (read-only four-pillar candidate rank; Discord hook disabled by default) |
| `bench-health`, `bench-health-panel` | `benchHealthSection` | research (read-only Ready Bench zones, days-to-trim, and pillar flips) |
| `research-notes` | `researchNotesSection` | research |
| `research-library` | `researchLibrarySection` | research (local vault; `library` stays `#osLibrary`) |
| `following` | `researchFollowingSection` | research |
| `research-guide` | `researchGuideSection` | research (read-only research loop; disk guide includes historical and prospective Edge evidence) |
| `edge`, `research-edge` | `researchEdgeSection` | research (historical discovery dossier and prospective evidence; aliases frozen) |
| `themes`, `theme-stage2` | `themeStage2Section` | research (read-only Stage 2 for each theme and sector ETF) |
| `movers` | `researchScreenerSection` | research (redirected from parked `#moversSection`) |
| `research` | `researchWorkspaceIntro` | research |
| `backtest`, `backtests` | `backtestSection` | backtest |
| `lab` | `backtestSummaryLanding` | backtest |
| `signal-lab`, `signallab` | `signalLabSection` | backtest (research-only Signal Lab; event study, no orders) |
| `os` | `osHome` | backtest |
| `os-library`, `library` | `osLibrary` | backtest |
| `os-journal` | `osJournal` | backtest (Took / Passed catalyst journal) |
| `os-risk` | `osRiskCheck` | backtest (pre-trade risk and overlap check) |
| `os-health` | `osDataHealth` | backtest (Schwab market auth and bar freshness) |
| `os-drift` | `osDrift` | backtest (live / forward edge drift) |
| `three-minds-paper`, `paper` | `threeMindsPaperSection` | backtest (read-only forward paper record for the locked three-minds book) |
| `leaderboard` | `backtestLeaderboard` | backtest |
| `btmonitor`, `backtest-monitor` | `backtestLiveMonitor` | backtest |
| `cockpit` | `cockpitWorkspaceIntro` | research (via alias) |
| `sec`, `seccompare` | `secCompareSection` | research (opens Quick check → Deep) |
| `filings`, `filing-intel` | `filingIntelSection` | research (Quick check, visible without Deep mode) |
| `secdata`, `sec-data` | `secDataSection` | research (Quick check; free EDGAR profile, XBRL, Form 4, 13F) |
| `portfolio` | `portfolioSection` | research |
| `weekly-monitor`, `holdings-monitor` | `weeklyHoldingsSection` | research (read-only 10-week SMA for current holdings) |
| `risk`, `portfoliorisk` | `portfolioPanelRisk` | research (opens Portfolio → Risk sub-tab) |
| `book` | `portfolioPanelBook` | research (opens Portfolio → Book sub-tab) |
| `book-calendar`, `book-tax`, `book-journal` | matching deeplink anchors | research (Book → Calendar / Tax / Journal) |
| `event-risk`, `eventrisk`, `event-probability` | `eventProbabilitySection` | research (opens Quick check → Event risk, see [[event-probability-layer]]) |
| `liquid`, `liquid-positioning`, `positioning` | `liquidPositioningSection` | research (opens Quick check → Liquid positioning, shadow perp funding/OI) |
| `pricing`, `pricing-model`, `companyfacts` | `pricingModelSection` | research (opens Quick check → Pricing model, see [[companyfacts-pricing]]) |
| `sharadar`, `sharadar-bundle`, `pit` | `sharadarBundleSection` | research (opens Quick check → Sharadar Bundle, see [[sharadar-bundle]]) |
| `sharadar-compare`, `bundle-compare` | `sharadarCompareSection` | research (opens Quick check → Deep → Bundle compare, see [[sharadar-bundle]]) |
| `calibration` | `calibrationSection` | diagnostics |
| `bookwidth`, `book-width` | `decisionBookWidth` | diagnostics (Decide lane, inside the decision dashboard) |
| `diagnostics`, `health` | `healthRibbon` | diagnostics |
| `government`, `government-news` | `governmentNewsSection` | diagnostics (Ready lane; keyword-tagged headlines, read-only) |
| `heartbeat`, `job-heartbeat` | `jobHeartbeatSection` | diagnostics (Ready lane; last success and missed windows, read-only) |
| `data-health`, `data-streams`, `datastreams`, `datahealth` | `dataStreamsHealth` | diagnostics (Ready lane; local cache freshness, read-only) |
| `intel`, `positionintel` | `positionIntelSection` | intel |
| `connect`, `onboarding`, `setup` | `onboardingSection` | diagnostics (settings merged) |
| `settings` | `settingsWorkspaceIntro` | diagnostics (settings merged) |
| `ticker`, `ticker-hub`, `hub` | `tickerHubSection` | ticker |

Deprecated intro sections (`*WorkspaceIntro`) remain in the DOM for alias
compatibility; they are hidden. Prefer canonical section ids in new links.

Edge deep links stay `?section=edge` and `?section=research-edge`. Both still
resolve to `#researchEdgeSection`. That tab is not historical-only: it shows the
stored cycle-2 discovery dossier and a separate prospective E1/M1 readiness
view. A stored historical `no_survivor` or cycle-4 diagnostic verdict is
examined evidence, not a holdout and not a promotion. Prospective readiness is
data-readiness, not scored alpha. A stored zero prints `0`. A missing or
malformed count stays Unknown. `UNMEASURED` is not a pass. The local operator
desk may read the stored prospective ledger and historical dossier. The tenant desk returns unavailable historical and prospective gaps and does not read that operator ledger or dossier. Guide
(`?section=research-guide`) remains a read-only loop. The live guide payload is
built in `schwab_skill/webapp/routes/research_desk.py` `research_guide()`, not
in `core/research_desk.py`. Disk guide includes the Edge step and safe existing alias link; live deployment is unverified. See
[[research-desk]] and [[edge-discovery]].

## Section-to-screen source of truth

- `SCREEN_SECTIONS` in `app.js` maps each screen to its section ids.
- `SECTION_TO_SCREEN` is derived from it; never hand-edit a duplicate mapping.
- CSS visibility (`body.ui-screen-*` rules in `styles.css`) must agree with
  `SCREEN_SECTIONS`; a section listed for a screen must be visible on that
  screen.
- Research sub-tab visibility is owned by `modules/researchTabs.js` (`research-tab-hidden`). `#sectorsSection` is on the Sectors tab. Parked sections (`#moversSection`, `#researchAdvancedTools`) stay in the DOM for frozen aliases and are revealed only by `activateResearchTabForSection()`.
- Layout wrappers (`#researchCheckPanel`, `#researchPortfolioPrimary`, `#researchPortfolioSecondary`) hide with their Research tab. `#backtestWorkspace`, `#researchBacktestWrap` and `#backtestSection` live on the Backtest screen. Research grids are one full-width column so hidden siblings cannot leave a vacant second track.

## Related Pages

- [[section-migration-map]] — locked section layout and rollout history
- [[ux-kpi-baseline]] — KPI events keyed to screen views
- [[static-module-layout]] — frontend module map including `router.js`
- [[webapp-dashboard]] — dashboard overview
- [[backtest]] — Backtest tab leaderboard, queue, briefing, and frozen aliases
- [[tradingbot-os]] — OS home and library on the Backtest tab
- [[scan-catalog]] — `?section=scanstudio` Scan studio
- [[operator-desk]] — `?section=desk` operator desk
- [[grok-agent-orchestration]] — `?section=grok` review on Today
- [[event-probability-layer]] — `event-risk` alias target
- [[companyfacts-pricing]] — `pricing` alias target
- [[sharadar-bundle]] — `sharadar` / `pit` / `sharadar-compare` alias targets
- [[research-desk]] — Research Brief, Map, Company file, CIO briefing, and decision inbox
- [[cio-brain-evidence]] — disk evidence for those surfaces
- [[cio-brain-gaps]] — Playwright and live 8182 gaps
- [[edge-discovery]] — `edge` / `research-edge` alias target
- [[theme-baskets]] — `themes` / `theme-stage2` alias target

---

*Last compiled: 2026-12-31*
