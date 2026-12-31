# 52 - CIO integration and measured visual follow-through

Date: 2026-12-29, 19:00 CT. Status: DEVELOPMENT / OFFLINE MEASURED VISUAL / RED-TEAM FOLLOW-THROUGH IN FLIGHT / NOT DEPLOYED / NO PROMOTION.

Branch dot/cio-evidence-readiness-20261229, HEAD be82a48b1220ec8c1cf4e5c9efe4d877e3a366d2, existing dirty work preserved, no commits or pushes. All overwritten files were copied to unique temporary backup directories and hash-verified. Stash pre-lab-merge-backup preserved. No .env reads, live API/broker requests, order placement, config or mode changes, restarts, scheduler changes, or real return scoring.

## Integrated work

- Waves 1–4: reports 27–49; fail-closed Today counts and failures, independent Research sources, provenance and age labels, responsive and accessible shell, historical/forward evidence distinction, local/tenant decision inbox explicit clocks and source availability, verified issuer/session-clock readiness, diagnostic PIT membership reconciliation.
- Guide builder and renderer: exact internal Edge link, historical versus prospective and operator versus tenant distinctions; unknown is not a stored zero. 9 focused Python and 1 JS passed.
- Report49: exact same-origin inbox-link allowlist, strict timestamps, malformed rows fail closed, no POST/action changes; 16 JS passed.
- Independent integration: 288 focused Python + 16 network-blocked filing Python + 362 pure JS = 666 passing tests. Six test-only type/format corrections; 103 targeted Python rerun passes. Typecheck ratchet now 0 errors vs 0 baseline (373 source files); targeted Ruff check/format passes; docs governance 0 errors, 27 existing backup warnings. Not the full pytest suite or strict release validation.
- UX22 first-paint opportunity link: construct the encoded ticker href in the pure CIO builder instead of mutating the anchor after render. Added direct regression for BRK.B and no lead fallback. 53 focused JS tests passed, including Today retry/race/shell and existing desk tests.

## Actual visual follow-through

Report50 ran locally installed Chrome in a unique isolated temp profile, offline synthetic fixtures only with external requests blocked. Actual Today and Research viewport widths measured 390 and 1440. It reproduced the mobile rail overlapping the Edge heading at 390 (rail bottom=209, heading top=154, intersection).

Fixed ONLY the mobile 860px media query in webapp/static/readability.css: research desk shell now restores height:auto and overflow:visible when position changes from sticky to static. Desktop sticky layout unchanged. Updated tests/js/cioViewportWave5.test.mjs to fail on ANY measured defect (overflow, overlap, sampled contrast), not just report it.

Independent post-fix verification using the actual offline browser and current disk renderer: 30 tests passed (viewport, Research shell and CIO audit).

| Fixture | Width | Scroll width | Rail-heading overlap | Sampled contrast failures |
| --- | ---: | ---: | --- | ---: |
| Today | 390 | 390 | N/A | 0 |
| Research | 390 | 390 | No; rail bottom=209, heading top=239 | 0 |
| Today | 1440 | 1440 | N/A | 0 |
| Research | 1440 | 1440 | No; horizontal separation preserved | 0 |

Measured defects JSON: []. This is real off-screen browser measurement on SYNTHETIC fixtures, not a post-restart 8182 result. The responsive contract is now regression-enforced when the browser is available. No actual trade controls or account data rendered in the fixtures.

## Red-team follow-through

Report51 independently reproduced RT5-01 through RT5-05 (CIO unsafe hrefs, fixture maturity/peer conflation, naive date/clock display, tenant shared operator dossier, malformed lead ticker). Four disjoint Cursor workstreams dispatched to close them: expected reports 53–56. No source result claimed until inspected and independently tested. Final integrated readiness remains pending those fixes.

## Locked integrity and evidence limits

At 18:58 CT SHA-256 matches the originals:

- signal_edge_ledger.json: 3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be
- phase1_progress_signal_gate.json: 9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f
- research/edge_preregistration_cycle4.json: 3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27
- research/edge_amendment_e1_m1_prospective.json: 489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a
- research/out/prospective/evidence_ledger.json: fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f

Plugin LIVE remains regime_v2_only. Phase-1 control_legacy PF mean 1.089 / worst 0.903 vs floors 1.20 / 1.00. Cycle2 no survivor, Cycle4 no credible alpha; 2020–26 is examined development, not holdout. PIT partial: 924 members with any historical blank-start row vs 838 actual covering-spell blank-start members; no repair implied. Stored 56 provisional consensus snapshots, zero verified receipts and zero real candidate/eligible events/outcomes, prospective UNMEASURED. Empty books are not PF. Signed gates, true evidence, and live operator restart/identity/matched benchmarks remain outside this development pass. Do not promote.
