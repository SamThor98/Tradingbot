# 27 - Prospective outcome-readiness clocks

Date: 2026-12-29. Status: **UNMEASURED / NO PROMOTION**. Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stashes were preserved. No overlapping outcome-readiness module existed before this pass.

## Overlap check
- Branch was already `dot/cio-evidence-readiness-20261229`.
- Prior uncommitted work covers capture, eligibility clocks, receipts, and desk labels (reports 22-26). Those files were left untouched.
- No existing `*outcome_readiness*` module, test, or report 27 was present. Scope did not collide, so implementation proceeded with new files only.

## Implemented
New files only:
- `research/edge_prospective_outcome_readiness.py`
- `tests/test_edge_prospective_outcome_readiness.py`
- `validation_artifacts/omega2/prospective_outcome_readiness_20261229.json`

The module classifies **candidate**, **eligible**, **measurable**, and **matured** from observed cash sessions. It does not score live or historical returns.

Locked clocks used without replacement:
- E1 fill: open of the first executable session, counting that session as session 1.
- M1 same-clock fill: open of session 6, counting the first executable session as session 1. Primary same-clock hold is 20 sessions from the session-6 open.
- Horizons: 5 / 20 / 40 / 65 observed cash sessions.
- A session close is usable only at or after 16:00 America/New_York. Bars after the as-of clock are ignored. Future sessions are not inferred.

Fail-closed cases: missing bars, stale prices, duplicate sessions, as-of boundaries, right-censoring when ticker bars end inside an observed horizon, and peer-input feasibility (same first-executable week, sector ETF, 50-day dollar-volume quintile, no qualifying surprise). Missing peers are not invented.

Holdout: availability must be strictly after `2026-12-29T19:12:00Z`. Examined 2015-01-02 through 2026-12-28, including 2020-2026, is contaminated development and is not labeled holdout. Fixture readiness is not prospective evidence.

## Verification
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_prospective_outcome_readiness.py`: **13 passed**.
- `python -m ruff check` and `python -m ruff format --check` on the two new Python files: pass.
- Synthetic measurement, fixture only, returns not scored:
  - After the 20th observed cash session close, E1 early-entry 20-session is matured; M1 same-clock 20-session is still pending because session-6 entry needs five later observed sessions.
  - After the 25th observed cash session close, both primary 20-session books are matured on the synthetic fixture. Stage `matured`. `returns_scored=false`. `primary_endpoint=null`.
- Live ledger read-only: 56 consensus snapshots, 0 events, `real_events_stored=0`, updated `2026-12-29T21:10:27Z`.
- Protected SHA-256 unchanged:
  - preregistration `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
  - amendment `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
  - evidence ledger `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
  - `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
  - `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)
  - cycle-2 dossier `672bae91ae7c1082c99f7615839a37d0a89094c288daf96c243b335211427e8b`

No API requests, data purchases, orders, Schwab calls, `.env` reads, dashboard restarts, commits, or promotion.

## Remaining blockers
- Zero real prospective events. Stored snapshots remain provisional / undocumented basis until issuer-level reconciliation.
- True release clocks, comparable adjusted EPS, and availability receipts are still required before an event can become measurable.
- SPY bars are not a certified future exchange calendar. This module refuses to invent sessions, so maturity waits on observed closes.
- Current membership is partial PIT; sector map is not PIT GICS. Live peer matching is not wired.
- Outcome accumulation is not appended to the live ledger. Desk `pending_outcomes` still means “no outcomes field,” not cash-session maturity.
- Regular 16:00 ET close is assumed; early closes are not inferred.
- Running HTTPS 8182 was not restarted. This pass did not score returns, change thresholds, or authorize promotion.

Next required action: keep capturing under the signed $0 plan, then apply this readiness clock only after a genuine post-lock event has observed bars. Do not treat fixture maturity as a holdout result.
