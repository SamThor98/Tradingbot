# Project Apex — Wave III evidence package

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/`. No live orders were placed.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 top measured row remains `control_legacy` PF mean 1.089 / worst era 0.903. Empty books are not a profit factor.

The application is **not** production-ready. Several acceptance gates remain open.

## Issue closure

| ID | Disposition | Evidence |
|---|---|---|
| A1 | TESTING | Unauthenticated `GET /api/portfolio`, `/api/book/journal`, `/api/pending-trades` returned 401. Authorized portfolio GET returned 200. |
| A2 | TESTING | Writes require operator secret. `unsafe-local-user` path removed. Tests cover missing/malformed credentials. |
| A3 | IMPLEMENTING | Toast and journal textarea escaped. Remaining `innerHTML` sinks not fully rewritten. |
| A4 | TESTING | Discord approve opens a ticker modal. Helper tests reject missing/mismatched `typed_ticker`. Live Discord not exercised. |
| A5 | TESTING | `TabAgent.approve` now uses sample floor and `better_than_live`. Unit tests cover short sample, floor, duplicate. |
| B1 | TESTING | Loader discovers existing local membership files, skips inverted spells, labels partial PIT. Delisted bars still missing. Not institutional-quality. |
| B2 | IMPLEMENTING | Base backtest now fills gap-through stops at the open. Clean paper replay already used next-open. Dec 9 ablation labeled not-edge. Multi-era re-run not done. |
| B3 | TESTING | Independent Sharpe/Sortino/drawdown/PF/weight/multiplier fixtures passed. |
| C1 | TESTING | First `/api/health/deep` returned in 11 ms as a pending/unverified snapshot. Background probe filled later. Not marked healthy while pending. |
| C2 | IMPLEMENTING | Intel paints a workspace shell before compute finishes. First compute still provider-bound. |
| C3 | OPEN | Hub `limit=15` still returned 423,229 bytes. Cold 557 ms, cached 18 ms. p50 < 250 ms and smaller payload not met. |
| C4 | OPEN | First `/api/government-news` 11.4 s; first `/api/retest-status` 20.8 s. Caches help repeats only. |
| C5 | OPEN | Full cold/warm application profile not completed. |
| D1–D9 | OPEN | Theme and density controls exist. Dark theme still leaves ivory cards and unreadable text. Viewport matrix not captured. Research/Intel/Backtest/System reconstruction incomplete. |
| E1 | VERIFIED CLOSED | `validate_typecheck_ratchet.py` PASS, current_errors=0, baseline_max=0. |
| E2 | PENDING OPERATOR VERIFICATION | Mocked/boot copy distinguishes blocked vs empty. Live scan not re-observed this wave after auth restart. Browser after unlock showed **Scan blocked**. |
| E3 | TESTING | Targeted Wave II tests passed in the Wave III pytest run. |
| F | OPEN | Operator panels preserved. Independent review incomplete. |

## Benchmarks (local HTTPS 8182, 2026-12-28)

| Call | Auth | HTTP | Time (s) | Bytes |
|---|---|---:|---:|---:|
| `/api/health` | none | 200 | 0.009 | 127 |
| `/api/portfolio` | none | 401 | 0.009 | 75 |
| `/api/portfolio` | key | 200 | 0.851 | 5593 |
| `/api/health/deep` first | key | 200 | 0.011 | 675 |
| `/api/health/deep` later | key | 200 | 0.011 | 1754 |
| `/api/backtest-hub?limit=15` cold | key | 200 | 0.557 | 423229 |
| `/api/backtest-hub?limit=15` cached | key | 200 | 0.018 | 423230 |
| `/api/government-news` first | key | 200 | 11.414 | 3274 |
| `/api/retest-status` first | key | 200 | 20.783 | 6477 |

Sample size is one cold probe per endpoint, not a p95 study.

## Validation

- `python scripts/validate_typecheck_ratchet.py` — PASS, exit 0
- Targeted pytest Wave III + scan/book/hub — pass after auth fixture updates
- JS unit tests (`format`, `todayBoot`, `scanCompletionNotice`, `api`) — 28 passed
- `python scripts/validate_all.py --profile local --strict --skip-backtest` — **FAIL** exit 1 at `validate_entry_timing_stage2b_evidence` (`latest live compare verdict is not pass/warn ('skip')`, stale scan). Docs governance passed. Typecheck ratchet passed. Data-integrity step skipped (`missing_data_integrity_inputs`) and is not a pass.
- Full backtest: not run. Skipped is not passed.
- `python -m ruff check .` still reports pre-existing `_tmp_*` and `scripts/refresh_backtest_bars.py` issues.

## Operator unlock

`WEB_API_KEY` remains unset. After restart the dashboard created `schwab_skill/.runtime/local_operator_key`. Enter that key in the dashboard prompt. The secret is not written here.

## Score

Evidence-based composite is well below 98. Critical visual, latency, payload, live-scan, and full-validation gates remain unsatisfied.
