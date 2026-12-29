# Project Apex — Wave V evidence package

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/`. No live orders were placed.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 top measured row remains `control_legacy` PF mean 1.089 / worst era 0.903. Empty books are not a profit factor.

The application is **not** production-ready.

## Visual inspection (local 8182)

| Screen | Theme / density | Viewport | Observation |
|---|---|---|---|
| System | Dark / Compact | 390×844 | After health settle: FIX BLOCKERS. KPI grid visible, two columns `154px 154px`, height 290. Cached news `data-state=partial`. Retest `partial`. |
| Research | Dark / Compact | 390×844 | KPI grid `169px 169px`. First visible JAKK row y=673 of 844. Portfolio DATA tile `Unknown` when provenance as-of is missing. |
| Intel | Dark / Compact | 390×844 | Ticker input 128×38. Cached intel label `3m ago · position intel · cache 3m` with `data-freshness=unknown`. |
| Five screens | light/dark × comfortable/compact | 8 widths | Document `overflowX` false in all 160 combinations. Artifact: `validation_artifacts/wave5_viewport_matrix.json`. |

## Paper book

Live `GET /api/three-minds-paper` reads `research/out/three_minds_paper.json` only. Snapshot writer calls `score()` → `run_clean_replay`.

Quoted snapshot: `status=recording`, `n_closed=0`, `profit_factor=null`, `signals=0`, `last_bar=2026-12-24`, `fill_model=next_open_entry_gap_open_else_next_open`, `methodology_version=clean_replay_v1`. Empty book is not a PF. Disk `read_snapshot` now coerces empty-book PF `0` to `null`; the live process was not restarted. us_all stock bars still end 2026-12-18.

## Data coverage

Independent recount of `data/sp500_pit_ticker_start_end.csv` versus exact `{TICKER}.parquet` names:

- 1262 spells, 737 ended unique
- any local exact bars: 551 with bars / 186 missing
- union full ended-spell cover: 81
- Wave IV compact-only 405/332 remains true for compact_eod ∪ eod_extra

RDS.A vs RDS-A was not counted as coverage. No bars were downloaded.

## Performance

Live process started before later compact edits and was not restarted.

- Disk `compact_hub_payload` of the live hub payload: 57,545 decoded. Board keeps 55 qualified rows with `profit_factor_net`, `total_trades`, and horizon `years` / `available` / `existing_run_id`. 50 KB not met.
- Warm p50/p95 after one warmup from the earlier pass: government-news 0.050/0.073 s; retest-status 0.053/0.066 s; health/deep 0.113/0.234 s; position-intel 0.074/0.140 s.
- Cold-start: unmeasured.

## Validators

- `python -m ruff check .`: fail, remaining E741 in operator-dirty `scripts/refresh_backtest_bars.py`. Scratch `_tmp_inspect_*.py` files were removed.
- Targeted pytest: hub compact, XSS contract, paper snapshot, look-ahead, hub API: 37 passed, 1 xfailed on the independent pass; compact tests later re-run 3 passed after pinning run PF and horizon `available`.
- `node --test` retest/government-news: 6 passed
- `python scripts/validate_entry_timing_stage2b_evidence.py`: fail, latest compare `skip`. Validator not weakened.

## Look-ahead

`_run_backtest_core` next-open path still reads the next open on the signal day, sizes with that price, deducts cash, and marks equity on the signal day. `tests/test_no_lookahead.py` xfails that clock leak. Production `backtest.py` was not changed. Multi-era was not rerun.

## Safety

No live orders. No plugin-mode, threshold, or promotion-floor changes. Local dashboard remained on 8182.
