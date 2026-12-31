# 86 - Forward-only prospective receipt bridge

Date: 2026-12-29. Status: **UNMEASURED / NO PROMOTION**. Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Capture, ledger, issuer-receipt validator, scanner, scoring, exits, quality gates, plugin modes, and locked artifacts were not edited.

## Overlap check
- Branch was already `dot/cio-evidence-readiness-20261229`. No checkout, stash, reset, commit, or push.
- Report 28 owns `research/edge_issuer_receipt_swarm.py`. Report 82 owns the readiness audit. The original validator was left untouched.
- Owned files:
  - `research/edge_prospective_receipt_bridge.py`
  - `tests/test_edge_prospective_receipt_bridge.py`
  - `docs/apex/omega2/86_prospective_receipt_bridge.md`
  - `validation_artifacts/omega2/report86_prospective_receipt_bridge/`

## Red-team closeout
This pass closed approval blockers on the unwired bridge.

- The hashed snapshot `eps_basis` is kept. A caller-documented string cannot replace it, and a self-hash of normalized fields is not original issuer evidence.
- Assembly requires independent original issuer raw bytes plus digest, a source URI, and an issuer-specific provider basis receipt with its own bytes, digest, and source URI. Missing any of those keeps the candidate **UNMEASURED**.
- A complete consensus vintage/revision set and a complete amendment set are required. Selected-only history fails closed.
- A fixture flag cannot relabel a genuine snapshot.
- Public output never exposes `verified_actual=true` as genuine evidence. Fixture roundtrip may set `fixture_check_passed`, while public `verified_actual` stays **false**.
- The raw bundle stays internal. The public diagnostic is sanitized.
- Report output uses a fixed exclusive-create path. Arbitrary paths and overwrite are refused.

## Implemented
A forward-only assembler for the existing issuer-receipt validator.

A candidate bundle is assembled only when all of the following are present:
- a receipt-verified snapshot with normalized calendar row, calendar-row digest, `observed_after_response`, and `actual_not_reported`
- a strong CIK mapping (`symbol+name` or `name_exact`)
- the hashed snapshot EPS basis, unchanged
- independent original issuer evidence: timezone-aware release and availability clocks, `release_clock_source=issuer_original_document`, original raw bytes/digest, source URI, distinguished reported and adjusted bases
- an issuer-specific provider basis receipt whose documented basis matches both the hashed snapshot basis and the issuer figure
- a complete consensus vintage set and a complete amendment set
- explicitly supplied `issuer_eps_figure` (`reported` or `adjusted`)
- exact ticker/fiscal-period agreement and a snapshot clock strictly before the issuer release clock
- signed $0 source rights

The bridge does not invent an issuer clock or basis from vendor hour, SEC acceptance, or the endpoint label `finnhub_calendar_non_gaap`. Legacy snapshots stay provisional. The live ledger is read-only. No provider is called. Outcomes are not scored.

Default status is **UNMEASURED**. An internal fixture bundle can still roundtrip through `validate_issuer_receipt_bundle` to `FIXTURE_VERIFIED_ACTUAL`. That fixture result is not prospective evidence and is not published as genuine `verified_actual`.

## Live stored evidence
Command: read-only `diagnose_stored_forward_readiness`.  
Diagnostic: `validation_artifacts/omega2/report86_prospective_receipt_bridge/diagnostic_redteam.json`  
sha256 `72149c1fa13a6cadb8838beb25b38fd3fedff7624af824fc6c952f156f06a1ed`.

The earlier `diagnostic.json` was left in place. This pass exclusive-created the red-team artifact and did not overwrite it.

- Consensus snapshots: **56**
- Malformed snapshots: **0**
- Receipt-verified snapshots: **0**
- Assembled bundles: **0**
- Rejected snapshots: **56**
- Missing strong CIK: **3**
- Events: **0**. `real_events_stored`: **0**. `event_observations`: **null**
- First stored filing date, derived from snapshot rows: **2027-01-05**. Missing-evidence rows before that filing window: **56**
- Source rights: signed $0 authorization present
- Ledger sha256 unchanged: `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Exact missing evidence on all 56 current snapshots includes:
- `snapshot_receipt_unverified`
- `calendar_row_missing`
- `calendar_row_sha256_missing`
- `observed_after_response_missing`
- `actual_not_reported_missing`
- `snapshot_eps_basis_not_issuer_documented`
- `issuer_original_missing`
- `issuer_eps_figure_not_supplied`
- `issuer_specific_provider_basis_receipt_missing`
- `selected_only_vintage_history`
- `complete_amendment_set_missing`

The diagnostic omits raw consensus values, calendar rows, receipt bytes, original issuer bytes, and the internal bundle.

## Verification
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_prospective_readiness_audit.py tests/test_edge_prospective_receipt_bridge.py`: **34 passed**
- `python -m ruff check` and `python -m ruff format --check` on the owned Python files: pass
- Synthetic complete fixture assembled internally and validated by the existing issuer-receipt validator: `FIXTURE_VERIFIED_ACTUAL`, `prospective_evidence=false`
- Public bridge output for that fixture: `status=UNMEASURED`, `verified_actual=false`, `fixture_check_passed=true`
- Current 56 live snapshots: all rejected
- Forged caller basis, self-hash original, missing source URI, selected-only history, missing amendment set, and fixture relabel of a genuine snapshot all fail closed
- Tampered issuer digest fails the validator roundtrip

Protected hashes unchanged:
- preregistration `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- amendment `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)

No API requests, `.env` reads, orders, Schwab calls, dashboard restarts, ledger writes, commits, or promotion.

## Limitations
- Future capture snapshots can become receipt-verified, but they still need independent issuer originals, source URI, issuer-specific basis receipt, complete vintage/amendment history, CIK, and a hashed issuer-documented basis before a bundle can be assembled.
- The unwired validator still refuses to certify non-fixture live evidence.
- Three current snapshot identities lack a strong CIK.
- OS scheduling remains unregistered; that is outside this bridge.
- Running HTTPS 8182 was not restarted.

## Required next action
Keep the 56 legacy snapshots provisional. After the next capture writes receipt-verified snapshots, supply independent original issuer documents, issuer-specific basis receipts, and complete vintage/amendment history before 2027-01-05. Do not backfill receipt fields onto the legacy 56, do not replace a hashed snapshot basis, and do not promote.
