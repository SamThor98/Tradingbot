# Project Apex — QA report (waves 1–2)

## Automated

- `python -m ruff check core/job_heartbeat.py execution.py` — pass
- Cursor Node `node --test` on `format`, `todayBoot`, `morningNote`, `landingTrust`, `percentUnits`, `scanTable` — pass
- `python -m pytest -q tests/test_job_heartbeat.py tests/test_static_router.py tests/test_scan_triage_table_width_contract.py tests/test_protective_orders.py tests/test_scan_to_execute.py::TestKillSwitch` — pass
- `python scripts/validate_all.py --profile local --strict --skip-backtest` — **fail** at `validate_docs_governance` on pre-existing wiki frontmatter (`wiki/backtester-tab-review-2026-12-22.md` missing `source`)

System `node` is not on PATH. JS tests were run with Cursor’s helper Node. `tests/test_js_unit.py` skips without `node` on PATH.

## Browser (8182)

Verified after restart:

- Today chip: **Scan blocked**, not “Scan · ok”
- Morning note: “No candidate while entries are blocked.”
- Scan table title: **Scan blocked.** Empty copy names the regime reason
- Research alerts: **—** / “awaiting portfolio” while the book is unloaded
- System: **Cannot trade** / **FIX BLOCKERS** after health resolves, with the regime blocker listed
- Background: ivory `rgb(245, 241, 232)`

Not fully verified: 3840/2560/1440/768/390 matrix, keyboard-only pass, dark theme, Intel loaded tables, Backtest result charts after load.

## Adversarial

- Regime-blocked last scan: UI now distinguishes blocked from valid zero. Live payload: `scan_blocked=1`, reason `bear_regime_spy_below_200sma`, `signals_found=0`, `data_quality=ok`.
- Unreadable kill switch: unit test asserts BUY is blocked and no order is posted.
- Disconnected broker, rate limits, DB error, interrupted backtest: not re-simulated this wave.

## Rollback

Restore from `backups/pre_apex_20261228/` for `app.js`, `index.html`, `readability.css`, and `webapp/main.py`. Also revert:

- `schwab_skill/core/job_heartbeat.py`
- `schwab_skill/execution.py`
- `schwab_skill/webapp/static/modules/format.js`
- `schwab_skill/webapp/static/modules/todayBoot.js`
- `schwab_skill/webapp/static/modules/morningNote.js`
- `schwab_skill/webapp/static/modules/landingTrust.js`
- `schwab_skill/webapp/static/panels/scanTable.js`
- `schwab_skill/webapp/static/panels/threeMindsPaper.js`
- related tests

Restart `python scripts/start_local_dashboard.py --no-pull` after Python rollbacks.

## Wave 2

- `python -m pytest -q tests/test_protective_orders.py tests/test_job_heartbeat.py tests/test_landing_trust_contract.py tests/test_backtest_leaderboard.py tests/test_scan_to_execute.py::TestKillSwitch` — pass
- `python scripts/validate_docs_governance.py` — 0 errors after adding `source` to `wiki/backtester-tab-review-2026-12-22.md`
- `python scripts/validate_all.py --profile local --strict --skip-backtest` — docs governance pass; **fail** at `validate_typecheck_ratchet` (10 pre-existing mypy errors)
- Live `/api/status` now returns `diagnostics_summary.scan_outcome=blocked`
- Repeat `/api/health/deep` 21 ms after a 1.39 s first probe; repeat heartbeat ~18 ms
- Today after deferred boot: **Scan blocked**, gates “scan blocked before quality/VCP evaluation”, funnel “Scan blocked before the universe was screened.”
- Today boot no longer requests `/api/government-news` or `/api/job-heartbeat`
- Empty scan wrap height measured 70 px after the blocked last scan hydrated
- Integrity line: “Quality gates were not evaluated.”
