# 48 - Prospective clock adapter wave 4

Date: 2026-12-29. Status: **UNMEASURED / NO PROMOTION**. Isolated local work on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

- Branch was already `dot/cio-evidence-readiness-20261229`.
- Report 41 was present as `docs/apex/omega2/41_session_clock_wave3.md`. After a 20-second recheck, `research/edge_prospective_outcome_readiness.py` stayed at sha256 `86b8d87805df2cd6c757b3b4d6ad681d962dee04fff269367b9528ece991e1c9` and last write `2026-12-29 6:43:22 PM`. That module was treated as landed and was not edited.
- Owned files:
  - `core/prospective_readiness_adapter.py`
  - `tests/test_prospective_readiness_adapter_wave2.py`
  - `tests/test_prospective_clock_adapter_wave4.py` (new)
  - this report
- Before overwrite, the two existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave4_clock_adapter_20261229T184651Z_b9d0de6b` and SHA-256 matched:
  - `prospective_readiness_adapter.py` `4C62B949DA174B89F3DEB753D7EC7DB65493C1845FB39DF9EAFB1BB0482F1E51`
  - `test_prospective_readiness_adapter_wave2.py` `426E9A6D42A5A461B196C27BAD9C62F604B1E774ABE4F115C85C3CD1A23DF205`
- Wave-4 test file and this report were absent before writing.
- Pure maturity module, locked strategy, evidence loader, capture, ledger, UI, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.
- Reports 26–37 and 41 were read. Concurrent wave-4 report 45 was left untouched.

## Implemented

`core/prospective_readiness_adapter.py` remains a read-only diagnostic adapter. Existing output keys, enrollment semantics, `promotion=false`, null confidence, and null primary endpoint are preserved. Additive clock diagnostics were added: `session_clocks_supplied`, `session_clocks_verified`, `regular_close_assumption_used`, `exchange_calendar_certified`, `calendar_inferred_from_price_bars`, and `close_clock_policy`.

Clock integration rules:

- Pass report 41 `session_clocks` into `assess_outcome_readiness` only when persisted or injected evidence documents them on outcome inputs, the event, nested event inputs, or the ledger.
- Never infer a close map from price bars.
- Never call maturity with omitted clocks. That path would use the maturity module's 16:00 America/New_York regular-close assumption, which this adapter now refuses.
- Fail closed for missing clocks, conflicting maps, malformed/unverified/incomplete maps, naive or future availability, as-of after a persisted `updated_at`, uncertified same-day close, and unknown peer readiness.
- Fixture maturity remains synthetic. `real_events` stays a stored non-fixture count. Fixture verification is not genuine evidence.

The wave-2 complete-fixture helper now supplies verified synthetic 16:00 clocks, because omitted clocks no longer certify maturity through this adapter.

## Live stored evidence, read-only

Quoted from `load_prospective_evidence` after this pass. No live request was made.

- Enrollment unchanged: 56 consensus snapshots, 0 receipt-verified snapshots, 56 provisional snapshots, 0 candidate events, 0 eligible events, 0 outcomes.
- Readiness: `status=UNMEASURED`, `ledger_state=provisional`, `real_events=0`, `measurable_events=null`, `matured_events=null`, `issuer_receipts_genuine_verified=null`.
- Missing now also lists `verified_session_clocks`. Stored prospective JSON has no `session_clocks`, `early_close`, or `close_ts` fields.
- `session_clocks_supplied=false`, `session_clocks_verified=false`, `regular_close_assumption_used=false`.
- Maturity deferred: receipt bundles unavailable, session/peer inputs missing, verified session clocks missing, runtime bar fetch and parquet scans forbidden, persisted evidence incomplete, zero real observations are not measured performance.
- As-of clock used from the stored ledger: `2026-12-29T21:10:27Z`.

The running HTTPS 8182 process was not restarted. Existing readiness keys remain available to later UI owners. This pass did not edit Research Desk or Today renderers.

## Verification

From `schwab_skill/`:

- Baseline before edit: `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_prospective_readiness_adapter_wave2.py tests/test_edge_prospective_outcome_readiness.py` — **36 passed**
- After edit: `python -m ruff check` and `python -m ruff format --check` on the three owned Python files — pass
- After edit: `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_prospective_readiness_adapter_wave2.py tests/test_prospective_clock_adapter_wave4.py tests/test_edge_prospective_outcome_readiness.py` — **47 passed**

Wave-4 fixtures cover: clocks not inferred from bars; verified-clock fixture maturity without scoring; same-day 13:05 fail-closed without a verified early close; verified 13:00 early close; naive/unverified/malformed/incomplete maps; map-form clocks; winter/summer UTC as-of against America/New_York closes; DST-transition week; future availability; naive availability; as-of after persisted evidence clock; unmatched peers; conflicting clock maps; live loader still UNMEASURED.

Protected SHA-256 unchanged:

- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `research/out/edge_discovery_dossier.json` `672bae91ae7c1082c99f7615839a37d0a89094c288daf96c243b335211427e8b`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_prospective_outcome_readiness.py` `86b8d87805df2cd6c757b3b4d6ad681d962dee04fff269367b9528ece991e1c9`

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor.

No API requests, data purchases, orders, Schwab calls, `.env` reads, dashboard restarts, commits, calendar downloads, or promotion. Full `validate_all` was not run.

## Limitations

- Zero genuine prospective events. Fixture clocks and fixture maturity are not prospective evidence and are not scored returns.
- The live ledger still has no verified session clocks, original-release bytes, documented EPS basis, or complete observed session/peer inputs.
- Observed cash bars remain uncertified as an exchange calendar. This adapter does not download or invent a calendar.
- Callers that invoke the maturity module directly and omit `session_clocks` still receive that module's labeled 16:00 regular-close assumption. This adapter no longer uses that path.
- Same-day early-close certification requires a documented verified clock map. None is stored on the live ledger.
- HTTPS 8182 was not restarted, so the live process has not loaded this source.
- Research Desk JS was not edited. Additive clock fields are available on the readiness payload and are not newly rendered here.

## Required next action

Keep these files uncommitted. After a genuine post-lock issuer event, persist original-release bytes, observed session/peer inputs, and verified timezone-aware session clocks before treating any readiness clock as measurable. Do not treat fixture clocks, fixture maturity, or a regular-close assumption as a certified exchange calendar, and do not promote. `plugin_live` stays `regime_v2_only`.
