# 53 — Today red team wave 6

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No branch switch, commit, push, stash, reset, deletion, or force push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

This pass did not re-read the live 8182 process. Report 51 recorded stored prospective evidence as 56 consensus snapshots, 0 verified receipts, 0 real events, `matured_events=null`, readiness `UNMEASURED`.

## Overlap check

Owned files only:

- `webapp/static/modules/cioBriefing.js`
- `tests/js/cioBriefing.test.mjs`
- `tests/js/cioTodayRedteamWave6.test.mjs` (new)
- this report

`tests/js/cioTodayReadinessWave3.test.mjs` was left unchanged; its SHA-256 remained `7f581946b4eb57fdfa4528f0d383cf90c4d1cb2830a75384e69ef3515ab16d78`.

Before overwrite, existing owned files were copied byte-for-byte to `%TEMP%\omega2_today_redteam_wave6_20261229T190046Z_8c22d32d` and SHA-256 matched:

- `cioBriefing.js` `41CF751CEE6F0BB993135811B9C9862838B0CD6DC933BC09BF24682B74C1CD2F`
- `cioBriefing.test.mjs` `A4EFB2571642259791D0A6CF60012BF27C6B6F366DAD69CE1E3FE15B934FB87E`
- `cioTodayReadinessWave3.test.mjs` `7F581946B4EB57FDFA4528F0D383CF90C4D1CB2830A75384E69EF3515AB16D78`

A later XSS-compat edit recopied the then-current owned files to `%TEMP%\omega2_today_redteam_wave6_pre_xss_20261229T190239Z_208047ba`.

The first-paint company href with encoded lead ticker was preserved. Panel, Research Desk, adapter, routes, `index.html`, CSS, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, `agentMonitor.js`, ledgers, plugin modes, and `.env` were not edited. Report 51 was read. Reports 26–37 were read.

## Implemented

Today renderer only. Seven CIO answers remain. No order path was added.

### RT5-01 — exact internal href allowlist

`allowCioHref()` accepts only:

- `/?screen=operations&section=scan`
- `/?screen=research&section=portfolio`
- `/?screen=diagnostics&section=health`
- `/?screen=operations&section=inbox`
- `/?screen=diagnostics&section=decision`
- `/?screen=research&section=edge`
- `/?screen=research&section=company&ticker=<TICKER>` when `<TICKER>` matches `^[A-Z][A-Z0-9.\-]{0,9}$`

`javascript:`, `data:`, protocol-relative, off-origin, extra query params, and unbound company tickers render unavailable text with no `href`. Readiness uses the same allowlist and defaults a missing href to the Edge alias.

### RT5-05 — backend ticker bound

Lead ticker is accepted only after uppercase match against the backend company regex. Invalid names are not used as `brief.lead` and do not enter the company href. The first valid later ticker may become the lead. If every stored name is invalid, opportunity stays on the scan alias and rank stays Unknown. The rejected stored name is still escaped in the answer so markup cannot become a link. First paint still emits `/?screen=research&section=company&ticker=BRK.B` for a valid `BRK.B`.

### RT5-03 — aware valid clocks

Today clocks now use the inbox aware-ISO rule. Date-only, naive, impossible, and malformed values stay Unknown. Age/freshness is computed only from a timezone-aware valid timestamp. Stored portfolio `as_of: null` still prints `null`.

### RT5-02 — fixture maturity is not genuine readiness

Genuine measurable/matured display prefers `real_measurable_events` / `real_matured_events` when those keys exist, including explicit null. If those keys are absent and `fixture_events > 0` or fixture-specific maturity keys are positive, old mixed `measurable_events` / `matured_events` are rejected as Unknown. If `real_events` is stored `0` and mixed totals are positive, those mixed totals are also rejected. Fixture counts are named separately when present. Stored real-only `0` still prints `0`. Null stays Unknown. Today does not print peer readiness, synthetic or otherwise.

Concurrent adapter source, read only in this pass, now publishes real-only `measurable_events` / `matured_events`, the additive real aliases, and separate fixture maturity keys. This UI remains defensive against older mixed payloads.

## Verification

From `schwab_skill/`, Cursor Node helper, offline fixtures only:

```powershell
node --check webapp/static/modules/cioBriefing.js
node --test tests/js/cioBriefing.test.mjs tests/js/cioTodayTruthWave2.test.mjs tests/js/cioTodayReadinessWave3.test.mjs tests/js/cioTodayRedteamWave6.test.mjs tests/js/cioDeskSwarmAudit.test.mjs
```

Result: **61 passed, 0 failed**. That is 14 CIO briefing tests, 5 wave-2 panel tests, 11 wave-3 Today readiness tests, 11 new wave-6 tests, and 20 swarm-audit tests.

Covered wave-6 cases: seven answers and no order path; default href allowlist; javascript/data/protocol-relative/off-origin rejection; readiness href allowlist; backend ticker regex; escaped markup names that never become company hrefs; aware/impossible/naive clocks; mixed fixture maturity rejected; explicit real-only keys; stored zero versus Unknown.

Ruff was not applicable: this pass wrote no Python. Full `validate_all` was not run. No live request was made.

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted or visually inspected. Source and Node fixtures are the evidence for this pass. **Live UI is not verified.**
- The running process may still serve an older JS bundle until an operator restart.
- Adapter and Research Desk files were not edited here. Edge fixture/peer rendering remains outside this ownership.
- Panel `panels/cioBriefing.js` was not edited. Failed-feed hrefs remain the existing health alias, which is on the allowlist.
- Zero genuine prospective events. Fixture clocks are not measured alpha.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled 8182 restart, remeasure Today hrefs, invalid lead tickers, naive as-of clocks, and fixture-versus-real readiness copy. Do not promote.
