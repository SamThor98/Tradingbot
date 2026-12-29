# 19 — CIO Brain pass

Date: 2026-12-29. Status: **DEVELOPMENT / NO PROMOTION**.

The dashboard at `https://127.0.0.1:8182/` was not restarted. No plugin mode, `.env` value, ledger, phase-1 gate, or canonical `.backtest_results.json` was changed. No live order was placed. Operator-owned dirty files were preserved. `webapp/static/app.js`, `webapp/static/panels/threeMindsPaper.js`, `webapp/static/panels/agentMonitor.js`, and `scripts/refresh_backtest_bars.py` were not edited this pass. Protected hashes still match the lock: `app.js` `755b4e51…6e50`, `threeMindsPaper.js` `a299d2cc…9f38`, `agentMonitor.js` `1f92b83b…b842`, `refresh_backtest_bars.py` `e0cd4ebc…3725`.

Ledger quotes, unchanged (`signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`):

- `plugin_live`: `regime_v2_only`
- floors: PF mean ≥ 1.20 and worst-era PF ≥ 1.00
- signed capped replay: PF mean 1.2137 / worst era 1.1054

`phase1_progress_signal_gate.json` (sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`) still ranks `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

HEAD is `4cf3b7bde1f0a86e20e3b26a98fb3d17646be508`. Disk identity after this pass: `4cf3b7bde1f0+dirty.09f4ec01e1ee`. Live process identity is still tree `4a98702b4640`, revision `4cf3b7b`, started `2026-12-29T16:39:24Z`. CSS/JS on 8182 are current because static files are served no-cache. Python routes on the live process are not.

## Verdict

Today now opens with a measured CIO briefing. Research dark theme, holdings fold, filing excerpts, company `?ticker=` drill, and Intel elapsed loading are verified on the live static assets. Research list speedups and `/api/status?view=summary` are on disk and measured with an isolated TestClient; they stay **BLOCKED** on live 8182 until a controlled operator restart.

This pass is not visual complete, engineering complete, research qualified, release authorized, or live verified.

Stage 2b was **not remeasured**. Cycle 18 recorded **HISTORICAL** 225/229 = 98.3%. Authority still **blocks** release: `inspect_effective_config.py --strict` exit 1 on unsigned `QUALITY_GATES_MODE=soft` and unsigned `PTS_52W_CAP_MODE=live`. The operator 2×2 cells remain **HISTORICAL** and all miss 1.20/1.00. Plugin LIVE stays blocked.

## Identities

| Surface | Identity |
|---|---|
| Live `/api/health` | revision `4cf3b7b`, tree `4a98702b4640`, started `2026-12-29T16:39:24Z` |
| Disk `build_runtime_identity().public()` | `4cf3b7bde1f0+dirty.09f4ec01e1ee` |
| Video | `C:\Users\Sam Thoresen\Videos\RecForth\20261229114103.mp4`, 130.16 s, 1920×1080. Audio track present; no local decoder/transcriber. |
| Evidence | `validation_artifacts/cio_brain_20261229T1749Z/` |

## Video baseline versus current app

Walkthrough gaps that were still present at session start: Research Brief/Map/Screener stuck on “Loading measured rows…”; mixed ivory Research page with dark cards; raw 8-K dump; Today landing did not answer the seven CIO questions; holdings below the fold; Intel wait with no elapsed clock.

Current live UI after this pass:

- Today CIO briefing answers the seven questions from scan summary, portfolio, pending, health/deep, and validation status. Missing clocks stay Unknown.
- Research light and dark share one background. Rail labels are readable. Notes/Library/Guide appear once.
- Portfolio first holding row is on screen at the operator viewport without scrolling.
- Filing changes collapse to a stored excerpt.
- `?ticker=UFPT` opens the company file.
- Intel shows stale-cache refresh with elapsed seconds.

Live Research Brief still uses the old Python process. Isolated candidate brief after cache: 0.044 s. Isolated cold brief: 14.129 s, then 8.327 s. Live `/api/status` remains 961,363 B because `app.js` still polls the full default.

## Performance

| Probe | Live 8182 (old Python) | Isolated TestClient (disk tree) |
|---|---:|---:|
| `/api/status` | 961,363 B / 0.049 s | 961,363 B / 0.325 s |
| `/api/status?view=summary` | 961,363 B, view ignored | **10,387 B** / 0.016 s |
| `/api/research-desk/brief` cold | ~25 s at session start | 14.129 s |
| `/api/research-desk/brief` warm | not live-remeasured after restart | 0.044 s |
| `/api/research-desk/map` | ~24 s at session start | 11.587 s cold / 12.535 s second call |
| `/api/research-desk/screener` | 0.7 s after cache | 0.258 s |

`cockpit.js` now requests `/api/status?view=summary`. The protected `app.js` poll is an unapplied proposal: `docs/apex/omega2/19_appjs_status_summary_proposal.md`.

## Gap register

| ID | Sev | Symptom | Verdict | Remaining |
|---|---|---|---|---|
| CIO-01 | P1 | Today did not answer the seven CIO questions | PASS on live static | Scan/portfolio as-of still Unknown when the payload omits it |
| CIO-02 | P1 | Research list views blocked on live bar fetches and cold heatmap | BLOCKED live / PASS isolated | Needs operator restart |
| CIO-03 | P1 | Option symbols polluted holding bar maps | PASS isolated | Live Python still old |
| CIO-04 | P1 | Dark Research used ivory page + dark cards | PASS live | — |
| CIO-05 | P1 | Filing intel dumped raw 8-K text | PASS live | Floor-screen floats still unformatted |
| CIO-06 | P1 | Holdings below the fold | PASS live | KPI strip still tall; first row now visible |
| CIO-07 | P1 | Company deep link ignored `?ticker=` | PASS live | Chart last print and daily close can differ |
| CIO-08 | P1 | `/api/status` ~961 KB | BLOCKED live | Default stays full; `app.js` proposal unapplied |
| CIO-09 | P2 | Research/Intel loaders had no elapsed clock | PASS live | Intel first compute still tens of seconds |
| CIO-10 | P0 | Plugin LIVE / promotion | BLOCKED | Ledger `regime_v2_only`; 2×2 historical miss |
| CIO-11 | P0 | Authority / Stage 2b | BLOCKED | inspect_effective_config exit 1; Stage 2b not remeasured |
| CIO-12 | P2 | Audio walkthrough | UNMEASURED | mp4a present; no local decoder |
| CIO-13 | P2 | Duplicate rail Notes/Library/Guide | PASS | Live DOM shows one of each; video duplicate was likely the recorder overlay |
| CIO-14 | P1 | Decision inbox / paper decision record | UNMEASURED | Pending queue exists; no new journal was added |
| CIO-15 | P2 | `/api/status` poll in `app.js` | BLOCKED | Protected path |

## CIO coverage today

| Capability | Real now | Fixture / isolated | Not implemented | Blocked |
|---|---|---|---|---|
| Situational awareness | CIO briefing, stale scan, validation fail, health | — | Regime transmission essay | Live Python identity |
| Discovery | Scan table, Brief, Map, Screener | Isolated desk routes | Full coverage claim | Restart for list speed |
| Research / thesis | Company file, filings excerpt, notes | — | Bear thesis ledger | — |
| Portfolio and risk | Holdings table, risk tab | — | Scenario book | Book P/L Unknown |
| Catalysts | Scorecard / retest / filings | — | Empty journal stays empty | — |
| Decision inbox | Pending queue link | — | Acknowledge/defer store | No live orders |
| Investment committee | Existing agent folds | — | Durable disagreement log | — |
| Evidence / backtests | Backtest home labels PF 1.01 as one window, not LIVE-ready | — | Multi-era rerun | Canonical backtest untouched |
| Provenance | Unknown clocks stay Unknown | — | Portfolio as-of | — |
| Operations | System HEALTH DEGRADED, validation Fail | Isolated status summary | — | Restart |

## Tests

| Command | Result |
|---|---|
| `python -m ruff check .` | pass |
| `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_desk.py tests/test_status_summary.py tests/test_research_tabs_contract.py tests/test_static_router.py tests/test_omega2_cache_versioning.py` plus scan-status summary | 70 passed |
| `python -m pytest … tests/test_scan_to_execute.py::TestHealthAndStatus` | 8 passed |
| `node --test tests/js/*.test.mjs` | 259 passed |
| `python scripts/validate_typecheck_ratchet.py` | PASS, `current_errors=0 baseline_max=0` |
| `python scripts/inspect_effective_config.py --strict` | exit 1 |
| `python scripts/validate_all.py --profile local --strict --skip-backtest` | exit 1 at typecheck on the first run (`tests/test_status_summary.py` mypy index). After the test fix, typecheck passed. Full aggregate was not rerun. |
| `python scripts/validate_backtest.py` | **not run**. It writes canonical `.backtest_results.json`. |

The first `validate_all` run executed `healthcheck.py`, which printed that a Discord heartbeat was sent. That was not requested. Later checks did not rerun healthcheck.

## Changed files

- `webapp/routes/research_desk.py`, `webapp/routes/tenant_research_desk.py`
- `webapp/main.py`, `webapp/tenant_dashboard.py`
- `webapp/static/index.html`, `webapp/static/readability.css`
- `webapp/static/modules/cioBriefing.js`, `webapp/static/panels/cioBriefing.js`
- `webapp/static/modules/filingIntel.js`, `webapp/static/modules/researchDesk.js`
- `webapp/static/panels/researchDesk.js`, `webapp/static/panels/positionIntel.js`, `webapp/static/panels/cockpit.js`
- tests and wiki pages listed in the session diff
- unapplied: `docs/apex/omega2/19_appjs_status_summary_proposal.md`

## Operator brief

Top five improvements now visible without restart: CIO briefing on Today; Research dark theme; holdings above the fold; filing excerpts; company ticker deep link.

Demo: open `https://127.0.0.1:8182/`, read the seven briefing answers, open UFPT from the briefing, switch Research to dark, confirm JAKK is on the first portfolio screen, open Quick check filings and expand a stored excerpt.

Remaining decisions, in dependency order:

1. Controlled dashboard restart, then remeasure live `/api/research-desk/brief`, `/api/status?view=summary`, and runtime identity `09f4ec01e1ee`.
2. Sign or reject unsigned `QUALITY_GATES_MODE=soft` and `PTS_52W_CAP_MODE=live`.
3. Stage 2b population decision.
4. Whether to apply the `app.js` status-summary proposal.
5. Plugin LIVE remains blocked.

Rollback: revert the files listed above. Do not reset operator-owned dirty hunks. No restart was performed, so live Python rollback is unnecessary.

Post-restart validation: confirm `/api/health` tree equals disk `09f4ec01e1ee`; `/api/status?view=summary` drops below 20 KB; Research Brief returns in under 2 s on a warm cache; CIO briefing still loads. Rollback criterion: identity mismatch, briefing invents a clock, or holdings disappear from the first Research screen.

No-promotion: DEVELOPMENT only. `plugin_live` stays `regime_v2_only`.
