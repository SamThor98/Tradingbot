# 39 — Today prospective readiness wave 3

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This report does not score a new return.

## Overlap check

Owned files only:

- `webapp/static/modules/cioBriefing.js`
- `webapp/static/panels/cioBriefing.js`
- `tests/js/cioTodayReadinessWave3.test.mjs` (new)
- this report

Before overwrite, the two existing owned JS files were copied byte-for-byte to `%TEMP%\omega2_today_readiness_wave3_20261229T184010437` and SHA-256 matched:

- `modules/cioBriefing.js` `F150341E4373E4A70249D76E9D3A972D8939937FA6487B1DCBD24A2EE852916F`
- `panels/cioBriefing.js` `081FB8FCB4A5819A9AA7BC5FDD8004E449E121774F8AD86008FAA7F452ADB17A`

Wave 2 Today truth hunks already on those files were kept: missing-vs-zero counts, failed-feed unavailable copy, generation guard, Retry, and payload scan budget. Concurrent dirty work on Research Desk JS, tenant routes, wiki, ledgers, `threeMindsPaper.js`, and `agentMonitor.js` was left untouched. Report 38 appeared during this pass and edited `index.html` / `readability.css`; those files were not edited here. Report 36 was not on disk. Reports 26–35 and 37 were read.

`index.html`, CSS, Research Desk module/panel, routes, scanner, backtest, scoring, exits, quality gates, plugin modes, and `.env` were not edited.

## Implemented

UX-15: Today now shows a compact optional read-only prospective-evidence status and an Edge link. The seven CIO answers stay the primary briefing.

Renderer (`modules/cioBriefing.js`):

- `summarizeCioProspectiveReadiness()` reads the existing `/api/research-desk/prospective-evidence` payload only. It does not invent counts.
- Enrollment counts accept only safe nonnegative integers. Stored `0` prints `0`. Missing, boolean, blank, and malformed values stay Unknown.
- As-of uses `readiness.as_of`, then `provenance.ledger_updated_at`. A missing clock stays Unknown.
- Provisional ledger state and provisional snapshots are labeled unmeasured. Null measurable/matured counts stay Unknown. UNMEASURED is not a pass.
- Tenant gap (`status=unavailable`, `authorization=not_authorized`, or `prospective_scope`) prints Unknown counts and does not show operator ledger numbers.
- A missing/404/old-runtime endpoint prints explicit unavailable copy and no synthetic data.
- `cioBriefingHtml(brief)` stays backward compatible when readiness is omitted. Optional `{ readiness }` adds the compact strip and `/?screen=research&section=edge`.
- The strip is not an eighth CIO question, not a trade instruction, and not a score or promotion verdict.

Panel (`panels/cioBriefing.js`):

- The original five Today feeds still load with the 20s timeout. After those answers paint, the panel requests prospective evidence with an 8s timeout.
- The seven answers do not wait on the secondary source. A slow or failed prospective request leaves loading/success/partial/error based on the five primary feeds.
- Generation guard still drops a late primary paint and a late prospective paint.
- Wave 2 Retry, failed-feed item, and opportunity ticker patch are unchanged. No trade controls were added.

## Verification

From `schwab_skill/`, Cursor Node helper, offline fixtures only:

```powershell
node --test tests/js/cioBriefing.test.mjs tests/js/cioTodayTruthWave2.test.mjs tests/js/cioTodayReadinessWave3.test.mjs tests/js/todayBoot.test.mjs
```

Result: **32 passed, 0 failed**. That is 12 CIO briefing tests, 5 wave-2 panel tests, 11 new wave-3 tests, and 4 Today boot tests.

```powershell
node --test tests/js/cioDeskSwarmAudit.test.mjs
```

Result: **19 passed, 1 failed**. The five CIO swarm tests passed. The failure is the shared Edge chrome assertion that still requires `aria-label="Edge discovery dossier"`. Report 38 changed that label. This pass did not edit `index.html` or that shared test. The same failure was present before this pass started.

Covered wave-3 cases: omitted readiness keeps the seven-answer contract; loaded provisional payload uses as-of and true ledger counts; stored zeros stay zero; malformed counts stay Unknown; missing ledger stays Unknown; tenant gap hides operator counts; old-runtime 404 is unavailable with no synthetic data; untrusted readiness text is escaped; seven answers paint before a slow prospective source returns; failed prospective leaves primary success/partial unchanged; a late prospective response cannot overwrite a newer refresh.

Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor. Reports 26 and 35 recorded 56 stored consensus snapshots, 0 verified receipts, 56 provisional snapshots, and 0 real events. This pass did not re-read the live 8182 process.

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, or promotion.

## Remaining blockers

- Live `https://127.0.0.1:8182/` was not restarted or visually inspected. Source and Node fixtures are the evidence for this pass. **Live UI is not verified.**
- The running process may still serve an older Python route without the wave-2 `readiness` key, or an older JS bundle. Until restart, Today may show enrollment counts with Unknown measurable/matured clocks, or explicit unavailable.
- Research Desk JS still does not render the adapter `readiness` block. Edge remains the full evidence surface.
- UX-22 remains: the opportunity href is patched after first paint.
- Identical in-flight Today GETs can still share one `api.get` request. The generation guard still drops a late paint after a newer refresh starts.
- Shared swarm test `cioDeskSwarmAudit.test.mjs` is stale against report 38 Edge chrome. That is outside this ownership.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure Today readiness: as-of, stored zeros versus Unknown, tenant/unavailable copy, and that the seven answers still appear if prospective evidence is slow or missing. Do not promote.
