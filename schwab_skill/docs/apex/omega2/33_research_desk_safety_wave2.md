# 33 — Research Desk safety wave 2

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. This pass owned only:

- `webapp/static/modules/researchDesk.js`
- `webapp/static/panels/researchDesk.js`
- `tests/js/researchDesk.test.mjs`
- `docs/apex/omega2/33_research_desk_safety_wave2.md`

Index/CSS, CIO Today, tenant routes, backend loaders, and `tests/js/cioDeskSwarmAudit.test.mjs` were left untouched. Independent Edge source behavior and the existing `/api/research-desk/edge` plus `/api/research-desk/prospective-evidence` route contract are unchanged.

## Overlap check

- Branch was already `dot/cio-evidence-readiness-20261229`. No checkout, commit, stash, reset, or push.
- Owned JS files already contained report 26 prospective/Edge hunks. Those hunks were kept.
- Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave2_research_desk_20261229T182609Z_3e541fd0` and SHA-256 verified:
  - `modules/researchDesk.js` `AD92AFA511123D3BB4599B63ADDAC9DD2509C2FF9EE31A3BB05665CC5E76C843`
  - `panels/researchDesk.js` `525FB85F90F1A35F8512D76FCA0F75DAC71A62C424623FE472A157EC9190D0BC`
  - `tests/js/researchDesk.test.mjs` `9CA52862944E3C2F064A4A34D32403E1548430A30E1F6D1742D00AD413667ABE`
- Report 33 was absent before this write.

## Implemented

Report 29 items assigned to this pass:

| ID | Fix |
|---|---|
| UX-05 | `loadInto` error HTML now goes through `htmlText`. |
| UX-06 | Company-chart empty state escapes the requested ticker. |
| UX-07 | Company and financing filing anchors use `safeHttpUrl`. `javascript:` and other non-http(s) schemes render as unavailable, with no `href`. |
| UX-08 | Non-Edge desk loads use a generation counter keyed by section id. Late responses do not write the DOM. |
| UX-10 | Earnings `reported: null` prints `—`. Stored `false` still prints `no`. Stored `true` still prints `yes`. |
| UX-11 | Map bars draw a width only from a finite vs-SPY value. Missing or invalid vs-SPY leaves an unknown bar with no `width:50%`. A measured `0` still uses the mid-scale width. |
| UX-12 | Price KPIs use `fmtMaybeUsd`. Invalid values print `—`, not `$NaN`. Stored `0` still prints `$0.00`. |
| UX-13 | `fmtMaybeCount` rejects booleans, non-integers, and non-numeric strings. Stored `0` still prints `0`. |
| UX-14 | Prospective capture/ledger/audit clocks print age only when the timestamp parses. Unparseable clocks keep the escaped stored text and `Age Unknown`. `capture_report_available` prints stored / not stored / Unknown. Capture status is still not treated as proof a collector is running. Edge refresh records measured request elapsed seconds. |
| UX-19 | Brief, sectors, map, and company render escaped provenance. Cache last-success can fall back to `provenance.as_of`. Missing provenance prints Unknown. |
| UX-21 | Edge refresh keeps prior loaded content and shows a refreshing line. The first load still uses the evidence skeleton. |

Also fail-closed: boolean percents/USD, invalid following last-close, invalid cache `age_sec`, and cache age computed only from a measured `age_sec` or a parseable timestamp.

## Verification

From `schwab_skill/`:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/researchDesk.test.mjs tests/js/cioDeskSwarmAudit.test.mjs
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --check webapp/static/modules/researchDesk.js
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --check webapp/static/panels/researchDesk.js
```

Result: **61 passed, 0 failed**. That is 41 Research Desk tests, including 11 new regression fixtures, plus the existing 20 swarm-audit tests. Both owned JS files passed syntax check. Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, stash, or promotion.

## Remaining blockers

- Live `https://127.0.0.1:8182/` was not restarted or visually inspected. Source and Node renderer tests are not a deployed UI result.
- Report 29 items outside this ownership remain open: UX-01–04, UX-09, UX-15–18, UX-20, UX-22.
- Prospective age uses the local clock against a stored timestamp. That is a display age, not a collector heartbeat.
- `fmtMaybeCount` now rejects non-integers. A stored count of `1.5` prints `—`.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure Research Desk error, filing-link, map, earnings, provenance, and Edge refresh states on disk identity. Do not promote.
