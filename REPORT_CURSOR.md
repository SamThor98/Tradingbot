# WAVE 6 dataops report

Branch: `tb/w6-dataops`  
Worktree: `D:\TradingBot_w6_dataops`  
Live install `D:\TradingBot` and ports 8000 / 8182 / 8183 / 8765 were not used.

## What I built

Wave-6 research streams now have disabled-by-default scheduler jobs and a read-only Data Health screen.

- Minute tick in `schwab_skill/main.py` calls `tick_dataops`, matching the Filing Intel Chicago-clock pattern.
- Each stream stays off until its `DATAOPS_*_ENABLED` flag is true. Flags default false. Live scheduler was not restarted and live config was not changed.
- Refresh callables are import-guarded against `docs/platform/data_api.md`. A missing sibling module records `unavailable` / `no data yet` and invents no rows.
- Cadence (America/Chicago): Form 4 weekdays 18:20, 13F 16 Feb/May/Aug/Nov 18:30, XBRL Sundays 18:30, FINRA short interest 15th and month-end 18:25, earnings weekdays 18:10, FRED daily 18:05, sector strength weekdays 18:35, universe precompute weekdays 18:40. Weekday 15:00–16:45 CT blackout skips the tick.
- `GET /api/data/health` is read-only. The System Ready lane shows last refresh, row count, cadence color, last error, and next run for the eight wave-6 streams plus Filing Intel, companyfacts, and macro canonical.

## Files

- `docs/platform/data_api.md`
- `schwab_skill/docs/platform/data_api.md`
- `schwab_skill/config.py`
- `schwab_skill/env.example`
- `schwab_skill/main.py`
- `schwab_skill/core/dataops_jobs.py`
- `schwab_skill/core/data_stream_health.py`
- `schwab_skill/webapp/routes/data_health.py`
- `schwab_skill/webapp/main.py`
- `schwab_skill/webapp/static/index.html`
- `schwab_skill/webapp/static/app.js`
- `schwab_skill/webapp/static/panels/dataHealth.js`
- `schwab_skill/webapp/static/data-health.css`
- `schwab_skill/webapp/static/modules/router.js`
- `schwab_skill/webapp/static/modules/systemLanes.js`
- `schwab_skill/tests/test_dataops_jobs.py`
- `schwab_skill/tests/test_data_stream_health.py`
- `schwab_skill/tests/test_static_router.py`
- `schwab_skill/tests/js/dataHealth.test.mjs`
- `schwab_skill/tests/js/systemLanes.test.mjs`
- `wiki/frontend-route-contract.md`

## Tests

- `python -m ruff check` on touched Python: passed
- `python -m ruff format --check` on touched Python: passed
- `node --test tests/js/dataHealth.test.mjs tests/js/router.test.mjs tests/js/systemLanes.test.mjs tests/js/jobHeartbeat.test.mjs`: 15 passed
- Targeted Python tests (`test_dataops_jobs.py`, `test_data_stream_health.py`, `test_static_router.py`, `test_system_lanes_contract.py`): 26 passed when invoked directly. `python -m pytest` collection hung on filesystem `stat` under machine-wide load, so the same test functions were executed with pytest's monkeypatch helper.
- Ephemeral UI check on `http://127.0.0.1:56025/?screen=diagnostics&section=data-health`: Data Health rendered 11 streams, Form 4 showed `No data yet` / `Off`, Refresh kept 11 rows. Stub served raw `index.html`, so the import-map placeholder logged a parse error; the Data Health panel still loaded.

## Open issues

- Sibling refresh modules (`core.platform_data`, `core.secdata.*`, `core.mktdata.*`, `core.feature_store`) are not in this worktree yet. Enabled jobs fail closed until those land.
- Flags remain off. The live scheduler was not restarted.
- `schwab_skill/phase1_progress_signal_gate.json` is not present at the repo path in this worktree; this slice did not change scanner, scoring, exits, or quality gates.
- Plugin LIVE stays as recorded in `signal_edge_ledger.json` (`plugin_live`: `regime_v2_only`). This slice did not recompute profit factors.
