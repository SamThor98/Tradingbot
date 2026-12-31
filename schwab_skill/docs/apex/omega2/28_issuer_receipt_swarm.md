# 28 - Issuer receipt and original-release validation

Date: 2026-12-29. Status: **UNMEASURED / NO PROMOTION**. Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No overlapping issuer-receipt swarm module existed before this pass.

## Overlap check
- Branch was already `dot/cio-evidence-readiness-20261229`. No checkout, stash, reset, commit, or push.
- Reports 23-26 remain the capture, receipt, eligibility, and desk baseline. Report 27 owns outcome-readiness clocks. Those files were left untouched.
- Owned files created:
  - `research/edge_issuer_receipt_swarm.py`
  - `tests/test_edge_issuer_receipt_swarm.py`
  - `docs/apex/omega2/28_issuer_receipt_swarm.md`
- Capture, ledger, protocol, PIT, maturity, scanner, scoring, exits, quality gates, and protected UI files were not edited.

## Implemented
A pure offline, fail-closed validator for in-memory normalized records:

- Identity: ticker, CIK, and fiscal quarter must agree across the bundle, consensus receipt, issuer original, and optional SEC candidate.
- Consensus receipt: timezone-aware `snapshot_ts` strictly after the parent lock and strictly before the release clock; explicit null actual; calendar-row digest; receipt byte length and SHA-256.
- Issuer original release: original document role/form, issuer-document release clock, availability clock, reported and adjusted EPS with distinguished bases, byte attestation.
- Original vs amended: `8-K/A` or any amendment cannot serve as the original. An amendment that changes EPS or the release clock is a conflict. The original remains the source of truth.
- Release clock vs SEC acceptance: Item 2.02 `acceptanceDateTime` is a **candidate** only. Verified actual requires `release_clock_source=issuer_original_document`.
- EPS basis: consensus must name `reported` or `adjusted` and match the corresponding issuer basis. Matching undocumented labels fail closed.
- Cutoff and leakage: naive or date-only timestamps fail; evidence after `as_of` fails; availability before issuer release fails; a post-release vintage cannot be selected as pre-event consensus; a calendar row that already contains actual EPS fails.
- Collection: identical duplicates are recorded; conflicting duplicates fail closed.
- Fixture policy: a complete synthetic bundle can reach `FIXTURE_VERIFIED_ACTUAL`. `prospective_evidence` stays false. A non-fixture bundle is not certified by this unwired module.

## Integration contract
`integration_contract()` is the only runtime surface. It is unwired:

- `runtime_wired=false`, `writes_evidence_ledger=false`, `reads_live_evidence=false`, `network=false`, `promotion=false`, `plugin_live=regime_v2_only`
- Capture and ledger modules do not import this validator.
- A later operator-owned adapter may copy `verified_actual`, `candidate`, `gaps`, and clocks into diagnostics. That wiring is out of scope.

## Verification
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_issuer_receipt_swarm.py`: **25 passed**.
- `python -m ruff check` and `python -m ruff format --check` on the two new Python files: pass.
- Covered fail-closed cases: byte/digest tampering, ticker/CIK/fiscal-quarter mismatch, late or equal-to-release consensus, naive and date-only clocks, amended document as original, amendment EPS conflict, undocumented matching basis labels, missing adjusted EPS, GAAP/adjusted mismatch, SEC acceptance claimed as verified release, SEC clock copied onto the issuer document, actual EPS inside the consensus row, evidence after `as_of`, availability before release, post-release vintage selection, identical duplicates, conflicting duplicates, and non-fixture refusal.
- Offset clocks compare chronologically: fixture issuer `2027-01-08T16:05:00-05:00` normalizes to `2027-01-08T21:05:00Z`. Nearby SEC acceptance `2027-01-08T21:12:00Z` remains a candidate clock and is not the verified release.

## Live evidence, read-only
Quoted from local files after this pass. No live request was made.

- `research/out/prospective/evidence_ledger.json`: 56 consensus snapshots, 0 events, `real_events_stored=0`. Snapshot `eps_basis` values: `undocumented_finnhub` only. Snapshots with `calendar_row_sha256`: 0.
- SHA-256 unchanged:
  - `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
  - `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
  - `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
  - `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
  - `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)

No API requests, data purchases, orders, Schwab calls, `.env` reads, dashboard restarts, commits, or promotion. Full `validate_all` was not run.

## Limitations
- This module never inspected a real issuer release, CIK filing, or consensus vintage. Fixture verification is not prospective evidence.
- Stored live snapshots remain provisional: undocumented EPS basis, no receipt digest fields, zero announced events.
- Endpoint-level Finnhub non-GAAP documentation, recorded in report 24, is still not issuer-specific reconciliation.
- Nearby SEC Item 2.02 acceptance remains a candidate release clock only.
- The validator does not fetch documents, reconstruct exhibit bytes, or prove that a supplied digest came from EDGAR or an issuer IR page. A caller must supply the bytes.
- Early closes, peer matching, eligibility, and outcome maturity are outside this assignment.
- Running HTTPS 8182 was not restarted.

## Required next action
Keep capturing under the signed $0 plan. When a genuine post-lock issuer event occurs, an operator-owned adapter may feed normalized original-release bytes and a pre-announcement consensus receipt into this validator. Do not treat fixture `FIXTURE_VERIFIED_ACTUAL` as a measured surprise, and do not promote.
