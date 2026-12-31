# 63 — Driver studies navigation

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This report does not score a new return.

## Overlap check

Owned files only:

- `webapp/static/modules/researchTabs.js`
- `webapp/static/modules/router.js` (research aliases only)
- `webapp/static/index.html` (Research tab, section shell, CSS link only)
- `tests/js/driverStudiesNavigation.test.mjs` (new)
- this report

Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_driver_studies_navigation_20261230T021820Z` and SHA-256 matched:

- `researchTabs.js` `124B6A9CE970B78C21B51D12C075CACA80655F1ADC575FDF46185146715F1375`
- `router.js` `52D9A076B340755EAA2C1AC5E4E57FB418D83037476F7A1F46C0C1897602E888`
- `index.html` `4314B0FEE210C7351171D41B60FF5F04F91A4CD6A95A34F5E00AB0A5278B5C13`

`index.html` already held concurrent wave-3 dirty hunks (Edge historical/prospective copy and `aria-live="polite"` on desk bodies). Those hunks were kept. Other-agent files `webapp/static/modules/driverStudies.js` and `webapp/static/driverStudies.css` were present and left unread for edit. Concurrent dirty `researchDesk.js` and `readability.css` were left untouched. Trade controls, routes, shared stylesheet, scanner, scoring, backtest, exits, and quality gates were not edited.

## Integration IDs

| Surface | ID |
|---|---|
| Tab key | `drivers` |
| Tab label | Drivers |
| Section | `researchDriverStudiesSection` |
| Body host | `researchDriverStudiesBody` |
| Deep-link aliases | `drivers`, `driver-studies`, `research-drivers`, `research-driver-studies` |
| CSS | `/static/driverStudies.css?v=__APP_VERSION__` immediately after `readability.css` |

## Implemented

Drivers is a first-class Research tab in the Tools rail, immediately after Edge and before Guide. Keyboard semantics reuse the existing research tablist: `role="tab"`, roving `tabindex`, `aria-selected`, and arrow-key movement in `initResearchTabs()`.

`#researchDriverStudiesSection` is a hidden idle desk panel (`research-tab-hidden`, `data-async-state="idle"`) with `aria-label="Driver studies"`, a visually hidden `h2`, and `#researchDriverStudiesBody` `aria-live="polite"`. Idle copy is `Open Drivers to load stored driver studies. Missing files stay missing.` The shell has no trade controls.

`researchTabs.js` maps `drivers` to `researchDriverStudiesSection` and aliases `driver-studies`, `research-drivers`, and `research-driver-studies` onto that tab. Existing 14 research tabs, 12 desk sections, and frozen aliases including `screener`, `edge`, and `research-edge` stay in place.

The CSS file existed before the link was added, so no missing-stylesheet fallback was required.

## Verification

From `schwab_skill/`:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/driverStudiesNavigation.test.mjs tests/js/router.test.mjs tests/js/cioResearchShellWave3.test.mjs
```

Result: **21 passed, 0 failed**.

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/researchDesk.test.mjs tests/js/researchScreener.test.mjs tests/js/cioDeskSwarmAudit.test.mjs
```

Result: **77 passed, 0 failed**.

Focused Node total: **98 passed, 0 failed**. Full `validate_all` and pytest were not run. No live request was made.

Machine-readable output: `validation_artifacts/omega2/63_driver_studies_navigation.json`.

Post-edit owned hashes:

- `researchTabs.js` `F74FE085482727D2EDE6A6BE53A4287D5627E99EFD168CB6075DEA15C1A2ED3B`
- `router.js` `9BE9F128A36236C42C700EA50D6ABE168BED8F9502B2332E4D9DB47E2B233784`
- `index.html` `65DC3848576DAF9931AA6B7DB13EFB07EE023248BA6439B06D5F035ECCA6B949`
- `tests/js/driverStudiesNavigation.test.mjs` `77A382CEE601C477685BB739C6A38DB5320A38D38FA7CFE9E6B67A5B17AB76CF`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, stash, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or visually inspected. Source and Node contract tests are not a deployed UI result.
- Panel load/bind remains with the integration owner. This pass did not edit `researchDesk.js`, `app.js`, or API routes. `app.js` `SCREEN_SECTIONS` still omits `researchDriverStudiesSection`, matching the existing `researchEdgeSection` gap.
- `tests/test_static_router.py` exact-matches `EXPECTED_ALIASES` and `wiki/frontend-route-contract.md` still lists the frozen alias table. Those files were out of scope. Adding the four driver aliases will fail that Python contract until a later owner extends the expected map and wiki table. Aliases may be added; none were removed or repointed.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. The integration owner should bind `#researchDriverStudiesBody`, add `researchDriverStudiesSection` to research screen mapping if cold `?section=driver-studies` must switch screens, and extend the frozen alias contract. After an operator-controlled 8182 restart, open `?screen=research&section=driver-studies` and confirm the Drivers tab, idle/async host, and CSS. Do not promote.
