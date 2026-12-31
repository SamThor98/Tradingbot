# Wave 5b pillarscreen — Cursor report

Branch: `tb/w5b-pillarscreen`  
Worktree: `D:\TradingBot_cio_w5b_pillarscreen`  
Date: 2026-12-31

## Goal

Daily four-pillar candidate screener that merges capital-flow scan names, Ready Bench tickers, and optional `FOUR_PILLAR_TICKERS`, ranks them from local research briefs plus catalyst tiers, and feeds the Ready Bench desk. Discord stays disabled by default.

## Files changed

### Core
- `schwab_skill/core/four_pillar_screener.py` — universe merge, scoring, ranking, bench feed, snapshot persist/load/filter, Discord payload + silence-rule sender
- `schwab_skill/scripts/run_four_pillar_screen.py` — read-only CLI; refuses 3:00-4:45 PM CT; never sends Discord
- `schwab_skill/.gitignore` — ignore `state/four_pillar_candidates.json`

### API
- `schwab_skill/webapp/routes/four_pillar_screener.py` — `GET /api/four-pillar-screener`, `POST /api/four-pillar-screener/run` (409 on close blackout; never sends Discord)
- `schwab_skill/webapp/main.py` — register router

### Dashboard
- `schwab_skill/webapp/static/modules/fourPillarScreener.js`
- `schwab_skill/webapp/static/panels/fourPillarScreener.js`
- `schwab_skill/webapp/static/fourPillarScreener.css`
- `schwab_skill/webapp/static/index.html`
- `schwab_skill/webapp/static/app.js`
- `schwab_skill/webapp/static/modules/router.js`
- `schwab_skill/webapp/static/modules/researchTabs.js`
- `wiki/frontend-route-contract.md`

### Tests
- `schwab_skill/tests/test_four_pillar_screener.py`
- `schwab_skill/tests/js/fourPillarScreener.test.mjs`
- `schwab_skill/tests/test_static_router.py`

## Tests run

Python: `D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m pytest -q` from `schwab_skill/`

| Suite | Result |
|---|---|
| `tests/test_four_pillar_screener.py` | 11 passed |
| `tests/test_capital_flow_scanner.py` | 18 passed |
| `tests/test_research_briefs.py` | 18 passed |
| `tests/test_catalyst_tiers.py` | 18 passed |
| `tests/test_static_router.py` | 9 passed |
| Combined targeted run | **74 passed**, 2 warnings, 536.12s |
| `tests/test_research_tabs_contract.py` (tabs changed) | 9 passed |

JS: `node --test tests/js/fourPillarScreener.test.mjs` — **4 passed**, 0 failed

Lint: `python -m ruff check` on touched Python files — **All checks passed**

Types: `python -m mypy` on `core/four_pillar_screener.py`, `webapp/routes/four_pillar_screener.py`, `scripts/run_four_pillar_screen.py`, `tests/test_four_pillar_screener.py` — **Success: no issues found in 4 source files**

## Behavior notes

- Candidate universe: top 40 flow-scan rows by composite/flow score, Ready Bench (`READY_BENCH_CONFIG_PATH` or `config/ready_bench.json` or default `NTCT,KLIC,PLAB,STAA,PEGA,USLM`), plus `FOUR_PILLAR_TICKERS`.
- Pillar 3 uses `classify_catalyst_tier` and `enforce_pillar3_tier_gate`. Tier 3/4 cannot pass Pillar 3.
- Rank order: instant-pass failed last, then pillars passed, all-four pass, Tier 1 then Tier 2, flow score, ticker.
- `bench_feed` includes names with >= 3 pillars or already on the bench.
- Snapshot default: gitignored `schwab_skill/state/four_pillar_candidates.json` (`FOUR_PILLAR_SCREENER_OUTPUT`).
- Discord: `FOUR_PILLAR_DISCORD_ENABLED` defaults off. Even with `DISCORD_WEBHOOK_URL` set, sends return `{"sent": false, "enabled": false, "reason": "disabled_by_default_silence_rule"}` and make zero HTTP calls. Webhook URL is never logged.
- Display/research only. No orders, no paid APIs, `$0` LLM spend.

## Caveats

- Live dashboard on `https://127.0.0.1:8182/` was not restarted (hard limit: never run scheduler or uvicorn restarts). UI wiring is covered by static/router/JS tests.
- `phase1_progress_signal_gate.json` is not present at `schwab_skill/` in this worktree; only `tests/fixtures/phase1_progress_signal_gate.json` exists. This slice does not change scanner, backtest, scoring, exits, or quality gates.
- `signal_edge_ledger.json` still quotes `plugin_live: regime_v2_only`. This slice does not promote plugins.
- A full `validate_all.py --profile local --strict --skip-backtest` was not requested; verification followed the prompt's targeted pytest/ruff/mypy/node list.
