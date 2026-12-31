# Wave 6 de-duplication manifest

This file records every redundancy named in `docs/platform/feature_map.md`. No user data was deleted. No backing API routes were deleted. Features Sam may still value stay in the product; overlapping surfaces are hidden or redirected only when the frozen route contract already allowed it.

Ledger quote from `schwab_skill/signal_edge_ledger.json` (`updated` 2026-10-08): `plugin_live` is `regime_v2_only`. This pass does not invent profit-factor numbers.

## Applied hide / redirect

| Redundancy | Kept | Redirected / hidden | User data deleted |
|---|---|---|---|
| Parked classic `sectorsSection` vs Research Sectors | `researchSectorsSection` | `?section=sectors` and hash alias land on `researchSectorsSection`. Parked panel stays in the DOM for frozen deep links. | No |
| Parked `moversSection` vs Research Screener | `researchScreenerSection` | `?section=movers` lands on `researchScreenerSection`. Parked panel stays in the DOM. | No |
| `/api/sectors` vs Research Map / Sectors | Research Map and Sectors screens | API route kept. No UI deletion. | No |
| Duplicate Ticker tabs after grouped nav | Grouped **Ticker** tab opens Ticker Hub (`?screen=ticker`) | Extra ungrouped Ticker tab removed from the tablist. Company file remains a Ticker-group destination. | No |
| Two ticker search forms in the top bar | `platformTickerSearch` / `platformTickerInput` open the hub | `navTickerSearchForm` kept in the DOM (hidden) so existing hub search wiring and tests still resolve. | No |

## Kept both, because they answer different jobs

| Redundancy | Why both stay | Decision |
|---|---|---|
| Map, Sectors, Market Terrain, theme Stage 2 | Map is ETF vs SPY, Sectors is leadership, Terrain is macro context, Theme Stage 2 is a Stage 2 basket view. | Keep all four. Sam can later pick a default landing. |
| Today scan vs Research Screener vs cached screener | Scan is the live funnel. Screener is ready-screen counts. Cached screener is a stored snapshot. | Keep all. |
| Brief vs CIO briefing vs morning note | CIO briefing is the morning read, Brief is the measured desk brief, morning note is a third narrative. | Keep all. Needs Sam if one should become the default. |
| Quick check, Company, SEC, Sharadar, Pricing, Filing Intel | Each is a different diligence tool: Stage 2 check, company file, filing compare, paid PIT bundle, companyfacts pricing, filing events. Ticker Hub is now the single ticker entry; these remain specialist desks. | Keep all. |
| Research Portfolio, cockpit portfolio, Intel | Portfolio is book triage, cockpit is market context, Intel is conviction / vol / options. | Keep all. |
| Catalyst scorecard vs OS journal | Scorecard measures resolved calls vs SPY. Journal records Took / Passed before the outcome. | Keep both. |

## Confirmations

- No journal, watchlist, bench, filing, or book rows were deleted.
- No `/api/*` routes were removed.
- Frozen aliases were not repointed. New aliases only: `synapses`, `refresh-status`, `platform-refresh`.
- `section=library` still opens the OS library. Research vault remains `research-library`.

## Decisions for Sam

1. Should morning note be folded into CIO briefing, or stay as a separate Today narrative?
2. Should Today scan or Research Screener be the default Ideas landing?
3. Should Quick check remain a Research tab now that Ticker Hub is the single ticker entry?
4. Should cockpit portfolio stay visible beside Research Portfolio?
5. Should Market Terrain stay a Research tab, or become a Map sub-view?
