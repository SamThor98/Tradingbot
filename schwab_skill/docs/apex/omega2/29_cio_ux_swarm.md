# 29 — CIO Brain dashboard red-team coverage and visual readiness

Date: 2026-12-29. Status: **AUDIT / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Dirty files and `stash@{0}: pre-lab-merge-backup` were preserved. This pass created only:

- `tests/js/cioDeskSwarmAudit.test.mjs`
- `docs/apex/omega2/29_cio_ux_swarm.md`

No shared module, route, CSS, HTML, ledger, preregistration, evidence ledger, plugin mode, or `.env` file was edited. Report 27 (`27_prospective_outcome_readiness.md`) and any PIT / issuer-validation work were left untouched. The dashboard at `https://127.0.0.1:8182/` was not restarted or reloaded. No Schwab call, order, paid API, commit, stash, or subagent was used.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This report does not score a new return.

## Scope and method

Read: `AGENTS.md`, `docs/apex/omega2/00_brief.md`, reports 23–26, Research Desk renderers and panel, Today CIO briefing renderer and panel, `index.html` Today/Research shells, `readability.css` editorial desk/CIO rules, `modules/router.js` aliases, `wiki/frontend-route-contract.md`, `wiki/research-desk.md`, local and tenant prospective-evidence routes, and `core/prospective_evidence.py`.

Verification was isolated and synthetic:

- Renderer calls with fixture payloads in Node.
- Source inspection of panel race/retry/error paths.
- CSS/HTML contract reads for labels, live regions, KPI columns, and the 860px Research rail.

No live 8182 visual matrix, screenshot, or browser measurement was taken. Findings below are code-and-renderer evidence, not observed pixels.

## Verified behavior (locked by passing tests)

These contracts currently hold on disk:

| Surface | Verified contract |
|---|---|
| Today CIO | Seven questions render. Missing scan/portfolio/quote clocks stay Unknown. Plugin LIVE is quoted as `regime_v2_only`. Stored `signals_found: 0` prints `0`. Untrusted tickers are escaped. Health-deep cache stale is not treated as a stale quote clock. |
| Today shell | `#cioBriefingSection` has `aria-label="CIO briefing"`. `#cioBriefingBody` is `aria-live="polite"`. The panel loads five summary feeds and marks `data-state="partial"` when any feed fails. A failed-feed item is prepended. |
| Prospective Edge | Missing ledger counts print **Unknown**. Stored zeros print **0**. Malformed counts (`true`, `-1`, `1.5`, `"0"`) print Unknown. Capture authorization is labeled as not proof a collector is running. Three artifact clocks print independently; a missing audit clock prints Unknown. UNMEASURED is not a pass. Primary endpoint and confidence stay hidden. Field reasons are escaped. |
| Partial Edge load | `edgeDeskResult` keeps the surviving source, escapes the failed source error, and offers Retry. Dual failure is `error`. Dual success omits Retry. |
| Edge race | `refreshEdgeDesk` increments `_edgeDeskGen` and drops a late response. Both `/api/research-desk/edge` and `/api/research-desk/prospective-evidence` are requested with a 60s timeout. |
| Desk formatters | `fmtMaybePct` / `fmtMaybeCount` keep null/blank as `—` and keep stored `0`. Unavailable screener counts stay `—` even if a count is present. |
| Cache | Missing last-success and age print Unknown. Stale, refresh-in-progress, and escaped `last_error` print. |
| XSS on renderers | Brief, screener, map, following, company, cache, loading, CIO HTML, prospective HTML, and `edgeDeskResult` escape `<img …>` payloads. |
| Loading | `deskLoadingHtml` sets `aria-busy="true"` and `aria-live="polite"`. Desk panel elapsed copy appears after 8s. Company chart uses a generation guard. |
| Routes / labels | `?section=edge` and `research-edge` resolve to `#researchEdgeSection`. Company search has a visible `Company` label and `role="search"`. Brief/Map/Edge sections have `aria-label`s. |
| CSS contracts on disk | Desk KPIs are 4 columns, then 2 columns at `max-width: 860px`. CIO list uses `auto-fit` `minmax(16rem, 1fr)`. Financials use `.research-desk-table-wrap { overflow-x: auto }`. Editorial `:focus-visible` restores a 2px outline. At 860px the Research rail wraps. |

Command:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/cioDeskSwarmAudit.test.mjs tests/js/researchDesk.test.mjs tests/js/cioBriefing.test.mjs
```

Result: **54 passed, 0 failed**. That includes 20 new swarm tests plus the existing Research Desk and CIO briefing suites. Ruff was not applicable: this pass wrote no Python.

## Open defects

Each item was reproduced from current source or a synthetic renderer call. None of these is locked as passing expected behavior.

### UX-01 — P1 — Missing book value prints `$0`

**Location:** `webapp/static/modules/cioBriefing.js` `money()` lines 18–22; portfolio answer lines 160–167.

**Repro:** `buildCioBriefing({ portfolio: { positions_count: 2, total_market_value: null, provenance: { as_of: "2026-12-29T17:00:00Z", fetched_at: "2026-12-29T17:00:00Z" } } })`

**Observed:** `2 positions. Book value $0. As-of 2026-12-29T17:00:00Z.`

**Why it matters:** `Number(null) === 0`, so a missing mark looks like an empty book. The positions-null path already says coverage is Unknown; a loaded count with a missing value does not.

### UX-02 — P1 — Null `signals_count` prints `0`; empty string also prints `0`

**Location:** `webapp/static/modules/cioBriefing.js` `count()` lines 13–16; `signals` selection line 102.

**Repro:** `{ last_scan: { at: "2026-12-29T14:47:00Z", signals_count: null } }` or `signals_found: ""`.

**Observed:** `Qualified names: 0.` A true stored `signals_found: 0` also prints `0`, which is correct. `signals_found: null` currently falls through `??` to a missing `signals_count` and prints Unknown, so the bug is field-shape dependent.

### UX-03 — P1 — Failed Today feeds still answer as empty books

**Location:** `webapp/static/panels/cioBriefing.js` lines 23–28.

**Observed source:** a failed `/api/pending-trades` call becomes `pending: []`. `buildCioBriefing` then answers `No pending approvals are stored.` The same substitution turns a failed portfolio call into `Portfolio coverage is Unknown` and a failed scan into `Last scan time is Unknown`. The prepended “Which briefing feeds failed?” item helps, but the later answers still look like measured emptiness.

**Missing consumer states:** no Retry control on the CIO card; `refreshBtn` is the only re-entry (`bootCioBriefing` lines 66–68).

### UX-04 — P1 — Today CIO refresh has no generation guard

**Location:** `webapp/static/panels/cioBriefing.js` `refreshCioBriefing()` lines 12–47.

**Observed source:** overlapping boot + Refresh clicks can finish out of order. The later DOM write wins even if it is the older request. Edge desk and company chart already drop stale generations; Today CIO does not.

### UX-05 — P1 — Research desk error HTML is not escaped

**Location:** `webapp/static/panels/researchDesk.js` `loadInto()` lines 74–77.

**Observed source:** `body.innerHTML = \`<p class="muted">${out.user_message || out.error || "Request failed."}</p>\``. Other panels (`cockpit.js`, `backtestHub.js`, `tabAgents.js`) pass the same class of message through `htmlText` / `escapeHtml`. `api.js` can surface raw server `msg` as `user_message`.

### UX-06 — P1 — Company chart empty-state interpolates the ticker raw

**Location:** `webapp/static/panels/researchDesk.js` line 131.

**Observed source:** ``No chart data available for ${requested}.`` `requested` is uppercased user/URL input, not passed through `htmlText`.

### UX-07 — P1 — Filing `sec_url` is escaped but not scheme-checked

**Location:** `webapp/static/modules/researchDesk.js` `companyHtml()` line 323; same pattern in `financingHtml()` line 379. `format.js` already exports `safeHttpUrl()`.

**Repro:** `companyHtml({ ticker: "AAA", found: true, filing: { events: [{ sec_url: "javascript:alert(1)", summary: "s" }] } })`

**Observed:** rendered HTML contains `href="javascript:alert(1)"`.

### UX-08 — P1 — Non-Edge desk loads can apply a stale response

**Location:** `webapp/static/panels/researchDesk.js` `loadInto()` lines 54–91. Used by Brief, Map, Sectors, Screener, Company, Earnings, Financing, Notes, Library, Following, Guide.

**Observed source:** no generation token. A slow Brief response can overwrite a newer Brief refresh. SSE `refreshResearchDeskStreams()` can overlap a tab click. Edge is the exception (`_edgeDeskGen`).

### UX-09 — P2 — Stale-scan copy hardcodes 3600s

**Location:** `webapp/static/modules/cioBriefing.js` line 153.

**Repro:** scan provenance `stale_after_sec: 120` with an old `as_of`.

**Observed:** `Scan freshness budget 120s. Scan is older than the 3600s freshness budget.`

### UX-10 — P2 — Earnings `reported: null` prints `no`

**Location:** `webapp/static/modules/researchDesk.js` `earningsHtml()` line 353.

**Repro:** `{ ticker: "AAA", earnings_date: "2026-01-01", reported: null, estimate: null, actual: null }`

**Observed:** Reported cell is `no`. Missing is not distinguished from a stored false.

### UX-11 — P2 — Map draws a 50% bar when vs-SPY is missing

**Location:** `webapp/static/modules/researchDesk.js` `mapHtml()` line 447.

**Repro:** `{ rows: [{ etf: "XLK", name: "Tech", vs_spy: null }] }`

**Observed:** bar `width:50%` beside a printed `—`. The bar implies a measured mid-scale return.

### UX-12 — P2 — Non-numeric KPI price prints `$NaN`

**Location:** `webapp/static/modules/researchDesk.js` `kpiStripHtml()` lines 110–113.

**Repro:** `{ label: "Last close", value: "abc", unit: "price" }`

**Observed:** `$NaN`. `fmtMaybeUsd` already rejects non-finite values; this branch does not.

### UX-13 — P2 — Boolean counts coerce to 1

**Location:** `fmtMaybeCount()` lines 70–74; CIO `count()`; `edgeHtml` coverage; screener available counts.

**Repro:** `fmtMaybeCount(true)` → `"1"`. Prospective `evidenceCount()` already rejects non-integers; the older desk/CIO counters do not.

### UX-14 — P2 — Prospective timestamps have no age or latency

**Location:** `prospectiveHtml()` lines 655–656; payload clocks from `core/prospective_evidence.py` lines 139–145.

**Observed:** last capture, ledger update, and audit print as raw ISO or Unknown. There is no age, stale flag, or request latency. `capture_report_available` is loaded and not shown. Brief/Map show cache age; Edge prospective does not.

### UX-15 — P2 — Today CIO does not surface prospective evidence readiness

**Location:** `buildCioBriefing()` items lines 148–232. Seven questions cover scan, book, quotes, pending, and plugin LIVE. They do not mention Edge, receipt verification, or UNMEASURED prospective status. Report 26 put that evidence on Research → Edge only.

### UX-16 — P2 — Edge labels still describe only the historical dossier

**Locations:**

- `index.html` line 1079: rail hint `Stored discovery dossier`
- `index.html` line 1178: `aria-label="Edge discovery dossier"`
- `index.html` line 1180: idle copy `Open Edge to read the stored discovery dossier`
- `wiki/frontend-route-contract.md` line 86: alias note still says stored edge-discovery dossier
- `webapp/routes/research_desk.py` guide steps lines 933–968: no Edge / prospective step

Report 26 made prospective evidence the first Edge block. The chrome still names only the historical dossier.

### UX-17 — P2 — Research desk bodies lack a live region

**Location:** `index.html` `#researchBriefBody` line 1098 and sibling `*Body` nodes through `#researchGuideBody` line 1185. None set `aria-live`. Loading skeletons inside those bodies do set `aria-live="polite"`, but the idle/error/success host does not. Today CIO and decision inbox hosts already have `aria-live="polite"`.

### UX-18 — P2 — Map rows and most desk tables lack a small-screen wrap

**Locations:**

- `readability.css` `.research-desk-map-row` lines 12174–12180: four columns `minmax(8rem, 1.2fr) minmax(6rem, 2fr) 5rem minmax(8rem, 1.4fr)`. The 860px block (lines 12249–12284) restyles KPIs, file grid, and rail, and does not restyle map rows.
- `.research-desk-table` lines 12055–12065: `width: 100%` with no overflow wrap. Only financials use `.research-desk-table-wrap`.
- Hypothesis and book-diagnosis tables in `edgeHtml()` are unwrapped.

This is a CSS contract gap. It was not remeasured on a 390px 8182 viewport in this pass.

### UX-19 — P2 — Brief renderer ignores payload provenance

**Location:** `core/research_desk.py` brief payload includes `provenance.as_of` / `stale` around lines 491–497. `briefHtml()` lines 126–159 prints `cacheStatusHtml` and source gaps, not `payload.provenance`. If cache metadata is absent, last success can print Unknown even when provenance carried an as-of.

### UX-20 — P2 — Tenant prospective route reads the shared skill-dir ledger

**Location:** `webapp/routes/tenant_research_desk.py` lines 592–597.

**Observed source:** JWT is required, then `load_prospective_evidence(SKILL_DIR)` reads the same local `research/out/prospective` artifacts as the operator desk. Tenant filing/inbox paths already isolate or empty local stores. This is a source-scope gap for SaaS consumers of the Edge tab.

### UX-21 — P3 — Edge refresh always replaces prior content with a skeleton

**Location:** `refreshEdgeDesk()` lines 236–237. `loadInto()` keeps prior content and shows “Refreshing measured rows…”. Edge always writes `deskLoadingHtml`, so a retry blanks the surviving source until both requests settle.

### UX-22 — P3 — CIO opportunity link is patched after first paint

**Location:** `modules/cioBriefing.js` lines 188–189 emit `/?screen=research&section=company` without `ticker`. `panels/cioBriefing.js` lines 54–59 then rewrite the href. A consumer that reads the first HTML miss the ticker query until the panel patch runs.

## Common consumer states

| State | Today CIO | Research desk lists | Edge evidence |
|---|---|---|---|
| Loading | Initial HTML copy; `aria-busy` during fetch | Skeleton + elapsed seconds | Skeleton “Refreshing historical and prospective evidence.” |
| Empty | Unknown / “No pending…” copy | Muted empty sentences | Missing dossier / empty enrollment copy |
| Partial | `data-state=partial` + failed-feed item; later answers can still look empty (UX-03) | One `loadInto` path; no multi-source partial except Edge | Independent sources + Retry |
| Stale | Scan/quote clocks in answers | Cache age / stale cache line | Raw timestamps only (UX-14) |
| Error | Failed-feed item; no Retry button | Retry button; unescaped message (UX-05) | Escaped failure + Retry |
| Success | Seven answers | Rendered tables/KPIs | Prospective then historical |

## Prioritized implementation map

Do these in order. Each step is a later code change; this pass did not apply them.

1. **Fail closed on missing CIO numbers.** Make `count()` / `money()` reject null, blank, boolean, and non-finite values. Print Unknown, never `$0` or `0`, unless the payload stored a real zero. Files: `modules/cioBriefing.js`.
2. **Keep failed Today feeds out of the seven answers.** Pass a feed-status object into `buildCioBriefing`. If pending/portfolio/scan failed, those answers must say the feed failed. Add a Retry button on `#cioBriefingSection`. Add a generation guard like `_edgeDeskGen`. File: `panels/cioBriefing.js` plus the renderer.
3. **Escape and scheme-check desk HTML.** Wrap `loadInto` errors and chart empty-state ticker in `htmlText`. Route `sec_url` through `safeHttpUrl`. Files: `panels/researchDesk.js`, `modules/researchDesk.js`.
4. **Give every desk load a generation guard.** Copy the Edge/company-chart pattern into `loadInto`. File: `panels/researchDesk.js`.
5. **Stop missing-as-zero / missing-as-false on desk tables.** Earnings `reported`, map bar width, KPI `$NaN`, boolean counts. File: `modules/researchDesk.js`.
6. **Show prospective freshness.** Print age or Unknown beside last capture / ledger / audit. Surface `capture_report_available`. Do not invent a running-collector state. File: `modules/researchDesk.js`.
7. **Align Edge chrome with the dual-source tab.** Update rail hint, `aria-label`, idle copy, guide step, and route-contract note so prospective evidence is named. Files: `index.html`, guide route, wiki contract. Keep aliases frozen.
8. **Make Research bodies announce updates.** Add `aria-live="polite"` on desk `*Body` hosts. File: `index.html`.
9. **Small-screen Edge/Map/tables.** Collapse `.research-desk-map-row` at 860px; wrap remaining `.research-desk-table` nodes in overflow containers. File: `readability.css`. Remeasure later on `https://127.0.0.1:8182/` at 390 and 1440. Do not use port 8000.
10. **Put evidence readiness on Today only after 1–2.** A CIO question or Edge deep link can quote stored Unknown/UNMEASURED counts. It must not score outcomes or promotion.
11. **Tenant Edge source.** Serve tenant prospective evidence from a tenant-safe empty/gap payload, or document that the ledger is operator-global. File: `tenant_research_desk.py`.
12. **Keep Edge refresh from blanking a surviving source.** Reuse the list-view “refreshing” pattern. File: `panels/researchDesk.js`.

Protected UI (`app.js`, `threeMindsPaper.js`, `agentMonitor.js`) stays out of this map.

## Evidence commands and artifacts

Worktree at start of writing: branch `dot/cio-evidence-readiness-20261229`; `stash@{0}` still `pre-lab-merge-backup`. Owned files were absent before create. Report 27 already existed and was not edited.

Synthetic probes used Cursor’s Node helper, `node.exe --input-type=module`, importing the current disk renderers. Observed strings are quoted in UX-01, UX-02, UX-07, UX-09, UX-10, UX-11, UX-12, and UX-13.

No `validation_artifacts/omega2/` file was written, because this assignment owned only the two paths above.

## Limitations

- Live 8182 Python identity, CSS/JS cache, and visual layout were not inspected. Report 19 already recorded that static files can be current while Python routes stay on the old process.
- No screenshot, Playwright pass, or 390px overflow measurement was taken. UX-18 is a CSS read, not a pixel result.
- Panel race defects are source-proven, not timed in a browser.
- XSS items UX-05 and UX-06 are source-proven; they were not executed against a live error payload.
- Tenant isolation (UX-20) was read from the route, not exercised with two tenants.
- Stored prospective counts quoted in report 26 (56 snapshots, 0 verified receipts, 0 events) were not re-read from the ledger in this pass.
- Plugin LIVE, promotion floors, locked preregistration, and the prospective evidence ledger were not modified. This audit is not promotion evidence.

## Required next action

Keep the new tests green. Implement UX-01 through UX-08 before any visual-complete claim. After an operator-controlled 8182 restart, remeasure Today CIO and Research Edge on disk identity, including missing-vs-zero, partial Edge failure, and 390px Map/Edge tables. Do not promote. `plugin_live` stays `regime_v2_only`.
