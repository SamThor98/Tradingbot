# Wave 5b bench-health — Cursor report

Branch: `tb/w5b-bench-health`  
Worktree: `D:\TradingBot_cio_w5b_bench_health`  
Date: 2026-12-31

## Goal

Read-only, $0-spend Ready Bench health panel and API. For every bench name it shows last close versus configured zones, days-to-trim countdown, and whether any of the four pillars flipped since the most recent prior snapshot.

## Files changed

### Core
- `schwab_skill/core/bench_health.py` — bench config loader, zone math, days-to-trim countdown, pillar-flip detection, history persist/load, `compute_bench_health`
- `schwab_skill/.gitignore` — ignore `state/bench_health_history.json`

### API
- `schwab_skill/webapp/routes/bench_health.py` — authenticated `GET /api/bench-health` with `ticker` and `flipped_only`
- `schwab_skill/webapp/main.py` — register router

### Dashboard
- `schwab_skill/webapp/static/modules/benchHealth.js`
- `schwab_skill/webapp/static/panels/benchHealth.js`
- `schwab_skill/webapp/static/benchHealth.css`
- `schwab_skill/webapp/static/index.html`
- `schwab_skill/webapp/static/app.js`
- `schwab_skill/webapp/static/modules/router.js`
- `schwab_skill/webapp/static/modules/researchTabs.js`
- `wiki/frontend-route-contract.md`

### Tests
- `schwab_skill/tests/test_bench_health.py`
- `schwab_skill/tests/js/benchHealth.test.mjs`
- `schwab_skill/tests/test_static_router.py`

## Tests run

Python: `D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m pytest -q` from `schwab_skill/`

| Suite | Result |
|---|---|
| `tests/test_bench_health.py` | 8 passed |
| `tests/test_static_router.py` | 9 passed |
| `tests/test_research_tabs_contract.py` | 9 passed |
| Combined targeted run | **26 passed**, 1 warning, 11.81s |

JS: `node --test tests/js/benchHealth.test.mjs tests/js/router.test.mjs` — **10 passed**, 0 failed (`benchHealth.test.mjs` 4 passed; `router.test.mjs` 6 passed)

Lint: `python -m ruff check` on touched Python files — **All checks passed**

Types: `python -m mypy` on `core/bench_health.py`, `webapp/routes/bench_health.py`, `tests/test_bench_health.py` — **Success: no issues found in 3 source files**

## Behavior notes

- Ready Bench config: `READY_BENCH_CONFIG_PATH` or `schwab_skill/config/ready_bench.json`. If the file is missing, default tickers are `NTCT, KLIC, PLAB, STAA, PEGA, USLM` with unmeasured zone fields.
- Last close comes from `load_cached_bars` and ignores bars after `as_of` (America/Chicago today by default).
- Zone status: `below_stop`, `at_trim_target`, `in_buy_zone`, `near_stop` (within 3% above stop, or between stop and buy-zone low), `above_buy_zone`, or `unmeasured`.
- Percent distances are signed `(level - last_close) / last_close * 100`, rounded, or `None` when unmeasured.
- Countdown prefers `trim_date`, else `earnings_date`. Trading days are a Mon–Fri count. States: `overdue`, `urgent_le_5d`, `upcoming`, `unscheduled`.
- Pillar states reuse the four-pillar snapshot when present, otherwise `score_candidate`. Snapshot key `p4_quality` maps to `p4_inflect`.
- Pillar 4 label loads from `FOUR_PILLARS_CONFIG_PATH`, then `config/four_pillars.json`, then `config/catalyst_tiers.json`, fallback `Business about to inflect`.
- History default: gitignored `schwab_skill/state/bench_health_history.json` (`BENCH_HEALTH_HISTORY_PATH`). Comparison uses the most recent snapshot date strictly before `as_of`. No prior snapshot reports `any_pillar_flipped: false` and `comparison_status: "no_prior_snapshot"`.
- Summary counts: `total`, `flipped_count`, `near_stop_count` (`near_stop` or `below_stop`), `urgent_trim_count` (`overdue` or `urgent_le_5d`).
- Display/research only. No orders, no paid APIs, `$0` LLM spend.

## Caveats

- Live dashboard on `https://127.0.0.1:8182/` was not restarted (hard limit: never run scheduler or uvicorn restarts). UI wiring is covered by static/router/JS tests.
- `config/ready_bench.json` and `config/four_pillars.json` are not on this branch yet; the loader falls back as specified.
- Pillar pass/fail still comes from the existing four-pillar / research-brief scorer on this branch. This slice displays the config-driven Pillar 4 label and does not rewrite Pillar 4 scoring.
- `phase1_progress_signal_gate.json` is not present at `schwab_skill/` in this worktree; only `tests/fixtures/phase1_progress_signal_gate.json` exists. This slice does not change scanner, backtest, scoring, exits, or quality gates.
- `signal_edge_ledger.json` still quotes `plugin_live: regime_v2_only`. This slice does not promote plugins.
- A full `validate_all.py --profile local --strict --skip-backtest` was not requested; verification followed the prompt's targeted pytest/ruff/mypy/node list.
