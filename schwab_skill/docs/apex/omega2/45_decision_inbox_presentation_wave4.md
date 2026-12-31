# 45 — Decision inbox presentation wave 4

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files only:

- `webapp/static/modules/decisionInbox.js` (read-only rendering portions)
- `tests/js/decisionInboxEvidenceWave4.test.mjs` (new)
- this report

Before overwrite, the existing renderer was copied byte-for-byte to `%TEMP%\omega2_inbox_wave4_20261230T004509Z` and SHA-256 matched:

- `decisionInbox.js` `E8A5095BF9B7355D1368E43D9D2E92495F206E15516B6D71BF9789522F81F941`

`webapp/static/panels/decisionInbox.js`, `tests/js/decisionInbox.test.mjs`, routes, CSS, ranking/scoring, trade controls, `threeMindsPaper.js`, and `agentMonitor.js` were not edited. Reports 26–37 and 43 were read. Concurrent dirty hunks on other files were left untouched.

## Implemented

Reports 37 and 43 now emit explicit counts, an evaluation `as_of`, verified filing availability, and read-only `evidence_readiness`. The compact decision panel now renders those fields without changing the human-record form.

Renderer (`modules/decisionInbox.js`):

- `item_count` / `items_shown` / `items_capped` and `review_due_count` / `review_due_count_shown` print stored nonnegative integers. Stored `0` prints `0`. Missing, boolean, blank, negative, and non-integer values stay Unknown.
- Evaluation as-of uses timezone-aware `evidence_assessment.as_of`, then `provenance.as_of`. Date-only, naive, missing, and malformed clocks stay Unknown.
- A timezone-aware `filing_available_at` prints as verified filing availability. Missing, date-only, naive, or malformed availability stays unavailable. A stored filing date is still shown as a filing date and is not treated as a verified release clock.
- Selected-item `evidence_readiness` prints status, thesis status, and the actual `missing_fields` list. Missing annotation stays Unknown. Null `catalyst`, `conviction`, and `trade_instruction` print `none stored`. The renderer does not invent those fields.
- Untrusted headline, ticker, thesis, evidence, clocks, missing-field names, limitations, and stored instruction strings are escaped.
- Existing list buttons, company/pending links, and the decision-record form (`acknowledge` / `defer` / `challenge` / `watch` / `pass`, note, challenge, Record decision) are unchanged. The panel POST path was not edited.

## Verification

From `schwab_skill/`, Node, offline fixtures only:

```powershell
node --check webapp/static/modules/decisionInbox.js
node --test tests/js/decisionInbox.test.mjs tests/js/decisionInboxEvidenceWave4.test.mjs
```

Result: **14 passed, 0 failed**. That is 2 existing inbox renderer tests plus 12 new wave-4 tests.

Covered cases: preserved record form; real total versus shown/capped; stored zeros versus missing counts; malformed counts; unknown/malformed clocks; verified versus unavailable filing availability; incomplete thesis missing inputs; missing readiness annotation; tenant filing-scope gap; escaped untrusted text; aware as-of.

Existing `tests/js/decisionInbox.test.mjs` was not edited and still passed.

```powershell
node --test tests/js/cioEvidenceReadinessWave3.test.mjs
```

Result: **9 passed, 1 failed**. The failure is `decision inbox readiness is owned outside Research Desk`, which asserts `decisionInbox.js` source does not contain `evidence_readiness`. That Wave-3 ownership lock is now stale against this Wave-4 assignment. This pass did not edit `tests/js/cioEvidenceReadinessWave3.test.mjs`.

Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor.

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, or promotion.

## Remaining blockers

- Live `https://127.0.0.1:8182/` was not restarted or visually inspected. Source and Node fixtures are the evidence for this pass. **Live UI is not verified.**
- The running process may still serve an older JS bundle until an operator restart.
- Live `FiEvent` rows still lack verified availability clocks, so a live inbox will usually print filing availability unavailable.
- Tenant inbox GET still omits `as_of` and still leaves filing rows empty. The renderer shows the tenant limitation text and unavailable filing availability; it does not invent operator filings.
- Inbox theses remain canned templates. Rendering missing inputs does not complete a CIO claim.
- Scan-clock display still prints a stored scan string when present. As-of and filing availability fail closed on date-only or naive clocks.
- Wave-3 test `cioEvidenceReadinessWave3.test.mjs` still requires the inbox renderer source to omit `evidence_readiness`. Updating that lock belongs to the owner of that test file.
- CSS was not edited. New lines reuse existing muted paragraph styling.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure inbox counts, as-of, verified versus unavailable filing availability, missing thesis inputs, and that Record decision still stores a human record only. A later owner of `tests/js/cioEvidenceReadinessWave3.test.mjs` should retire the Wave-3 inbox source lock. Do not promote.
