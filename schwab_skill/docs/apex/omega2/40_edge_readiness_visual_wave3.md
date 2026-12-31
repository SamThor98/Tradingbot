# 40 — Edge readiness visual wave 3

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / UNMEASURED / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This report does not score a new return.

## Overlap check

Owned files only:

- `webapp/static/modules/researchDesk.js`
- `webapp/static/panels/researchDesk.js` (inspected; not edited)
- `tests/js/cioEvidenceReadinessWave3.test.mjs` (new)
- this report

Before overwrite, the two existing owned JS files were copied byte-for-byte to `%TEMP%\omega2_wave3_edge_readiness_20261229T184017Z_bfd37d99` and SHA-256 matched:

- `modules/researchDesk.js` `090CB3BED3A86B1996BF9559D0FD9A4A20379BC99D785A2479F692846074C34E`
- `panels/researchDesk.js` `915A5DCA9CC75948B5145C9D7344C5A05DB71FAA94C49879B30BA1FC4AC023C6`

A first copy used the same destination name for both files and was discarded after the collision was detected. Source files were still unchanged at that point. The verified recopy above is the backup used for this pass.

Wave-2 Research Desk security and generation hunks were kept: escaped load errors, scheme-checked filing links, keyed desk-load generations, Edge `_edgeDeskGen`, capture-report/age clocks, and independent Edge source failure. Concurrent wave-3 shell work on `index.html` / `readability.css` (report 38) was left untouched. Backend, Today, decision inbox, tenant routes, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.

Report 36 was absent at the start of this pass and appeared later as `36_filing_clock_wave2.md`. Report 39 was not on disk. Reports 26–38 were read.

## Inspected payloads

Read-only `load_prospective_evidence` after this pass, no HTTP request:

- Enrollment: 56 consensus snapshots, 0 verified receipts, 56 provisional, 0 candidate/eligible events, 0 outcomes.
- Readiness: `status=UNMEASURED`, `ledger_state=provisional`, `real_events=0`, `issuer_receipts_genuine_verified=null`, `issuer_receipts_fixture_verified=null`, `measurable_events=null`, `matured_events=null`, `maturity_deferred=true`.
- Missing: `identity`, `eps_basis`, `verified_original_release_bytes`, `strict_pre_release_snapshot`, `complete_observed_session_peer_inputs`.
- Clocks: last capture `2026-12-29T21:10:26Z`, ledger/readiness as-of `2026-12-29T21:10:27Z`, audit `2026-12-29T19:34:06Z`, parent lock `2026-12-29T19:12:00Z`.
- `primary_endpoint=null`, `confidence_score=null`, `promotion=false`.

Tenant route contract from report 34 remains a gap payload: `status=unavailable`, `authorization=not_authorized`, `ledger_available=false`, `enrollment=null`, no readiness key, `source_gaps.prospective_scope`.

Decision inbox report 37 adds `evidence_readiness` on inbox items. That annotation is not rendered by Research Desk. Current owner files for a later pass: `webapp/static/modules/decisionInbox.js` and `webapp/static/panels/decisionInbox.js`. Those files were not edited. `decisionInbox.js` still does not read `evidence_readiness`.

## Implemented

`prospectiveHtml` now adds one compact readiness strip after the existing enrollment pipeline. It does not repeat the giant enrollment KPI grid.

Separate indicators:

- Eligibility readiness: stored `enrollment.eligible_events` only when the ledger is available. Stored `0` prints `0`. Missing ledger, tenant gap, or malformed counts print Unknown.
- Issuer receipt readiness: `readiness.counts.issuer_receipts_genuine_verified` only. Null stays Unknown. Fixture verified counts stay on a separate line and are never treated as genuine.
- Maturity readiness: `matured_events`, with measurable count and deferred/not-deferred. Null stays Unknown.
- Peer readiness: assessed only from boolean `events[].peer_feasible`. No assessed events stay Unknown. A stored `0 feasible / N assessed` is allowed only after assessment.

Also rendered: readiness status, ledger state, real vs fixture event counts, readiness as-of age, parent lock, lock-check result, missing blockers, and deferred reasons. Absolute/private artifact paths are replaced with `stored artifacts`. Relative `research/out/prospective` remains. Tenant `source_gaps` now render on the prospective block. Injected primary-endpoint or confidence values are withheld. Partial Edge source failure and Retry are unchanged.

The panel file was not changed. Existing `_edgeDeskGen` still drops a late Edge response.

## Verification

From `schwab_skill/`:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --check webapp/static/modules/researchDesk.js
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --check webapp/static/panels/researchDesk.js
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/cioEvidenceReadinessWave3.test.mjs tests/js/researchDesk.test.mjs
```

Result: **51 passed, 0 failed**. That is 10 new wave-3 renderer tests plus 41 existing Research Desk tests.

Covered synthetic cases: live-like stored payload, missing/malformed readiness, tenant gap with leaked operator counts ignored, provisional vs fixture, null and injected primary endpoint, malicious error/field names, private paths, partial source failure, stale Edge generation guard, and decision-inbox non-ownership.

A Node render of the stored local payload printed UNMEASURED, provisional, eligible `0`, genuine receipts Unknown, matured Unknown, peer Unknown, real events `0`, and hid the primary endpoint.

The same command plus `tests/js/cioDeskSwarmAudit.test.mjs` produced **70 passed, 1 failed**. The failure is the shared assertion `aria-label="Edge discovery dossier"`. Report 38 changed that label on purpose. This pass did not edit `index.html` or the swarm test.

Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Post-edit owned hashes:

- `modules/researchDesk.js` `193AB97F6FF683A7C56E3F1CBF92ACDF08AB4A3C2DBFC2929BB3C494DEDC3ADE`
- `panels/researchDesk.js` `915A5DCA9CC75948B5145C9D7344C5A05DB71FAA94C49879B30BA1FC4AC023C6` (unchanged)
- `tests/js/cioEvidenceReadinessWave3.test.mjs` `D00AB4F036F23E51E7C15C30A556CBDA07BECF8366CEAEED9902D34D1D7D0028`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, live reload, commit, stash, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or visually inspected. The running process may still serve the previous Python payload without `readiness` until an operator restart. Source and Node fixtures are not a deployed UI result.
- Genuine issuer receipts, measurable outcomes, and peer feasibility remain unmeasured on the stored ledger. Null counts stay Unknown. Stored zeros are enrollment counts, not performance.
- Fixture maturity or fixture receipt verification is labeled synthetic and is not live evidence.
- Decision inbox `evidence_readiness`, `item_count`, and `items_capped` remain unrendered. Later owner: `webapp/static/modules/decisionInbox.js` and `webapp/static/panels/decisionInbox.js`.
- Shared swarm test still expects the pre-wave-3 Edge `aria-label`. That file and `index.html` were outside this ownership.
- Report 39 was not on disk.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure Research Edge readiness indicators, tenant gap copy, and partial-source Retry on disk identity. A later inbox owner may render `evidence_readiness` without treating canned theses as complete claims. Do not promote.
