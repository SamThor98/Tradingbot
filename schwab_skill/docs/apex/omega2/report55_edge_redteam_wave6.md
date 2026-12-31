# 55 — Edge renderer red team wave 6

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / RT5-02 AND RT5-03 CLOSED ON EDGE / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return and is not promotion evidence.

## Overlap check

Owned files only:

- `webapp/static/modules/researchDesk.js`
- `tests/js/cioEvidenceReadinessWave3.test.mjs`
- `tests/js/researchDesk.test.mjs`
- `tests/js/cioEdgeRedteamWave6.test.mjs` (new)
- this report (new)

Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave6_edge_redteam_20261229T190147Z_ba0d4e24` and SHA-256 matched:

- `modules/researchDesk.js` `768B67CC1BB61107B32A169F42DF3C0D080F9C5C5E6056B6B654443370E2948C`
- `cioEvidenceReadinessWave3.test.mjs` `C13352AAFC36F0CCF96AD2CD666D858584115FED20D3B59F9027B5F436E170F9`
- `researchDesk.test.mjs` `D3EDD5D2FC2F230D5710777D69DBE4333FFC5A089AEB462822979982D67952C2`

The new test file and this report were absent before writing. Concurrent adapter work landed the real-only count contract on `core/prospective_readiness_adapter.py`; that file was read and not edited. Routes, Today CIO, decision inbox, panels, `index.html`, CSS, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.

Reports 26–37 and 51 were read. Report 40 remains the prior Edge readiness renderer baseline.

## Reproduced, then closed

Independent Node probes on the pre-edit disk reproduced report 51:

| ID | Pre-edit observation | Post-edit observation |
|---|---|---|
| RT5-02 | Fixture payload `real_events: 0`, `fixture_events: 2`, `measurable_events: 2`, `matured_events: 1` printed Maturity readiness `1` and Peer readiness `1 feasible / 1 assessed`. | Same old mixed payload prints Maturity `Unknown`, measurable `Unknown`, Peer `Unknown`, and keeps the fixture note. |
| RT5-03 | Naive capture `2026-12-29T21:10:26` printed `Age 0s`. Date-only ledger `2026-12-29` printed a measured age. Impossible `2026-02-30T12:00:00Z` printed a measured age. Future `2099-01-01T00:00:00Z` printed `Age 0s`. Naive provenance as-of printed `as-of age 0s`. | Those clocks keep the stored text and `Age Unknown`. Aware `Z` and offset clocks still produce a measured age. |

## Implemented

`webapp/static/modules/researchDesk.js`:

- Maturity and measurable indicators prefer `real_matured_events` / `real_measurable_events`. If those aliases are absent and `counts_are_real_only` is not true, mixed `matured_events` / `measurable_events` are rejected whenever `fixture_events > 0` or fixture/malformed event rows are present.
- Present aliases with `null` stay Unknown and do not fall back to mixed totals. Stored real `0` still prints `0`.
- Fixture measurable/matured aliases print on a separate synthetic line. They are not the Maturity readiness KPI.
- Peer readiness uses `real_peer_assessed_events` / `real_peer_feasible_events` when those stored counts are assessed. Otherwise it counts only non-fixture rows with boolean `peer_feasible`. Fixture rows, malformed fixture flags, and unknown flags stay out. No assessed real peers stays Unknown. Stored `0 feasible / N assessed` is allowed after real assessment.
- Honest fixture note is preserved: fixture events are synthetic and are not live evidence.
- Age and provenance age accept only timezone-aware valid ISO clocks. Date-only, naive, impossible, malformed, and future clocks stay unmeasured. Date-only earnings and filing business dates still display as dates and are not treated as availability timestamps.
- Tenant prospective gaps (`unavailable`, `not_authorized`, `authorized: false`, or `prospective_scope`) hide injected enrollment, readiness, and provenance operator values.
- Tenant historical gaps hide injected dossier coverage, hypothesis, book-diagnosis, and floor counts. Independent partial Edge source UI and Retry are unchanged.

The Wave-3 fixture assertion that previously required fixture peer readiness `1 feasible / 1 assessed` now requires Unknown.

## Verification

From `schwab_skill/`:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --check webapp/static/modules/researchDesk.js
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/cioEdgeRedteamWave6.test.mjs tests/js/cioEvidenceReadinessWave3.test.mjs tests/js/researchDesk.test.mjs
```

Result: **61 passed, 0 failed**. That is 10 new wave-6 tests, 10 wave-3 readiness tests, and 41 Research Desk tests. Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

Stored prospective ledger, local read only: 56 consensus snapshots, 0 events, `real_events_stored=0`, updated `2026-12-29T21:10:27Z`.

Protected SHA-256 unchanged:

- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`

Post-edit owned hashes:

- `modules/researchDesk.js` `a72305f0a5f21cf32595c738cfd992646741c2aa8bcdf1652c7cbcf1071ee14b`
- `tests/js/cioEvidenceReadinessWave3.test.mjs` `82735b3f57a920cc95fc659274d6e52b1d37c806f491b3ece15ae27e66d5a29f`
- `tests/js/researchDesk.test.mjs` `f5c14e04d1e0db9cb97b79730ce2ccd18bd3db23165ec9eb149e85a9a52b1d7e`
- `tests/js/cioEdgeRedteamWave6.test.mjs` `c6544261801211e5d8a5f4044584e3ac69517b04e1a11f874e1593bd5ed629f7`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, live reload, commit, stash, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or visually inspected. Source and Node fixtures are not a deployed UI result.
- Today CIO still owns RT5-02/RT5-03 on `cioBriefing.js`. This pass did not edit that module.
- Tenant `GET /api/research-desk/edge` still reads the operator-global historical dossier (RT5-04). The renderer now hides counts only if a gap payload is actually supplied. Route isolation was out of scope.
- Naive or date-only clocks still print the stored text for audit, with Age Unknown. They are not rewritten to Unknown.
- Zero genuine prospective events remain. Fixture maturity is not prospective evidence.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure Research Edge fixture maturity, peer readiness, naive/date-only clocks, and tenant gap copy on disk identity. A later Today owner may apply the same real-only and aware-clock rules. Do not promote.
