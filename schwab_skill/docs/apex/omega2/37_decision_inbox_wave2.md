# 37 - Decision inbox wave 2

Date: 2026-12-29. Status: **DEVELOPMENT / NO PROMOTION**. Isolated local work on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved.

## Overlap check
- Branch was already `dot/cio-evidence-readiness-20261229`. No checkout, commit, stash, reset, or push.
- Owned files only:
  - `core/decision_inbox.py`
  - `tests/test_decision_inbox.py`
  - `docs/apex/omega2/37_decision_inbox_wave2.md`
- Before overwrite, the two existing owned files were copied byte-for-byte to `%TEMP%\decision_inbox_wave2_20261230T002802Z_06y40tn_` and SHA-256 matched:
  - `decision_inbox.py` `00fbe2a80e507c655da38558506e47f28de8268c01c5e4f4245ec5210b4f425a`
  - `test_decision_inbox.py` `23fa76bab52c53d4d470811be71e489df9d15b04e58b9af6397c03c019062390`
- Prior dirty hunks on those files were the quote-clock helper, health-deep cache separation, and the in-process HTTP inbox test. Those hunks were kept and then tightened. Routes, schemas, filing intel, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.

## Implemented
Report 31 defects 3 and 4, plus additive evidence annotation, were patched in the inbox assembler only.

### Quote clock
`quote_clock_stale(health, *, now=None)` now:
- fails closed on missing, date-only, naive, or invalid `quote_health.as_of` by returning `None`, never `False`
- treats a timezone-aware quote clock after the evaluation `now` as stale
- keeps the existing stale budget: default 600 seconds, overridden only when `provenance.stale_after_sec` is an integer in `1..3600`
- ignores health-deep `provenance.stale`
- accepts an injected evaluation `now`; a naive or invalid injected clock returns `None`
- keeps the live omitted-`now` path on wall clock so existing callers remain compatible

`build_decision_inbox(..., as_of=None)` passes `as_of` through as that evaluation clock. Routes were not changed, so the live GET still omits `as_of`.

### Chronology, duplicates, counts
- `_review_due` compares timezone-aware `created_at` and `scan_at`. Date-only or naive scan clocks fail closed as review due. Date-only filing `event_date` no longer reopens a decision.
- `_latest_by_ticker` keeps the latest timezone-aware `created_at`, with record `id` as the tie-break. List order is ignored. Records without an aware `created_at` are not treated as the latest decision.
- Display remains capped at 24 rows. Payload now also reports `item_count`, `items_shown`, `items_capped`, and `review_due_count_shown`. `review_due_count` remains the total due count.

### Filing attachment
A stored `event_date` is not treated as a verified release or availability clock. Retrospective attachment requires:
- `availability_verified is True` or `provenance_status == "verified"`
- a timezone-aware `source_available_at`, `available_at`, or `availability_at`
- availability at or before the evaluation as-of

Otherwise evidence stays explicit: `Filing availability is Unknown. Stored filing date is not a verified release clock.` Live `FiEvent` rows currently expose `event_date` and `created_at`, not those verified availability fields, so live inbox filing summaries stay unattached until a later owner supplies verified clocks. Filing intel and routes were not changed.

### Evidence annotation
When an aware as-of is available, each item gets a read-only `evidence_readiness` annotation from `research.cio_decision_evidence_swarm.project_inbox_item` and `assess_decision_evidence`. Incomplete canned theses stay `unknown` with the missing epistemic fields listed. `catalyst`, `conviction`, and `trade_instruction` stay `null`. The inbox does not send a decision or place an order. Rank, score, and scan thresholds are unchanged.

If `as_of` is omitted, evidence cutoff uses timezone-aware `scan_at` when present. If neither clock is aware, assessment status is `as_of_invalid` and missing as-of stays explicit.

## Verification
From `schwab_skill/`:

- `python -m ruff check core/decision_inbox.py tests/test_decision_inbox.py` — pass
- `python -m ruff format` then `--check` on those two files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_decision_inbox.py` — **12 passed**, one existing Alembic warning

Covered synthetic cases: pending/holding/candidate assembly; empty null clocks; decision-record round trip; order-like action rejection; health-deep cache stale ignored; quote clock fail-closed on missing/date-only/naive/future/invalid timestamps; stale-budget respect; aware review-due chronology; latest record by `created_at`; capped versus total counts; verified filing availability required; future or date-only availability blocked; incomplete thesis annotation; in-process `/api/decision-inbox` still returns `places_order: false`.

No live Schwab request, paid API, dashboard restart, `validate_all`, order path, or `.env` read.

Protected SHA-256 unchanged:
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor.

## Limitations
- Live `/api/decision-inbox` still does not pass `as_of`. Quote aging on that path still uses wall clock when `now` is omitted. Evidence cutoff then uses stored `scan_at` if it is timezone-aware.
- The dashboard renderer was not edited, so the UI still prints `review_due_count` and does not yet show `item_count`, `items_capped`, or `evidence_readiness`.
- Running HTTPS 8182 was not restarted. Source tests are not a live visual check.
- Inbox theses remain canned templates. Annotation flags missing fields; it does not complete a CIO claim.
- Filing availability verification is caller-supplied. This pass did not inspect issuer documents or persist new filing fields.
- Report 31 filing-intel defects 5–8 remain outside this ownership.
- Full `validate_all` was not run.

## Required next action
Keep these files uncommitted. A later route owner may pass an explicit aware `as_of` into `build_decision_inbox`. A later filing owner may persist verified availability clocks. Do not treat annotated inbox rows as CIO-ready claims, and do not promote. `plugin_live` stays `regime_v2_only`.
