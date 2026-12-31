# 58 — CIO Brain reference + live visual audit

Date: 2026-12-29, Central time. Branch: dot/cio-evidence-readiness-20261229. Status: reference audit and local visual implementation complete; integrated offline verification passed. Live deployment not verified. No order, execution, gate, plugin, paid-data or scheduler changes.

## What was actually observed

Inspected the existing authorized CIO Brain browser workspace at https://ciobrain.ai/ on 2026-12-29. Used actual rendered screens and accessibility structure, not scraped source, design assets, or copied proprietary datasets. A global-catalog preview is visible; paid global file details were not accessed. The relevant original product workflow is a research question → latest measured finding → source/coverage → company evidence → decision review. Adopt the information architecture and visual principles, not branding, copyrighted appearance, raw data or unsupported metrics.

Compared live local Research and Today at approximately 1910×850. The earlier offline pass did not exercise full anchor scroll or sufficiently long real content. Observed defects: (1) Research's sticky full-width ticker search overlaid page headings and metric labels after navigating an anchor; (2) Today laid out six narrow columns, long trust text stretched the row, and the seventh question was isolated with enormous wasted space; (3) raw ISO strings were wrapped through words/lines; (4) dense flat hierarchy, near-identical card/text sizes and large repeated top controls made it hard to distinguish finding from detail; (5) some relative-return numbers were labeled as percent instead of percentage points. The live dashboard can still reflect older code because no restart is authorized. Do not treat local synthetic validation as proof of the live deploy.

## Reference pages, design intent and honest local mapping

| Observed reference | Best local equivalent | Improve now / data qualification |
|---|---|---|
| Daily brief: large editorial headline, as-of/update, four concise measures, subsector insights, decisions, unusual residual moves, next reports | Today + Research > Brief | Measured lead and four KPIs, readable source clocks, segregate decision/provenance; holdings/scan/local ETF snapshots only; residual and next-calendar coverage not presumed |
| Company desk: ticker, identity, close/date, response metrics, one reviewed finding, economic mechanism, next evidence, sources, related exposure | Research > Company | Stronger header and source-backed finding, clock and source links; cannot invent analyst interpretation, mechanism, matched peers or future catalyst |
| Sectors: ranked subsector moves/spread, actual coverage, earnings/filings, leading/lagging names | Research > Sectors + Map | Ranked measured ETF relative movements and source/as-of; constituent/subsector dispersion unavailable unless verified; pp not % |
| Earnings: result versus expectations versus subsequent relative response, horizon/coverage, reviewed vs retrieved timing | Research > Earnings | Separate stored prints and close-to-close response; verified pre-release vintage, sector or SPY response are separate missing inputs |
| Financing: amount and instrument, common/concession versus offer, confirmed funding, postpricing response, official evidence | Research > Financing / Filing Intelligence | Show observed filing amounts, distinguish actual from unknown terms and do not infer cash receipt or completion |
| Screener: readable condition/preset cards and live result counts, explicit universe/date | Research > Screener | Use existing local scan results, preset filters and measured counts only, avoid conflating screen with live signal |
| Relationships: raw, residual and down-market correlation with matched coverage | Company peers and portfolio risk | Same-sector tags are not measured correlations, absent matrix must be labelled rather than fabricated |
| Macro: matched rates/credit/factor movements and economic exposure questions | Market context / Intel | No new provider/API calls; cross-asset sensitivities require aligned source clocks and sufficient data |
| Event/tail risk: filing tape, upcoming earnings and trading capacity, gaps/shocks | Filing Intelligence and Research earnings, health | Truthful event date/filing source; event-risk and capacity not inferred from missing fields |
| Signal evidence: actual next-open outcomes, coverage, weak/no effect and sample windows | Research > Edge | Existing no credible alpha/no survivor, 2020–26 already examined, prospective UNMEASURED; no promotion claim |
| Data status: collection receipts, partial coverage, failure detail, dated sources | Today provenance/health + System | Distinguish quote/scan/cache/filing clocks; source gap badge and explicit evidence path |
| Global catalog: jurisdiction/sector filters, file coverage, paid detail | Not present as verified local coverage | Do not fake global research or import paid results |
| Guide: task-based map, routes and explanations | Research > Guide | Preserve measured route contract and link to real features; no dead-end aspirational links |

## Visual system

Maintain Old Logan's identity and actual application routes. Borrow principles: restrained neutral dark surface within research and the existing light theme; semantic colors only for meaning, one accent; editorial hierarchy with responsive large lead, distinct page/section/labels, aligned tabular numerals; card spacing and predictable rule lines; content-fit columns with no enormous stretch; compact KPI cards and progressive details; clear source status. Ensure no sticky overlays at anchor targets, no truncated input/select labels, strong contrast and visible focus, responsive 390/768/1024/1440/1910 widths, readable clocks without suppressing original ISO provenance. Controls preserve current IDs, keyboard navigation, deep-links and read-only guardrails. No copying reference brand, data, or assets.

## Acceptance

- Actual markup plus offline browser regression with realistic long strings and anchor scroll at five widths, dark/light, wider and narrower layout.
- Unit tests: stored zero vs missing, failed feed, quote freshness vs stale cache, exact safe company link, UTC formatting with exact raw timestamp retained, correct unit labels.
- No change to order-entry/trading callbacks, broker, ledger or gate files. Keep code local/uncommitted until authorized.
- Deployment acceptance remains separate: verify running asset hashes and screenshots against actual screens after operator-approved deployment, without causing paid calls or ordering. A green offline run does not establish live visual parity or profitability.

## Verified implementation outcome, 19:44 CT

- Today: editorial briefing header with four real measured status cards, 3+2+2 evidence-grid at wide viewports, all seven answers and intake statuses retained, readable UTC clocks with exact original source ISO in time datetime/title. Evidence status remains an internal safe route; failed/missing sources do not become measured zero.
- Research: removed sticky search overlay, repaired rail/anchor offsets and responsive content-fit sizing, corrected relative-return percentage-point labels (including tests), added clear status chips and hierarchy in Brief, Company, Map, Sectors, Earnings, Financing, Screener, Following, Notes, and Library. Actual cached evidence/clock, source URL restrictions, mutually distinct null and zero, and data/coverage limitations preserved. Company requests guard stale responses across ticker changes.
- Shared CSS remains scoped to Today/Research and honors light/dark settings. Long status tokens verified on a single line at 390px. Source gaps shown explicitly, not padded with fabricated analytic features.
- Final integrated offline Node suite 397 tests passed, none failed. Persistent headless Chromium regression 20 surface/theme/viewport variants (Today and Research, dark and light, 390/768/1024/1440/1910), seven actual Research renderers with synthetic data; zero measured page/card overflow, heading/rail overlap, or sampled contrast defects. 220 representative text/background contrast samples passed. Actual instant anchor geometry measured. This is not exhaustive accessibility compliance or live-deployment acceptance.
- Full docs governance 0 errors, 27 pre-existing backup warnings. Diff whitespace check passed. Six protected hashes match report57, original branch and stash@{0} pre-lab-merge-backup intact. No commit of this multi-session dirty checkout, no restart/Schwab trading calls, execution, mode or ledger changes. Separate Filing Intelligence PR is isolated and independent.

Live proof remains to be done after an operator-approved deployment, using the exact same real views and read-only evidence controls. The current alpha decision is independently documented outside the repository (no deployment candidate).
