# 32 — Today CIO truth wave 2

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Dirty files and `stash@{0}: pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

## Overlap check

Owned files only:

- `webapp/static/modules/cioBriefing.js`
- `webapp/static/panels/cioBriefing.js`
- `tests/js/cioBriefing.test.mjs`
- `tests/js/cioTodayTruthWave2.test.mjs` (new)
- this report

Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_today_truth_wave2_20261229T182546240` and SHA-256 matched:

- `cioBriefing.js` module `026700500C020B523AA7BEAEC24FD570C1B703339494BF18435AFD2DF697568A`
- `cioBriefing.js` panel `D500A6135DFDE2051194C0B55C498A44E295D306F56CE51C6396027C3C035A5C`
- `cioBriefing.test.mjs` `9ADD7809FFEC9ACB2203A026B8E94B50AE7C98A62764081B13BCFDFF325C71DF`

`index.html`, Research Desk, scanner, backtest, scoring, exits, quality gates, `threeMindsPaper.js`, `agentMonitor.js`, ledgers, plugin modes, and `.env` were not edited.

## Reproduced defects, then fixed

Independent Node probes on the pre-edit disk reproduced report 29:

| ID | Pre-edit observation | Post-edit observation |
|---|---|---|
| UX-01 | `2 positions. Book value $0.` when `total_market_value` was `null` | `Book value Unknown`. Stored `0` still prints `$0`. |
| UX-02 | `signals_count: null` and `signals_found: ""` printed `Qualified names: 0` | Both print `Unknown`. Stored `signals_found: 0` still prints `0`. Booleans, negatives, and non-integers also stay Unknown. |
| UX-03 | Failed pending feed became `pending: []` and answered `No pending approvals are stored.` | Pending / portfolio / scan answers say the feed is unavailable. |
| UX-04 | Panel had no generation guard; a late OLD refresh overwrote NEW | `_cioBriefingGen` drops the stale paint. |
| UX-09 | Payload budget `120s` still said `older than the 3600s freshness budget` | Stale copy uses the payload budget. |

Quote and portfolio clocks now distinguish unknown from stale. A missing quote `as_of` stays Unknown and is not labeled stale. `quote_ok: false` with no clock is a failed probe, not a stale quote. Health-deep cache stale remains a different clock.

## Implemented

Renderer (`modules/cioBriefing.js`):

- Counts accept only safe nonnegative integers. Amounts accept only finite numbers. `null`, blank, booleans, and nonfinite values stay Unknown.
- Optional `feeds` status keeps the renderer backward compatible when omitted.
- Failed scan, portfolio, and pending feeds change the seven answers to unavailable rather than empty-book copy.
- `cioBriefingHtml(brief)` still renders the original contract. Optional `{ state, retry, retryDisabled }` adds `role="status"` / `role="alert"` and an explicit Retry control.
- `shouldApplyCioBriefingGen` matches the desk generation-helper pattern.

Panel (`panels/cioBriefing.js`):

- Passes feed status. Does not substitute `[]` or `{}` for a failed pending, portfolio, or scan call.
- Generation guard drops out-of-order refreshes.
- Partial failure sets `data-state="partial"`. All five feeds failing sets `data-state="error"`.
- Loading keeps `aria-busy="true"`. Success, partial, and error clear it.
- Retry is an explicit button click, capped at 3 user retries, then disabled with navigate/reload copy. No automatic retry loop.
- Existing endpoints, timeouts, failed-feed item, and opportunity ticker patch are unchanged. No trade controls were added.

## Verification

Pre-fix fixture run, Cursor Node helper:

```powershell
node --test tests/js/cioBriefing.test.mjs tests/js/cioTodayTruthWave2.test.mjs
```

Result: **5 passed, 11 failed**. Failures matched the reproduced UX-01/02/03/04/09, unknown-vs-stale, and missing Retry/error-state defects.

Post-fix:

```powershell
node --test tests/js/cioBriefing.test.mjs tests/js/cioTodayTruthWave2.test.mjs tests/js/cioDeskSwarmAudit.test.mjs tests/js/todayBoot.test.mjs
```

Result: **41 passed, 0 failed**. That is 12 CIO briefing tests, 5 wave-2 panel tests, 20 swarm audit tests, and 4 Today boot tests.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor.

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, or promotion. Full `validate_all` was not run.

## Remaining blockers

- The running `https://127.0.0.1:8182/` process was not restarted or visually inspected. Source and Node fixtures are the evidence for this pass.
- Report 29 items UX-05 through UX-08 and UX-10 through UX-22, except UX-09, remain outside this ownership.
- UX-22 remains: the opportunity href is patched after first paint.
- Identical in-flight Today GETs can still share one `api.get` request. The generation guard still drops a late paint after a newer refresh starts.
- Prospective evidence readiness is still on Research → Edge, not Today.
- Plugin LIVE stays blocked at `regime_v2_only`.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure Today missing-vs-zero, failed-feed unavailable copy, Retry, and a late Refresh. Do not promote.
