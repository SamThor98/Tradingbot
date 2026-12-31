# 41 - Observed-session close clocks wave 3

Date: 2026-12-29. Status: **UNMEASURED / NO PROMOTION**. Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

## Overlap check

- Branch was already `dot/cio-evidence-readiness-20261229`.
- Owned files only:
  - `research/edge_prospective_outcome_readiness.py`
  - `tests/test_edge_prospective_outcome_readiness.py`
  - `docs/apex/omega2/41_session_clock_wave3.md`
- Report 36 was not present on disk. Reports 26-35 and 37 were read and left untouched.
- Before overwrite, the two existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave3_session_clock_899b2d80f210` and SHA-256 matched:
  - `edge_prospective_outcome_readiness.py` `da8b1381c0a8517166575d925daa211fb0e768fa9ef82267527d3e77549c9568`
  - `test_edge_prospective_outcome_readiness.py` `6f24203ebb3cbfb82ec5ff4b0d9a70bbbc5f0f5ea44eb836a69cfa3cbc87de4f`
- Core adapter, capture, ledger, protocol, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.

## Implemented

`assess_outcome_readiness` keeps the prior required signature and adds optional `session_clocks`. Locked E1 fill, M1 session-6 entry, and 5/20/40/65 observed-session horizons are unchanged. The module still refuses to score returns.

Close readiness now has two explicit policies:

1. **Omitted clocks.** Regular close is assumed at **16:00 America/New_York**. That assumption is labeled `regular_close_assumption_16_00_america_new_york`. Same-day maturity before 16:00 cannot be certified. Between 13:00 and 16:00 ET the result also records `same_day_close_uncertified` and `early_close_clock_unverified`, because an early close cannot be inferred.
2. **Supplied verified clocks.** Each observed opened session needs a timezone-aware `close_ts`, `verified is True`, and a close on that America/New_York date after the open. Synthetic fixtures may certify an exact close, including 13:00 ET. After that verified clock, same-day maturity can proceed.

Fail-closed clock cases: naive or date-only clocks, missing `verified`, malformed clock books, duplicate clocks, close/open date mismatch, clocks for sessions that have not opened by as-of, and missing clocks for observed sessions. Future bars and future clocks do not leak across as-of. Holidays and weekends are not guessed: a supplied Saturday or holiday bar is kept if observed, and a missing Monday is not invented from Friday.

`prior_completed_close` is timezone-aware UTC. DST is handled through `America/New_York`: 16:00 EST is `21:00Z`, 16:00 EDT is `20:00Z`. Observed cash bars remain `exchange_calendar_certified=false` with provenance `observed_cash_bars_are_not_a_certified_exchange_calendar`. A real post-lock event is still required.

The wave-2 adapter still calls the original signature and therefore continues to use the regular-close assumption. That adapter was not modified.

## Verification

From `schwab_skill/`:

- Baseline before edit: `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_prospective_outcome_readiness.py tests/test_prospective_readiness_adapter_wave2.py tests/test_edge_issuer_receipt_swarm.py` — **50 passed**
- Baseline first-wave capture tests: `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_prospective.py` — **28 passed**
- After edit: `python -m ruff check` and `python -m ruff format --check` on the two owned Python files — pass
- After edit: `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_prospective_outcome_readiness.py tests/test_prospective_readiness_adapter_wave2.py tests/test_edge_issuer_receipt_swarm.py tests/test_edge_prospective.py` — **89 passed**

The original 13 readiness tests still pass with omitted clocks and a 16:05 ET as-of. New adversarial fixtures cover regular-close labeling, same-day 13:05 fail-closed without a verified clock, verified 13:00 early close, verified 16:00 clocks that stay open at 13:05, winter/summer UTC as-of, DST-transition prior close, weekend/holiday non-guessing, malformed/unverified clocks, nonobserved/duplicate/mismatched clocks, future-bar and future-clock leaks, offset `-05:00` clocks, and naive datetime as-of refusal.

Live ledger, read-only, no request: 56 consensus snapshots, 0 events, `real_events_stored=0`, `updated_at=2026-12-29T21:10:27Z`, status `capturing`.

Protected SHA-256 unchanged:

- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `research/out/edge_discovery_dossier.json` `672bae91ae7c1082c99f7615839a37d0a89094c288daf96c243b335211427e8b`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor.

No API requests, data purchases, orders, Schwab calls, `.env` reads, dashboard restarts, commits, calendar downloads, or promotion. Full `validate_all` was not run.

## Limitations

- Exchange-calendar provenance is unresolved. Observed SPY/cash bars are not a certified future or historical NYSE calendar. This pass did not download or import a market calendar.
- Callers that omit `session_clocks`, including the unmodified wave-2 adapter, still use the 16:00 ET regular-close assumption. After 16:00 that assumption can certify that a close has occurred; it does not prove the session was a regular close rather than an earlier close.
- Same-day maturity between 13:00 and 16:00 ET remains uncertified unless a synthetic or later operator-supplied verified clock is provided.
- Zero genuine prospective events. Fixture maturity is not prospective evidence and is not a scored return.
- True issuer release clocks, documented EPS basis, and complete observed session/peer inputs are still absent from the live ledger.
- Report 36 was not on disk and was not reconstructed.
- Running HTTPS 8182 was not restarted.

## Required next action

Keep these files uncommitted. After a genuine post-lock issuer event, persist observed bars and, if same-day or early-close certification is required, verified timezone-aware session clocks. Do not treat fixture clocks or the regular-close assumption as a certified exchange calendar, and do not promote. `plugin_live` stays `regime_v2_only`.
