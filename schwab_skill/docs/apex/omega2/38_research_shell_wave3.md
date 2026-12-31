# 38 — Research shell wave 3

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This report does not score a new return.

## Overlap check

Owned files only:

- `webapp/static/index.html`
- `webapp/static/readability.css`
- `tests/js/cioResearchShellWave3.test.mjs` (new)
- this report

Before overwrite, the two existing owned files were copied byte-for-byte to `%TEMP%\omega2_research_shell_wave3_20261230T003934Z_1b2b0b92` and SHA-256 matched:

- `index.html` `8DC281574F537EDA6C4595CE40994EF1FEC99EFEE57D4FDA4FEC02B3F6CA688F`
- `readability.css` `514ABA82050280D3C59EFDE7BD4BC61F8BF70B4B213B28E130DCADDD20E29534`

Those two files were clean at the start of this pass. Concurrent dirty hunks on Research Desk JS, CIO Today JS, tenant routes, wiki, ledgers, `threeMindsPaper.js`, and `agentMonitor.js` were left untouched. Shared tests, including `tests/js/cioDeskSwarmAudit.test.mjs`, were not edited. Report 36 was not on disk. Reports 26–35 and 37 were read and left unchanged.

## Implemented

Report 29 items UX-16, UX-17, and UX-18, limited to the Today/Research read-only shell.

| ID | Fix |
|---|---|
| UX-16 | Edge rail hint is now `Historical dossier and prospective evidence`. `#researchEdgeSection` `aria-label` and visually hidden `h2` are `Historical discovery dossier and prospective evidence`. Idle copy is `Open Edge to read the historical discovery dossier and prospective evidence. Missing files stay missing.` Route aliases `edge` and `research-edge` still resolve to `#researchEdgeSection`. |
| UX-17 | Read-only Research desk output bodies now set `aria-live="polite"`: Brief, Map, Sectors, Earnings, Financing, Company, Screener, Notes list, Library list, Following, Edge, Guide. Today `#cioBriefingBody` already had `aria-live="polite"` and was left in place. |
| Headings / focus | Existing Research `h2` headings were kept. Edge heading text now names both evidence sources. Scoped `:focus-visible` outlines were added for Research rail tabs, map rows, tickers, desk panel controls, company search, and Today CIO briefing. Existing editorial colors and 2px outline contract were reused. |
| UX-18 | At `max-width: 860px`, `.research-desk-map-row` collapses to `minmax(0, 1fr)`. Desk panels, desk `*Body` hosts, map, and `.research-desk-table-wrap` use `max-width: 100%` and `overflow-x: auto`. Unwrapped `.research-desk-table` nodes inside a desk panel use `width: max-content; min-width: 100%` so wide tables scroll inside the panel. Desktop four-column map rows, four-column KPIs, and the 860px rail wrap are unchanged. |

No trading interaction was added. Notes and Library forms were not changed. Panel JS, renderer JS, router, wiki, guide route, scanner, scoring, exits, and quality gates were not edited.

## Verification

From `schwab_skill/`:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/cioResearchShellWave3.test.mjs
```

Result: **8 passed, 0 failed**.

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/cioResearchShellWave3.test.mjs tests/js/cioDeskSwarmAudit.test.mjs tests/js/researchDesk.test.mjs tests/js/cioBriefing.test.mjs tests/js/cioTodayTruthWave2.test.mjs tests/js/router.test.mjs
```

Result: **91 passed, 1 failed**. The failure is the shared red-team assertion in `tests/js/cioDeskSwarmAudit.test.mjs`:

`Edge aliases, tab, and idle copy stay wired to the stored dossier section`

That test still requires `aria-label="Edge discovery dossier"`. This pass changed that label on purpose and did not edit the shared test. The additive wave-3 file locks the new historical-and-prospective chrome. The swarm CSS contract test still passed, including the desktop four-column map-row rule.

```powershell
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_tabs_contract.py tests/test_static_router.py
```

Result: **18 passed**.

Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Post-edit owned hashes:

- `index.html` `4314B0FEE210C7351171D41B60FF5F04F91A4CD6A95A34F5E00AB0A5278B5C13`
- `readability.css` `3B7F95495F5247C278BF82C06DAB4BFF96E29143BB60299EAA9C189DE80704F8`
- `tests/js/cioResearchShellWave3.test.mjs` `F84AC1604FFB9FBACCAA7F783041B260AF9F51A8771559586574B021F35DB729`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, stash, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or visually inspected. Source and Node contract tests are not a deployed UI result.
- No screenshot or 390px pixel measurement was taken. UX-18 is locked as a CSS/static contract: desktop four-column map mins exceed 390px, and the 860px query collapses those rows. Overflow on a real 390px viewport remains unverified.
- UX-16 leftovers outside this ownership remain: `wiki/frontend-route-contract.md` still describes a stored edge-discovery dossier, and the Research guide route still has no Edge / prospective step.
- Shared `cioDeskSwarmAudit.test.mjs` still asserts the pre-wave-3 Edge `aria-label`. That file was not edited.
- Notes and Library still contain write forms. Only their read-only output bodies received `aria-live="polite"`.
- Renderer-produced tables were not wrapped in new HTML containers, because panel/renderer JS was out of scope. Overflow is CSS-scoped to the desk panel and body hosts.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. A later shared-test owner may update the swarm Edge label assertion. After an operator-controlled 8182 restart, remeasure Research Edge chrome, desk live regions, and 390px Map/Edge tables on disk identity. Do not promote.
